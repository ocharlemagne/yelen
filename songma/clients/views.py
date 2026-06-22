from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.db.models import Q
from .models import Client, Transaction
from .forms import ClientForm, TransactionForm
from groq import Groq
from django.contrib.auth.decorators import login_required
import os
import logging

from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST

from groq import Groq

logger = logging.getLogger(__name__)


@login_required(login_url='/accounts/connexion/')
def liste_clients(request):
    segment = request.GET.get('segment', '')
    recherche = request.GET.get('q', '')

    clients = Client.objects.all()

    if segment:
        clients = clients.filter(segment=segment)
    if recherche:
        clients = clients.filter(
            Q(nom__icontains=recherche) |
            Q(prenom__icontains=recherche) |
            Q(telephone__icontains=recherche)
        )

    contexte = {
        'clients': clients,
        'segment_actif': segment,
        'recherche': recherche,
        'nb_total': Client.objects.count(),
        'nb_vip': Client.objects.filter(segment='vip').count(),
        'nb_inactifs': Client.objects.filter(segment='inactif').count(),
        'nb_nouveaux': Client.objects.filter(segment='nouveau').count(),
    }
    return render(request, 'clients/liste.html', contexte)

@login_required(login_url='/accounts/connexion/')
def detail_client(request, pk):
    client = get_object_or_404(Client, pk=pk)
    transactions = client.transactions.all()[:10]
    conseil_ia = _conseil_ia(client)

    contexte = {
        'client': client,
        'transactions': transactions,
        'conseil_ia': conseil_ia,
    }
    return render(request, 'clients/detail.html', contexte)


def creer_client(request):
    if request.method == 'POST':
        form = ClientForm(request.POST)
        if form.is_valid():
            client = form.save()
            messages.success(request, f"Client {client.nom_complet()} créé avec succès.")
            return redirect('clients:detail', pk=client.pk)
    else:
        form = ClientForm()
    return render(request, 'clients/form.html', {'form': form, 'titre': 'Nouveau client'})


def modifier_client(request, pk):
    client = get_object_or_404(Client, pk=pk)
    if request.method == 'POST':
        form = ClientForm(request.POST, instance=client)
        if form.is_valid():
            form.save()
            messages.success(request, "Client mis à jour.")
            return redirect('clients:detail', pk=client.pk)
    else:
        form = ClientForm(instance=client)
    return render(request, 'clients/form.html', {'form': form, 'titre': 'Modifier le client', 'client': client})


def ajouter_paiement(request, pk):
    client = get_object_or_404(Client, pk=pk)
    if request.method == 'POST':
        form = TransactionForm(request.POST)
        if form.is_valid():
            transaction = form.save(commit=False)
            transaction.client = client
            transaction.save()
            messages.success(request, f"Paiement de {transaction.montant} FCFA enregistré.")
            return redirect('clients:detail', pk=client.pk)
    else:
        form = TransactionForm()
    return render(request, 'clients/paiement.html', {'form': form, 'client': client})


def _conseil_ia(client):
    import requests
    from django.conf import settings

    jours = client.jours_depuis_dernier_achat()
    nb = client.nb_achats()
    total = client.total_depense()

    prompt = f"""Tu es un copilote IA pour une petite boutique africaine.
Analyse ce client et donne UN conseil court et actionnable en français (2-3 phrases max).

Client : {client.nom_complet()}
Segment : {client.get_segment_display()}
Nombre d'achats : {nb}
Total dépensé : {total} FCFA
Jours depuis dernier achat : {jours if jours is not None else 'jamais acheté'}

Donne un conseil pratique pour fidéliser ou relancer ce client."""

    try:
        groq = Groq(api_key=settings.GROQ_API_KEY)
        response = groq.chat.completions.create(
            model=settings.GROQ_MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=150,
            temperature=0.7,
        )
        print(response)
        return response.choices[0].message.content.strip()
        # response = requests.post(
        #     settings.OLLAMA_URL,
        #     json={"model": settings.OLLAMA_MODEL, "prompt": prompt, "stream": False},
        #     timeout=60
        # )
        # print(response)
        # if response.status_code == 200:
        #     print("la reponse est 200")
        #     return response.json().get('response', '').strip()
        
    except Exception as e:
        print(f"ERREUR IA : {e}") 

    # Conseil par défaut si Ollama est absent
    if jours is None:
        return "Ce client n'a pas encore effectué d'achat. Proposez-lui une offre de bienvenue pour l'encourager à acheter."
    if jours > 30:
        return f"Ce client est inactif depuis {jours} jours. Envoyez-lui un SMS de relance avec une promotion."
    if client.segment == 'vip':
        return "Client VIP très actif. Offrez-lui un avantage exclusif pour renforcer sa fidélité."
    if client.segment == 'fidele':
        return "Bon client fidèle. Pensez à lui proposer vos nouveaux produits en avant-première."
    return "Nouveau client. Assurez un suivi de qualité pour le transformer en client fidèle."


