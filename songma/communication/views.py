from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.utils import timezone
from django.db.models import Q
from clients.models import Boutique, Client, Campagne, MessageEnvoye
from clients.utils import get_boutique_active
from groq import Groq
from django.conf import settings
from django.utils.dateparse import parse_date
import json
from clients.messaging import generer_lien_whatsapp, envoyer_message


@login_required(login_url='/accounts/connexion/')
def liste_campagnes(request):
    boutique = get_boutique_active(request)
    campagnes = Campagne.objects.filter(boutique=boutique)

    # --- Stats globales (calculées avant filtrage pour rester stables) ---
    toutes = Campagne.objects.filter(boutique=boutique)
    nb_brouillons = toutes.filter(statut='brouillon').count()
    nb_planifiees = toutes.filter(statut='planifiee').count()
    nb_envoyees = toutes.filter(statut='envoyee').count()

    stats_par_type = []
    for code, label in Campagne.TYPE_CHOICES:
        stats_par_type.append({
            'code': code,
            'label': label,
            'count': toutes.filter(type_campagne=code).count(),
        })

    # --- Filtres ---
    q = request.GET.get('q', '').strip()
    statut = request.GET.get('statut', '').strip()
    type_campagne = request.GET.get('type', '').strip()
    date_debut = request.GET.get('date_debut', '').strip()
    date_fin = request.GET.get('date_fin', '').strip()

    if q:
        campagnes = campagnes.filter(Q(nom__icontains=q) | Q(message__icontains=q))

    if statut:
        campagnes = campagnes.filter(statut=statut)

    if type_campagne:
        campagnes = campagnes.filter(type_campagne=type_campagne)

    if date_debut:
        d = parse_date(date_debut)
        if d:
            campagnes = campagnes.filter(date_creation__date__gte=d)

    if date_fin:
        d = parse_date(date_fin)
        if d:
            campagnes = campagnes.filter(date_creation__date__lte=d)

    return render(request, 'communication/liste.html', {
        'campagnes': campagnes,
        'nb_envoyes': MessageEnvoye.objects.filter(boutique=boutique).count(),
        'nb_brouillons': nb_brouillons,
        'nb_planifiees': nb_planifiees,
        'nb_envoyees': nb_envoyees,
        'stats_par_type': stats_par_type,
        'type_choices': Campagne.TYPE_CHOICES,
        'statut_choices': Campagne.STATUT_CHOICES,
        # valeurs de filtre actuelles, pour ré-afficher le formulaire
        'q': q,
        'statut_selected': statut,
        'type_selected': type_campagne,
        'date_debut': date_debut,
        'date_fin': date_fin,
    })


@login_required(login_url='/accounts/connexion/')
def supprimer_campagne(request, pk):
    boutique = get_boutique_active(request)
    campagne = get_object_or_404(Campagne, pk=pk, boutique=boutique)

    if request.method == 'POST':
        nom = campagne.nom
        campagne.delete()
        messages.success(request, f'La campagne "{nom}" a été supprimée.')
        return redirect('communication:liste')

    return redirect('communication:liste')

@login_required(login_url='/accounts/connexion/')
def nouvelle_campagne(request):
    boutique = get_boutique_active(request)
    clients  = Client.objects.filter(boutique=boutique)

    if request.method == 'POST':
        nom           = request.POST.get('nom')
        type_campagne = request.POST.get('type_campagne', 'custom')
        message_texte = request.POST.get('message')
        segment_cible = request.POST.get('segment_cible', 'tous')
        canaux = ','.join(request.POST.getlist('canaux') or ['sms'])
        
        campagne = Campagne.objects.create(
            boutique=boutique,
            nom=nom,
            type_campagne=type_campagne,
            message=message_texte,
            segment_cible=segment_cible,
            statut='brouillon',
            canaux=canaux,

        )
        campagne.nb_destinataires = campagne.get_clients_cibles().count()
        campagne.save()

        messages.success(request, f"Campagne « {nom} » créée — {campagne.nb_destinataires} destinataires.")
        return redirect('communication:detail', pk=campagne.pk)

    return render(request, 'communication/nouvelle.html', {
        'type_choices': Campagne.TYPE_CHOICES,
        'nb_vip':      clients.filter(segment='vip').count(),
        'nb_fideles':  clients.filter(segment='fidele').count(),
        'nb_nouveaux': clients.filter(segment='nouveau').count(),
        'nb_inactifs': clients.filter(segment='inactif').count(),
        'nb_total':    clients.count(),
    })


