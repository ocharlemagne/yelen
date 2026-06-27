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
from clients.models import Produit, Client
from devis.models import Devis, LigneDevis


# @login_required(login_url='/accounts/connexion/')
# def chat_view(request):
#     return render(request, 'ia/chat.html')

# # Dans la vue chat, lisez le paramètre et pré-remplissez le message
def chat_view(request):
    sujet = request.GET.get('sujet')
    
    messages_prepopules = {
        'devis': "Crée un devis pour [nom du client], [produit] x[quantité]",
        'formalite': "Guide-moi pour formaliser mon entreprise, par où commencer ?",
    }
    
    message_initial = messages_prepopules.get(sujet, "")
    return render(request, 'ia/chat.html', {'message_initial': message_initial})

# @login_required(login_url='/accounts/connexion/')
# def chat_api(request):
#     """Gère texte + image"""
#     if request.method != 'POST':
#         return JsonResponse({'error': 'Méthode non autorisée'}, status=405)

#     boutique = get_boutique_active(request)
#     if not boutique:
#         return JsonResponse({'error': 'Aucune boutique active'}, status=400)

#     mots_cles_devis = ['crée un devis', 'créer un devis', 'faire un devis', 
#                        'génère un devis', 'devis pour']
#     if any(mot in message.lower() for mot in mots_cles_devis):
#         return generer_devis_ia(request, boutique, message)
    
#     # Requête JSON (texte normal ou texte + image base64)
#     if request.content_type and 'application/json' in request.content_type:
#         data       = json.loads(request.body)
#         message    = data.get('message', '').strip()
#         historique = data.get('historique', [])
#         image_b64  = data.get('image_b64', None)

#     # Requête multipart (upload fichier/image)
#     else:
#         message    = request.POST.get('message', '').strip()
#         historique = json.loads(request.POST.get('historique', '[]'))
#         image_b64  = None

#         if 'image' in request.FILES:
#             image_file = request.FILES['image']
#             image_b64  = base64.b64encode(image_file.read()).decode('utf-8')

#     if not message and not image_b64:
#         return JsonResponse({'error': 'Message ou image requis'}, status=400)

#     reponse = chat(
#         boutique=boutique,
#         message_utilisateur=message,
#         historique_brut=historique,
#         image_b64=image_b64,
#     )
#     return JsonResponse({'reponse': reponse})

@login_required(login_url='/accounts/connexion/')
def chat_api(request):
    """Gère texte + image"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Méthode non autorisée'}, status=405)

    boutique = get_boutique_active(request)
    if not boutique:
        return JsonResponse({'error': 'Aucune boutique active'}, status=400)

    # ── Parser le message EN PREMIER ──
    if request.content_type and 'application/json' in request.content_type:
        data       = json.loads(request.body)
        message    = data.get('message', '').strip()
        historique = data.get('historique', [])
        image_b64  = data.get('image_b64', None)
    else:
        message    = request.POST.get('message', '').strip()
        historique = json.loads(request.POST.get('historique', '[]'))
        image_b64  = None

        if 'image' in request.FILES:
            image_file = request.FILES['image']
            image_b64  = base64.b64encode(image_file.read()).decode('utf-8')

    if not message and not image_b64:
        return JsonResponse({'error': 'Message ou image requis'}, status=400)

    if _est_demande_devis(message):
        resultat = _creer_devis_depuis_message(message, boutique, historique)
        if resultat['succes']:
            return JsonResponse({
                'reponse':    resultat['message'],
                'devis_url':  resultat.get('devis_url'),
                'devis_pdf':  resultat.get('devis_pdf'),
                'devis_word': resultat.get('devis_word'),
                'devis_id':   resultat.get('devis_id'),
            })

    # ── Chat normal ──
    reponse = chat(
        boutique=boutique,
        message_utilisateur=message,
        historique_brut=historique,
        image_b64=image_b64,
    )
    return JsonResponse({'reponse': reponse})

def _est_demande_devis(message):
    mots_cles = ['devis', 'faire un devis', 'créer un devis', 'nouveau devis',
                 'établir un devis', 'préparer un devis', 'générer un devis']
    message_lower = message.lower()
    return any(mot in message_lower for mot in mots_cles)


def _creer_devis_depuis_message(message, boutique, historique):
    """Utilise Songma pour extraire les infos et crée le devis en base"""
    from .agent import creer_llm
    from langchain_core.messages import HumanMessage, SystemMessage
    from django.urls import reverse
    from django.utils import timezone

    # Récupérer les produits et clients existants
    produits = Produit.objects.filter(boutique=boutique, est_actif=True)
    clients  = Client.objects.filter(boutique=boutique)

    produits_str = "\n".join([
        f"- ID:{p.id} | {p.nom} | Prix:{int(p.prix_vente)} FCFA | Stock:{p.stock_actuel}"
        for p in produits
    ])
    clients_str = "\n".join([
        f"- ID:{c.id} | {c.nom_complet()} | Tel:{c.telephone}"
        for c in clients[:20]
    ])

    # Demander à Songma d'extraire les infos en JSON
    llm = creer_llm()
    extraction = llm.invoke([
        SystemMessage(content=f"""Tu es un assistant qui extrait des informations de devis.
