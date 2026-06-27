from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.db.models import Q, F, Sum
# from django
from .models import Client, Vente, Produit, LigneVente
from .forms import ClientForm, VenteForm
from groq import Groq
from django.contrib.auth.decorators import login_required
import os
import logging
from .utils import get_boutique_active
from django.utils import timezone
from datetime import timedelta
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

    boutique = get_boutique_active(request)
    if not boutique:
        return redirect('boutiques:creer')
    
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
    ventes = client.ventes.all()[:10]
    conseil_ia = _conseil_ia(client)

    contexte = {
        'client': client,
        'ventes': ventes,
        'conseil_ia': conseil_ia,
    }
    return render(request, 'clients/detail.html', contexte)


def creer_client(request):
    boutique = get_boutique_active(request)
    if request.method == 'POST':
        form = ClientForm(request.POST)
        if form.is_valid():
            client = form.save(commit=False)
            client.boutique = boutique
            client.save()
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
        form = VenteForm(request.POST)
        if form.is_valid():
            vente = form.save(commit=False)
            vente.client = client
            vente.save()
            messages.success(request, f"Paiement de {vente.montant_total} FCFA enregistré.")
            return redirect('clients:detail', pk=client.pk)
    else:
        form = VenteForm()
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


# ===========================================================
# AJOUT / REMPLACEMENT DANS clients/views.py
# ===========================================================
#
# Cette vue gère les 3 sources d'import qui postent toutes vers la même URL
# (clients:import), avec un nom de champ différent selon l'onglet utilisé
# dans le modal du frontend :
#
#   - Onglet "Fichier" -> request.FILES['fichier']      (CSV ou Excel)
#   - Onglet "Texte"   -> request.POST['donnees_texte']  (texte collé, 1 ligne/client)
#   - Onglet "Vocal"   -> request.POST['transcription']  (texte transcrit par Groq)
#
# Les 3 convergent vers le même parseur de lignes texte, puisqu'une ligne de
# CSV, une ligne collée, ou une phrase dictée ont toutes le même format cible :
#       Nom Prénom, Téléphone, Localisation
#
# Règle de gestion (confirmée) : une ligne invalide ou un téléphone en double
# est ignorée silencieusement (comptée séparément), le reste de l'import continue.
#
# ===========================================================

import csv
import io
import re
import logging

from django.contrib import messages
from django.shortcuts import render, redirect
from django.views.decorators.http import require_http_methods

from .models import Client

logger = logging.getLogger(__name__)

# Pour les fichiers Excel (.xlsx/.xls) — nécessite : pip install openpyxl
try:
    import openpyxl
    OPENPYXL_DISPONIBLE = True
except ImportError:
    OPENPYXL_DISPONIBLE = False


# ---------------------------------------------------------------------------
# PARSEUR PARTAGÉ : transforme une ligne texte brute en dict de champs Client
# ---------------------------------------------------------------------------

# Une ligne valide ressemble à : "Sawadogo Moussa, 74 12 25 42, Ouagadougou"
# ou avec point-virgule : "Sawadogo Moussa; 74122542; Ouagadougou"
# La localisation est optionnelle.

def parser_ligne_client(ligne):
    """
    Parse une ligne texte au format "Nom Prénom, Téléphone, Localisation".
    Retourne un dict {'nom', 'prenom', 'telephone', 'localisation'} si la ligne
    est valide (nom + téléphone présents), sinon None.
    """
    ligne = ligne.strip()
    if not ligne:
        return None

    # Sépare sur virgule OU point-virgule
    morceaux = [m.strip() for m in re.split(r'[,;]', ligne) if m.strip()]
    if len(morceaux) < 2:
        return None  # il faut au moins un nom et un téléphone

    nom_complet_brut = morceaux[0]
    telephone_brut = morceaux[1]
    localisation = morceaux[2] if len(morceaux) >= 3 else ''

    # Nettoyage du téléphone : on garde uniquement les chiffres et le +
    # (utile pour la dictée vocale qui donne parfois "74, 12, 25, 42" éclaté
    # par les virgules : dans ce cas morceaux[1] ne contiendra qu'un groupe,
    # voir extraire_telephone_dicte ci-dessous pour le cas vocal complet)
    telephone = re.sub(r'[^\d+]', '', telephone_brut)
    if len(telephone) < 8:  # un numéro burkinabè a 8 chiffres minimum
        return None

    # Nom / prénom : on suppose "Nom Prénom" (premier mot = nom de famille,
    # reste = prénom(s)), conforme à l'exemple donné dans le formulaire d'import.
    mots = nom_complet_brut.split()
    if not mots:
        return None
    nom = mots[0]
    prenom = ' '.join(mots[1:]) if len(mots) > 1 else ''

    return {
        'nom': nom,
        'prenom': prenom,
        'telephone': telephone,
        'localisation': localisation,
    }