@login_required(login_url='/accounts/connexion/')
def detail_campagne(request, pk):
    boutique = get_boutique_active(request)
    campagne = get_object_or_404(Campagne, pk=pk, boutique=boutique)
    clients_cibles = campagne.get_clients_cibles()
    liens_whatsapp = request.session.pop('liens_whatsapp', []) 


    return render(request, 'communication/detail.html', {
        'campagne': campagne,
        'clients_cibles': clients_cibles[:20],
        'nb_total': clients_cibles.count(),
        'liens_whatsapp' : liens_whatsapp,
        'canaux':campagne.canaux
    })


@login_required(login_url='/accounts/connexion/')
def envoyer_campagne(request, pk):
    boutique = get_boutique_active(request)
    campagne = get_object_or_404(Campagne, pk=pk, boutique=boutique)

    if request.method == 'POST' and campagne.statut == 'brouillon':
        canaux = request.POST.getlist('canaux')

        if not canaux:
            messages.error(request, "Sélectionne au moins un canal d'envoi.")
            return redirect('communication:detail', pk=campagne.pk)

        clients_cibles = campagne.get_clients_cibles()
        resultats = {'sms': [0, 0], 'email': [0, 0]}
        liens_whatsapp = []

        for client in clients_cibles:
            contenu = campagne.message.replace(
                '{nom}', client.prenom or client.nom
            ).replace(
                '{boutique}', boutique.nom
            )

            for canal in canaux:
                if canal == 'whatsapp':
                    liens_whatsapp.append({
                        'client': client.nom_complet(),
                        'telephone': client.telephone,
                        'lien': generer_lien_whatsapp(client.telephone, contenu),
                    })
                    continue
                
               
                if canal == 'email' and not client.email:
                    resultats['email'][1] += 1
                    continue

                succes, _ = envoyer_message(
                    client=client,
                    contenu=contenu,
                    canal=canal,
                    campagne=campagne,
                    boutique=boutique,
                )
                idx = 0 if succes else 1
                resultats[canal][idx] += 1

        campagne.statut           = 'envoyee'
        campagne.date_envoi       = timezone.now()
        campagne.nb_destinataires = clients_cibles.count()
        campagne.save()

        request.session['liens_whatsapp'] = liens_whatsapp

        # Résumé lisible
        resume = []
        labels = {'sms': 'SMS', 'email': 'Emails'}
        for canal in ['sms', 'email']:
            if canal in canaux:
                ok, err = resultats[canal]
                resume.append(f"{labels[canal]} : {ok} envoyés, {err} échecs")
        if liens_whatsapp:
            resume.append(f"WhatsApp : {len(liens_whatsapp)} liens générés")
            
        messages.success(request, " | ".join(resume))
        return redirect('communication:detail', pk=campagne.pk)

    return redirect('communication:detail', pk=campagne.pk)


@login_required(login_url='/accounts/connexion/')
def generer_message_ia(request):
    """Génère un message marketing via Groq"""
    if request.method == 'POST':
        data          = json.loads(request.body)
        type_campagne = data.get('type_campagne', 'promo')
        segment       = data.get('segment', 'tous')
        boutique      = get_boutique_active(request)

        prompt = f"""Tu es un expert en marketing pour PME africaines.
Génère un message SMS court (max 160 caractères) pour une campagne de type "{type_campagne}".
La boutique s'appelle "{boutique.nom}" ({boutique.get_type_activite_display()}).
Le message cible les clients : {segment}.
Utilise {'{nom}'} pour personnaliser avec le prénom du client.
Le message doit être chaleureux, en français, et inciter à l'action.
Retourne UNIQUEMENT le message, sans guillemets ni explication."""

        try:
            client_groq = Groq(api_key=settings.GROQ_API_KEY)
            response = client_groq.chat.completions.create(
                model=settings.GROQ_MODEL,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=100,
                temperature=0.8,
            )
            message_genere = response.choices[0].message.content.strip()
            return JsonResponse({'message': message_genere})
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)

    return JsonResponse({'error': 'Méthode non autorisée'}, status=405)