Réponds UNIQUEMENT en JSON valide, rien d'autre.

PRODUITS DISPONIBLES EN BOUTIQUE :
{produits_str}

CLIENTS EXISTANTS :
{clients_str}

Extrait les informations du message et retourne ce JSON :
{{
  "client_nom": "nom du client",
  "client_telephone": "téléphone si mentionné sinon vide",
  "client_id": null ou l'ID si le client existe déjà dans la liste,
  "lignes": [
    {{
      "produit_id": null ou l'ID du produit s'il existe,
      "nom_produit": "nom du produit",
      "quantite": nombre,
      "prix_unitaire": prix (récupère le prix du produit existant si trouvé)
    }}
  ],
  "note": "note éventuelle ou vide"
}}"""),
        HumanMessage(content=message)
    ])

    try:
        texte = extraction.content.strip()
        # Nettoyer si Songma met des backticks
        texte = texte.replace('```json', '').replace('```', '').strip()
        infos = json.loads(texte)
    except Exception:
        return {'succes': False}

    # Vérifier qu'on a au moins un produit
    if not infos.get('lignes'):
        return {'succes': False}

    # Récupérer ou créer le client
    client = None
    if infos.get('client_id'):
        client = Client.objects.filter(id=infos['client_id'], boutique=boutique).first()

    if not client and infos.get('client_nom'):
        client, _ = Client.objects.get_or_create(
            boutique=boutique,
            telephone=infos.get('client_telephone', '00000000'),
            defaults={
                'nom': infos['client_nom'].split()[0] if infos['client_nom'] else 'Client',
                'prenom': ' '.join(infos['client_nom'].split()[1:]) if len(infos['client_nom'].split()) > 1 else '',
            }
        )

    # Créer le devis
    devis = Devis.objects.create(
        boutique=boutique,
        client=client,
        client_nom=infos.get('client_nom', client.nom_complet() if client else 'Client'),
        client_telephone=infos.get('client_telephone', client.telephone if client else ''),
        client_email=(client.email if client and client.email else '') or '', 
        date_expiration=timezone.now() + timezone.timedelta(days=30),
        note=infos.get('note', 'Devis créé via Songma AI'),
    )

    # Créer les lignes
    total = 0
    lignes_resumé = []
    for ligne_info in infos['lignes']:
        produit = None
        if ligne_info.get('produit_id'):
            produit = Produit.objects.filter(id=ligne_info['produit_id'], boutique=boutique).first()

        qte   = float(ligne_info.get('quantite', 1))
        prix  = float(ligne_info.get('prix_unitaire', 0))
        if produit and not prix:
            prix = float(produit.prix_vente)

        sous_total = qte * prix
        total += sous_total

        LigneDevis.objects.create(
            devis=devis,
            produit=produit,
            nom_produit=ligne_info.get('nom_produit', produit.nom if produit else 'Produit'),
            quantite=qte,
            prix_unitaire=prix,
            sous_total=sous_total,
        )

        lignes_resumé.append(
            f"• {ligne_info.get('nom_produit')} x{int(qte)} = {int(sous_total):,} FCFA"
        )

    devis.montant_total = total
    devis.save()

    devis_url = reverse('devis:detail', args=[devis.pk])

    message_reponse = f"""✅ Devis **{devis.numero}** créé avec succès !

👤 Client : {devis.client_nom}
📋 Lignes :
{chr(10).join(lignes_resumé)}

💰 Total : {int(total):,} FCFA
📅 Valable jusqu'au : {devis.date_expiration.strftime('%d/%m/%Y')}

Vous pouvez le consulter, le modifier ou le télécharger en PDF/Word."""

    return {
    'succes':     True,
    'message':    message_reponse,
    'devis_url':  reverse('devis:detail', args=[devis.pk]),
    'devis_pdf':  reverse('devis:pdf',    args=[devis.pk]),
    'devis_word': reverse('devis:exporter_word', args=[devis.pk]),
    'devis_id':   devis.pk,
}
    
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