def extraire_telephone_dicte(texte):
    """
    Cas spécifique à la dictée vocale : Whisper transcrit souvent un numéro
    de téléphone comme une suite de groupes séparés par des virgules
    (ex: "Sawadogo Moussa, 74, 12, 25, 42, Ouagadougou" au lieu de
    "Sawadogo Moussa, 74122542, Ouagadougou").

    Cette fonction détecte ce motif et reconstitue le numéro avant d'appliquer
    le parseur standard. Si le motif n'est pas détecté, le texte est renvoyé
    inchangé (le parseur standard s'en chargera).
    """
    morceaux = [m.strip() for m in re.split(r'[,;]', texte) if m.strip()]
    if len(morceaux) < 3:
        return texte

    # Repère les morceaux qui sont purement numériques (groupes de 1 à 3 chiffres,
    # typique d'une dictée "74, 12, 25, 42")
    indices_numeriques = [
        i for i, m in enumerate(morceaux)
        if re.fullmatch(r'\d{1,3}', m.replace(' ', ''))
    ]

    # On ne fusionne que si on a au moins 3 groupes numériques consécutifs
    # (un vrai numéro de téléphone burkinabè dicté chiffre par chiffre)
    if len(indices_numeriques) < 3:
        return texte

    # Vérifie la consécutivité
    consecutifs = all(
        indices_numeriques[i + 1] == indices_numeriques[i] + 1
        for i in range(len(indices_numeriques) - 1)
    )
    if not consecutifs:
        return texte

    debut, fin = indices_numeriques[0], indices_numeriques[-1]
    numero_reconstitue = ''.join(morceaux[debut:fin + 1])

    nouveaux_morceaux = morceaux[:debut] + [numero_reconstitue] + morceaux[fin + 1:]
    return ', '.join(nouveaux_morceaux)


def creer_client_depuis_dict(donnees):
    """
    Crée un Client à partir d'un dict {'nom', 'prenom', 'telephone', 'localisation'}.
    Retourne (client, cree) où cree=False si le téléphone existait déjà (doublon ignoré).
    Lève les erreurs de validation Django normalement (gérées par l'appelant).
    """
    if Client.objects.filter(telephone=donnees['telephone']).exists():
        return None, False

    client = Client.objects.create(
        nom=donnees['nom'],
        prenom=donnees['prenom'],
        telephone=donnees['telephone'],
        localisation=donnees['localisation'],
    )
    return client, True


def traiter_lignes_texte(texte_brut, est_dictee=False):
    """
    Parse un bloc de texte multi-lignes (1 client par ligne) et crée les clients.
    Retourne un résumé : {'crees': int, 'ignorees': int, 'doublons': int}
    """
    resultat = {'crees': 0, 'ignorees': 0, 'doublons': 0}

    for ligne in texte_brut.splitlines():
        ligne = ligne.strip()
        if not ligne:
            continue

        if est_dictee:
            ligne = extraire_telephone_dicte(ligne)

        donnees = parser_ligne_client(ligne)
        if donnees is None:
            resultat['ignorees'] += 1
            continue

        try:
            client, cree = creer_client_depuis_dict(donnees)
            if cree:
                resultat['crees'] += 1
            else:
                resultat['doublons'] += 1
        except Exception:
            logger.exception("Erreur lors de la création d'un client depuis : %r", ligne)
            resultat['ignorees'] += 1

    return resultat


def traiter_fichier_csv(fichier):
    """Parse un fichier CSV uploadé et crée les clients ligne par ligne."""
    resultat = {'crees': 0, 'ignorees': 0, 'doublons': 0}

    contenu = fichier.read().decode('utf-8-sig', errors='ignore')
    lecteur = csv.reader(io.StringIO(contenu))

    for ligne_cells in lecteur:
        if not ligne_cells:
            continue
        ligne_texte = ', '.join(c.strip() for c in ligne_cells if c.strip())
        donnees = parser_ligne_client(ligne_texte)
        if donnees is None:
            resultat['ignorees'] += 1
            continue
        try:
            client, cree = creer_client_depuis_dict(donnees)
            resultat['crees' if cree else 'doublons'] += 1
        except Exception:
            logger.exception("Erreur création client depuis ligne CSV : %r", ligne_cells)
            resultat['ignorees'] += 1

    return resultat


