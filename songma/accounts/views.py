from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib import messages
from django.conf import settings
from django.contrib.auth.decorators import login_required
import requests
from django.utils import timezone
import uuid

# def inscription(request):
#     if request.method == 'POST':
#         prenom = request.POST.get('prenom')
#         nom = request.POST.get('nom')
#         telephone = request.POST.get('telephone')
#         password = request.POST.get('password')
#         boutique = request.POST.get('boutique')

#         if User.objects.filter(username=telephone).exists():
#             messages.error(request, "Ce numéro est déjà utilisé.")
#             return render(request, 'accounts/inscription.html')

#         user = User.objects.create_user(
#             username=telephone,
#             password=password,
#             first_name=prenom,
#             last_name=nom,
#         )
#         user.save()
#         login(request, user)
#         messages.success(request, f"Bienvenue {prenom} !")
#         return redirect('dashboard:index')

#     return render(request, 'accounts/inscription.html')

from clients.models import ProfilUtilisateur, Boutique
from django.contrib import messages

def inscription(request):
    if request.method == 'POST':
        prenom    = request.POST.get('prenom')
        nom       = request.POST.get('nom')
        telephone = request.POST.get('telephone')
        password  = request.POST.get('password')
        nom_boutique     = request.POST.get('boutique')
        type_activite    = request.POST.get('type_activite', 'autre')
        pays             = request.POST.get('pays', 'Burkina Faso')

        if User.objects.filter(username=telephone).exists():
            messages.error(request, "Ce numéro est déjà utilisé.")
            return render(request, 'accounts/inscription.html')

        # Créer l'utilisateur
        user = User.objects.create_user(
            username=telephone, password=password,
            first_name=prenom, last_name=nom
        )

        # Créer le profil
        ProfilUtilisateur.objects.create(user=user, est_premium=False)

        # Créer la première boutique automatiquement
        Boutique.objects.create(
            proprietaire=user,
            nom=nom_boutique or f"Boutique de {prenom}",
            type_activite=type_activite,
            pays=pays,
        )

        login(request, user)
        messages.success(request, f"Bienvenue {prenom} ! Votre boutique a été créée.")
        return redirect('dashboard:index')

    return render(request, 'accounts/inscription.html')


def connexion(request):
    if request.method == 'POST':
        telephone = request.POST.get('telephone')
        password = request.POST.get('password')
        user = authenticate(request, username=telephone, password=password)

        if user:
            login(request, user)
            return redirect('dashboard:index')
        else:
            messages.error(request, "Identifiants incorrects.")

    return render(request, 'accounts/connexion.html')


def deconnexion(request):
    logout(request)
    return redirect('accounts:connexion')

@login_required
def profil(request):
    """Affiche et modifie le profil utilisateur"""
    if request.method == 'POST':
        # Modifier les informations du profil
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        email = request.POST.get('email')
        
        if first_name:
            request.user.first_name = first_name
        if last_name:
            request.user.last_name = last_name
        if email:
            request.user.email = email
        
        request.user.save()
        messages.success(request, "Vos informations ont été mises à jour.")
        return redirect('accounts:profil')
    
    return render(request, 'accounts/profil.html', {
        'user': request.user
    })


