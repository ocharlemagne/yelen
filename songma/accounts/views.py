from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib import messages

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