def traiter_fichier_excel(fichier):
    """Parse un fichier Excel (.xlsx/.xls) uploadé et crée les clients ligne par ligne."""
    resultat = {'crees': 0, 'ignorees': 0, 'doublons': 0}

    if not OPENPYXL_DISPONIBLE:
        raise RuntimeError(
            "Le support des fichiers Excel nécessite le paquet openpyxl : "
            "pip install openpyxl"
        )

    classeur = openpyxl.load_workbook(fichier, read_only=True, data_only=True)
    feuille = classeur.active

    for ligne_cells in feuille.iter_rows(values_only=True):
        if not ligne_cells:
            continue
        valeurs = [str(c).strip() for c in ligne_cells if c is not None and str(c).strip()]
        if not valeurs:
            continue
        ligne_texte = ', '.join(valeurs)
        donnees = parser_ligne_client(ligne_texte)
        if donnees is None:
            resultat['ignorees'] += 1
            continue
        try:
            client, cree = creer_client_depuis_dict(donnees)
            resultat['crees' if cree else 'doublons'] += 1
        except Exception:
            logger.exception("Erreur création client depuis ligne Excel : %r", ligne_cells)
            resultat['ignorees'] += 1

    return resultat


def message_resultat_import(resultat):
    """Construit un message utilisateur clair à partir du résumé d'import."""
    parties = []
    if resultat['crees']:
        parties.append(f"{resultat['crees']} client{'s' if resultat['crees'] > 1 else ''} créé{'s' if resultat['crees'] > 1 else ''}")
    if resultat['doublons']:
        parties.append(f"{resultat['doublons']} doublon{'s' if resultat['doublons'] > 1 else ''} ignoré{'s' if resultat['doublons'] > 1 else ''} (téléphone déjà existant)")
    if resultat['ignorees']:
        parties.append(f"{resultat['ignorees']} ligne{'s' if resultat['ignorees'] > 1 else ''} invalide{'s' if resultat['ignorees'] > 1 else ''} ignorée{'s' if resultat['ignorees'] > 1 else ''}")

    if not parties:
        return "Aucune donnée valide trouvée.", False

    return " · ".join(parties), resultat['crees'] > 0


@require_http_methods(["GET", "POST"])
def import_clients(request):
    if request.method == "GET":
        return redirect('clients:liste')

    fichier = request.FILES.get('fichier')
    donnees_texte = request.POST.get('donnees_texte', '').strip()
    transcription = request.POST.get('transcription', '').strip()

    try:
        if fichier:
            nom_fichier = fichier.name.lower()
            if nom_fichier.endswith('.csv'):
                resultat = traiter_fichier_csv(fichier)
            elif nom_fichier.endswith(('.xlsx', '.xls')):
                resultat = traiter_fichier_excel(fichier)
            else:
                messages.error(request, "Format de fichier non supporté. Utilisez CSV ou Excel.")
                return redirect('clients:liste')

        elif donnees_texte:
            resultat = traiter_lignes_texte(donnees_texte, est_dictee=False)

        elif transcription:
            resultat = traiter_lignes_texte(transcription, est_dictee=True)

        else:
            messages.error(request, "Aucune donnée à importer.")
            return redirect('clients:liste')

    except RuntimeError as e:
        # Ex : openpyxl manquant
        messages.error(request, str(e))
        return redirect('clients:liste')
    except Exception:
        logger.exception("Erreur inattendue lors de l'import clients")
        messages.error(request, "Une erreur inattendue est survenue pendant l'import.")
        return redirect('clients:liste')

    texte_resultat, succes = message_resultat_import(resultat)
    if succes:
        messages.success(request, texte_resultat)
    else:
        messages.error(request, texte_resultat)

    return redirect('clients:liste')


TAILLE_MAX_AUDIO = 25 * 1024 * 1024  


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
            model="whisper-large-v3-turbo",  
            language="fr",                    
            prompt=(
                "Dictée de coordonnées client au Burkina Faso. "
                "Format : Nom Prénom, numéro de téléphone, ville. "
                "Exemple : Sawadogo Moussa, 74 12 25 42, Ouagadougou. "
                "Villes courantes : Ouagadougou, Bobo-Dioulasso, Koudougou, Banfora."
            ),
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
        
        