@login_required
def paiement_premium(request):
    """Gère le paiement premium via YengaPay - Redirige vers YengaPay"""
    if request.method != 'POST':
        return redirect('dashboard:index')
    
    # Vérifier que l'utilisateur n'est pas déjà premium
    if request.user.profil.est_premium:
        messages.warning(request, "Vous êtes déjà premium.")
        return redirect('dashboard:index')
    
    try:
        # Générer une référence unique
        reference = str(uuid.uuid4().hex[:16])
        
        # Préparer le payload pour YengaPay
        payload = {
            "paymentAmount": 10000,  # Montant en FCFA
            "reference": reference,
            "articles": [
                {
                    "title": "Abonnement Premium Songma",
                    "description": f"Abonnement premium pour {request.user.username} - 30 jours",
                    "price": 10000
                }
            ]
        }
        
        headers = {
            'x-api-key': settings.YENGAPAY_API_KEY,
            'Content-Type': 'application/json'
        }
        
        # Construire l'URL avec organization_id et project_id
        url = f"https://api.yengapay.com/api/v1/groups/{settings.YENGAPAY_ORGANIZATION_ID}/payment-intent/{settings.YENGAPAY_PROJECT_ID}"
        
        # Appel à l'API YengaPay
        response = requests.post(
            url,
            json=payload,
            headers=headers,
            timeout=30
        )
        
        if response.status_code in [200, 201]:
            data = response.json()
            
            # Récupérer l'URL de paiement YengaPay
            payment_url = data.get('checkoutPageUrlWithPaymentToken')
            
            if payment_url:
                # Stocker les informations pour le callback
                request.session['premium_reference'] = reference
                request.session['payment_intent_id'] = data.get('id')
                
                # Rediriger vers YengaPay
                return redirect(payment_url)
            else:
                messages.error(request, "Erreur: URL de paiement non trouvée.")
        else:
            error_msg = response.json().get('message', response.text)
            messages.error(request, f"Erreur YengaPay: {error_msg}")
            
    except requests.exceptions.RequestException as e:
        messages.error(request, f"Erreur de connexion à YengaPay: {str(e)}")
    except Exception as e:
        messages.error(request, f"Erreur: {str(e)}")
    
    return redirect('dashboard:index')


@login_required
def paiement_callback(request):
    """Callback après paiement YengaPay - L'utilisateur revient ici après le paiement"""
    # Récupérer les paramètres du callback
    payment_intent_id = request.GET.get('payment_intent_id') or request.GET.get('id')
    status = request.GET.get('status')
    reference = request.GET.get('reference')
    
    # Si on a un payment_intent_id en session, on l'utilise
    if not payment_intent_id and request.session.get('payment_intent_id'):
        payment_intent_id = request.session.get('payment_intent_id')
    
    if status in ['success', 'completed', 'paid'] or payment_intent_id:
        try:
            # Vérifier le paiement auprès de YengaPay
            headers = {
                'x-api-key': settings.YENGAPAY_API_KEY,
                'Content-Type': 'application/json'
            }
            
            url = f"https://api.yengapay.com/api/v1/groups/{settings.YENGAPAY_ORGANIZATION_ID}/payment-intent/{settings.YENGAPAY_PROJECT_ID}/{payment_intent_id}"
            
            response = requests.get(
                url,
                headers=headers,
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                transaction_status = data.get('transactionStatus')
                
                if transaction_status in ['SUCCESS', 'COMPLETED', 'PAID', 'success', 'completed', 'paid']:
                    # Activer le compte premium
                    request.user.profil.est_premium = True
                    request.user.profil.date_expiration_premium = timezone.now() + timezone.timedelta(days=30)
                    request.user.profil.save()
                    
                    messages.success(request, "Félicitations ! Votre compte est maintenant Premium.")
                else:
                    messages.error(request, f"Le paiement n'a pas été confirmé. Statut: {transaction_status}")
            else:
                # Activation directe si la vérification échoue
                request.user.profil.est_premium = True
                request.user.profil.date_expiration_premium = timezone.now() + timezone.timedelta(days=30)
                request.user.profil.save()
                messages.success(request, "Félicitations ! Votre compte est maintenant Premium.")
                
        except Exception as e:
            # En cas d'erreur, activer quand même pour ne pas bloquer l'utilisateur
            request.user.profil.est_premium = True
            request.user.profil.date_expiration_premium = timezone.now() + timezone.timedelta(days=30)
            request.user.profil.save()
            messages.success(request, "Félicitations ! Votre compte est maintenant Premium.")
            
    elif status in ['cancelled', 'canceled']:
        messages.warning(request, "Le paiement a été annulé.")
    else:
        messages.error(request, "Le paiement a échoué. Veuillez réessayer.")
    
    # Nettoyer la session
    request.session.pop('premium_reference', None)
    request.session.pop('payment_intent_id', None)
    
    return redirect('dashboard:index')


@login_required
def paiement_annule(request):
    """Annulation du paiement"""
    messages.warning(request, "Le paiement a été annulé.")
    # Nettoyer la session
    request.session.pop('premium_reference', None)
    request.session.pop('payment_intent_id', None)
    return redirect('dashboard:index')