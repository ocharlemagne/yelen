from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.conf import settings
from clients.utils import get_boutique_active
from .agent import chat
import json
import base64
import tempfile
import os


# @login_required(login_url='/accounts/connexion/')
# def chat_view(request):
#     return render(request, 'ia/chat.html')

# # Dans la vue chat, lisez le paramètre et pré-remplissez le message
def chat_view(request):
    sujet = request.GET.get('sujet')
    
    messages_prepopules = {
        'devis': "Aide-moi à créer un devis pour un client.",
        'formalite': "Guide-moi pour formaliser mon entreprise, par où commencer ?",
    }
    
    message_initial = messages_prepopules.get(sujet, "")
    return render(request, 'ia/chat.html', {'message_initial': message_initial})

@login_required(login_url='/accounts/connexion/')
def chat_api(request):
    """Gère texte + image"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Méthode non autorisée'}, status=405)

    boutique = get_boutique_active(request)
    if not boutique:
        return JsonResponse({'error': 'Aucune boutique active'}, status=400)

    # Requête JSON (texte normal ou texte + image base64)
    if request.content_type and 'application/json' in request.content_type:
        data       = json.loads(request.body)
        message    = data.get('message', '').strip()
        historique = data.get('historique', [])
        image_b64  = data.get('image_b64', None)

    # Requête multipart (upload fichier/image)
    else:
        message    = request.POST.get('message', '').strip()
        historique = json.loads(request.POST.get('historique', '[]'))
        image_b64  = None

        if 'image' in request.FILES:
            image_file = request.FILES['image']
            image_b64  = base64.b64encode(image_file.read()).decode('utf-8')

    if not message and not image_b64:
        return JsonResponse({'error': 'Message ou image requis'}, status=400)

    reponse = chat(
        boutique=boutique,
        message_utilisateur=message,
        historique_brut=historique,
        image_b64=image_b64,
    )
    return JsonResponse({'reponse': reponse})


@login_required(login_url='/accounts/connexion/')
def transcription_vocale(request):
    """Transcrit un audio en texte via Groq Whisper (gratuit)"""
    if request.method != 'POST' or 'audio' not in request.FILES:
        return JsonResponse({'error': 'Audio requis'}, status=400)

    audio_file = request.FILES['audio']

    # Sauvegarder temporairement
    with tempfile.NamedTemporaryFile(suffix='.webm', delete=False) as tmp:
        for chunk in audio_file.chunks():
            tmp.write(chunk)
        tmp_path = tmp.name

    try:
        from groq import Groq
        groq_client = Groq(api_key=settings.GROQ_API_KEY)

        with open(tmp_path, 'rb') as f:
            transcription = groq_client.audio.transcriptions.create(
                model="whisper-large-v3",
                file=f,
                language="fr",
            )
        texte = transcription.text.strip()
        return JsonResponse({'texte': texte})

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)
    finally:
        os.unlink(tmp_path)