@login_required
def supprimer(request, pk):
    client = get_object_or_404(Client, pk=pk)
    nom_client = client.nom_complet
    
    if request.method == 'POST':
        client.delete()
        messages.success(request, f'Le client "{nom_client}" a été supprimé avec succès.')
        return redirect('clients:liste')
    
    return redirect('clients:detail', pk=pk)



@login_required
def prediction_rupture(request):
    boutique = request.user.boutiques.first()
    if not boutique:
        return render(request, 'produits/prediction.html', {'error': 'Aucune boutique trouvée'})
    
    # Produits déjà en rupture
    en_rupture = Produit.objects.filter(
        boutique=boutique,
        est_actif=True,
        stock_actuel__lte=F('stock_minimum')
    )
    
    # Produits à risque (prédiction)
    a_risque = []
    trente_jours = timezone.now() - timedelta(days=30)
    
    for produit in Produit.objects.filter(boutique=boutique, est_actif=True):
        if produit.stock_actuel <= produit.stock_minimum:
            continue
            
        # Ventes des 30 derniers jours
        ventes_recentes = LigneVente.objects.filter(
            produit=produit,
            vente__date__gte=trente_jours
        ).aggregate(total=Sum('quantite'))['total'] or 0
        
        if ventes_recentes == 0:
            continue
            
        # Estimation des jours restants
        jours_restants = (produit.stock_actuel / (ventes_recentes / 30))
        
        if jours_restants <= 7:  # Rupture dans moins d'une semaine
            a_risque.append({
                'produit': produit,
                'jours_restants': int(jours_restants),
                'ventes_mensuelles': int(ventes_recentes)
            })
    
    return render(request, 'produits/prediction.html', {
        'en_rupture': en_rupture,
        'a_risque': sorted(a_risque, key=lambda x: x['jours_restants']),
    })


from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
from groq import Groq
from django.conf import settings
import json
import re

@csrf_exempt
@login_required
def assistant_vocal(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Méthode non autorisée'}, status=405)
    
    try:
        data = json.loads(request.body)
        texte = data.get('texte', '')
        
        if not texte:
            return JsonResponse({'error': 'Texte vide'}, status=400)
        
        # Analyse de l'intention
        intention = analyser_intention(texte)
        
        # Exécution de l'action correspondante
        resultat = executer_action(intention, request.user)
        
        return JsonResponse(resultat)
        
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

def analyser_intention(texte):
    """Analyse l'intention derrière la phrase de l'utilisateur"""
    
    texte_lower = texte.lower()
    
    # Patterns de reconnaissance
    patterns = {
        'relance': r'(relance|relancer|inactif|inactifs)',
        'ventes': r'(ventes|chiffre d\'affaires|ca|recettes)',
        'vip': r'(vip|meilleur client|meilleurs clients)',
        'stock': r'(stock|rupture|approvisionnement|commander)',
        'client': r'(ajouter|créer|nouveau client)',
        'segment': r'(segment|catégorie|type de client)'
    }
    
    for action, pattern in patterns.items():
        if re.search(pattern, texte_lower):
            return action
    
    return 'general'

def executer_action(intention, user):
    """Exécute l'action correspondante"""
    
    from clients.models import Client, Transaction, Produit
    # from produits.models import Produit
    
    boutique = user.boutiques.first()
    
    if intention == 'relance':
        nb_inactifs = Client.objects.filter(
            boutique=boutique,
            segment='inactif'
        ).count()
        return {
            'reponse': f"Vous avez {nb_inactifs} clients inactifs à relancer. Je peux envoyer un SMS automatique.",
            'action': 'relance',
            'donnees': {'nb': nb_inactifs}
        }
    
    elif intention == 'ventes':
        total = Vente.objects.filter(boutique=boutique, statut=Vente.STATUT_PAYE).aggregate(
            total=Sum('montant_total')
        )['total'] or 0
        return {
            'reponse': f"Votre chiffre d'affaires total est de {total:,.0f} FCFA.",
            'action': 'ventes',
            'donnees': {'total': total}
        }
    
    elif intention == 'stock':
        en_rupture = Produit.objects.filter(
            boutique=boutique,
            stock_actuel__lte=F('stock_minimum')
        ).count()
        return {
            'reponse': f"Vous avez {en_rupture} produits en rupture de stock.",
            'action': 'stock',
            'donnees': {'rupture': en_rupture}
        }
    
    else:
        return {
            'reponse': "Je peux vous aider avec : les relances clients, les ventes, les stocks, ou la gestion des segments. Que voulez-vous faire ?",
            'action': 'general'
        }