def import_clients(request):
    return render(request, 'clients/import.html')

# Limite Groq : 25 Mo par fichier audio (largement suffisant pour une note vocale courte)
TAILLE_MAX_AUDIO = 25 * 1024 * 1024  # 25 Mo

# Formats acceptés par l'API Groq (la liste officielle de l'API)
FORMATS_AUDIO_ACCEPTES = {
    "audio/webm", "audio/wav", "audio/wave", "audio/x-wav",
    "audio/mp4", "audio/m4a", "audio/mpeg", "audio/mp3",
    "audio/ogg", "audio/flac",
}


@require_POST
@csrf_protect
def transcrire_audio(request):
    """
    Reçoit un blob audio (enregistré côté navigateur avec MediaRecorder)
    et retourne sa transcription via l'API Groq (Whisper Large v3 Turbo).

    Réponse JSON attendue par le frontend :
        succès -> {"transcription": "texte transcrit"}
        erreur -> {"error": "message"} avec un status HTTP approprié
    """
    audio_file = request.FILES.get("audio")

    if not audio_file:
        return JsonResponse({"error": "Aucun fichier audio reçu."}, status=400)

    if audio_file.size == 0:
        return JsonResponse({"error": "Le fichier audio est vide."}, status=400)

    if audio_file.size > TAILLE_MAX_AUDIO:
        return JsonResponse(
            {"error": "L'enregistrement est trop long (limite : 25 Mo, soit plusieurs minutes)."},
            status=400,
        )

    api_key = os.environ.get("GROQ_API_KEY") or getattr(settings, "GROQ_API_KEY", None)
    if not api_key:
        logger.error("GROQ_API_KEY n'est pas configurée dans l'environnement.")
        return JsonResponse(
            {"error": "Service de transcription non configuré côté serveur."},
            status=500,
        )

    try:
        client = Groq(api_key=api_key)

        # On lit le contenu brut du blob envoyé par le navigateur (webm dans la
        # grande majorité des cas, m4a sur certains Safari/iOS).
        nom_fichier = audio_file.name or "note_vocale.webm"
        contenu = audio_file.read()

        transcription = client.audio.transcriptions.create(
            file=(nom_fichier, contenu),
            model="whisper-large-v3-turbo",  # rapide, multilingue, largement suffisant ici
            language="fr",                    # tes clients dictent en français
            response_format="text",
            temperature=0.0,
        )

        # response_format="text" renvoie directement une chaîne (pas un objet avec .text)
        texte = transcription if isinstance(transcription, str) else getattr(transcription, "text", "")
        texte = texte.strip()

        if not texte:
            return JsonResponse(
                {"error": "Aucune parole détectée dans l'enregistrement. Réessayez en parlant plus près du micro."},
                status=422,
            )

        return JsonResponse({"transcription": texte})

    except Exception as e:
        # On loggue l'erreur complète côté serveur pour le debug,
        # mais on renvoie un message générique et propre au frontend.
        logger.exception("Erreur lors de la transcription audio via Groq")
        return JsonResponse(
            {"error": "La transcription a échoué. Réessayez ou saisissez le texte manuellement."},
            status=502,
        )