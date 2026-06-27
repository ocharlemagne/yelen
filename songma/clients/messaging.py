from django.db.models import Q
from django.utils import timezone
from datetime import timedelta
from .models import Client, MessageEnvoye
import requests
from django.core.mail import send_mail



def generer_message(client, type_message='relance'):
    """Génère un message personnalisé pour un client"""
    
    if type_message == 'relance':
        jours = client.jours_depuis_dernier_achat() or 0
        produits = client.ventes.order_by('-date').first()
        nom_produit = produits.lignes.first().nom_produit if produits else ''
        
        messages = {
            'vip': f"Bonjour {client.nom_complet()}, vous êtes notre client VIP. Nous avons des nouveautés qui pourraient vous plaire !",
            'fidele': f"Bonjour {client.nom_complet()}, merci pour votre fidélité. Profitez de 10% sur votre prochain achat !",
            'nouveau': f"Bonjour {client.nom_complet()}, merci pour votre premier achat. Nous vous offrons 5% sur votre prochaine commande.",
            'inactif': f"Bonjour {client.nom_complet()}, cela fait {jours} jours que nous n'avons pas eu de vos nouvelles. Venez découvrir nos nouvelles collections !"
        }
        return messages.get(client.segment, messages['nouveau'])
    
    elif type_message == 'anniversaire':
        return f"Bonjour {client.nom_complet()}, joyeux anniversaire ! Profitez de 15% de réduction sur votre prochain achat."

import requests
from django.conf import settings

from urllib.parse import quote

def generer_lien_whatsapp(telephone, message):
    """
    Génère un lien wa.me qui ouvre WhatsApp avec le message pré-rempli.
    L'utilisateur doit cliquer — envoi non automatique.
    telephone : str — avec indicatif, ex: "22670180874"
    Retourne  : str (URL)
    """
    message_encode = quote(message)
    return f"https://wa.me/{telephone}?text={message_encode}"


def envoyer_whatsapp(telephone, message):
    """WhatsApp automatique impossible sans API officielle."""
    return False, "whatsapp_manuel", generer_lien_whatsapp(telephone, message)

def formater_telephone_bf(telephone):
    """
    Ajoute l'indicatif 226 si absent.
    "74415998" → "22674415998"
    """
    tel = telephone.strip().replace(' ', '').replace('-', '')
    if tel.startswith('+'):
        tel = tel[1:]
    if not tel.startswith('226'):
        tel = '226' + tel
    return tel

def envoyer_sms_ikoodi(telephones, message):
    """
    Envoie un SMS via l'API Ikoodi.

    telephones : str ou list — ex: "22670180874" ou ["22670180874", "22655995626"]
    message    : str
    Retourne   : (True, None) ou (False, message_erreur)
    """
    # Accepte un numéro unique ou une liste
    if isinstance(telephones, str):
        telephones = [telephones]

    telephones = [formater_telephone_bf(t) for t in telephones]

    url = f"https://api.ikoddi.com/api/v1/groups/{settings.IKOODI_ORGANIZATION_ID}/sms"

    print(f"[IKODDI DEBUG] Numéros envoyés : {telephones}")
    # print(f"[IKODDI DEBUG] Payload complet : {payload}")
    headers = {
        "Content-Type": "application/json",
        "x-api-key": settings.IKOODI_API_KEY,
    }

    payload = {
        "sentTo":           telephones,
        "message":          message,
        "from":             settings.IKOODI_SENDER,       
        "smsBroadCast":     "com 1",
        "countryStringCode": settings.IKOODI_COUNTRY_CODE,  
        "countryNumberCode": settings.IKOODI_COUNTRY_NUMBER, 
        "messageType":      "sms",
    }
    
    print(f"[IKODDI DEBUG] Payload complet : {payload}")  # ← ici après payload défini

    try:
        response = requests.post(url, json=payload, headers=headers, timeout=10)
        print(f"[IKODDI DEBUG] Réponse {response.status_code} : {response.text}")

        data = response.json()

        if response.status_code in (200, 201):
            return True, None
        else:
            return False, data.get("message", f"Erreur HTTP {response.status_code}")

    except requests.exceptions.Timeout:
        print("Je suis cici")
        return False, "Timeout — API Ikoodi injoignable"
    except Exception as e:
        print(e)
        return False, str(e)

# ─────────────────────────────────────────
# Email via Gmail (SMTP)
# ─────────────────────────────────────────

def envoyer_email(destinataire_email, sujet, message_texte, message_html=None):
    """
    Envoie un email via Gmail SMTP.
    Retourne (True, None) ou (False, message_erreur).
    """
    if not destinataire_email:
        return False, "Pas d'adresse email"

    try:
        send_mail(
            subject=sujet,
            message=message_texte,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[destinataire_email],
            html_message=message_html,   
            fail_silently=False,
        )
        return True, None
    except Exception as e:
        return False, str(e)

def envoyer_message(client, contenu, canal, campagne=None, boutique=None):
    """
    Point d'entrée unique pour tous les envois.
    canal : 'sms' | 'email' | 'whatsapp'
    Crée un MessageEnvoye et retourne (succes: bool, erreur: str|None).
    """
    succes, erreur = False, "Canal inconnu"

    if canal == 'sms':
        succes, erreur = envoyer_sms_ikoodi(client.telephone, contenu)

    elif canal == 'email':
        succes, erreur = envoyer_email(
            destinataire_email=client.email,
            sujet=f"Message de {boutique.nom}" if boutique else "Message",
            message_texte=contenu,
        )

    elif canal == 'whatsapp':
        succes, erreur = envoyer_whatsapp(client.telephone, contenu)

    # Enregistrement en base
    MessageEnvoye.objects.create(
        campagne=campagne,
        boutique=boutique,
        client=client,
        contenu=contenu,
        statut='envoye' if succes else 'erreur',
        erreur=erreur or '',         
        canal=canal,                
    )

    return succes, erreur
    
def campagne_relance():
    """Lance une campagne de relance automatique"""
    seuil = timezone.now() - timedelta(days=30)
    clients_inactifs = Client.objects.filter(
        Q(ventes__date__lt=seuil) | Q(ventes__isnull=True)
    ).distinct()
    
    relances = []
    for client in clients_inactifs:
        message = generer_message(client, 'relance')
        envoyer_sms_ikoodi(client.telephone, message)
        relances.append({
            'client': client.nom_complet(),
            'message': message,
            'status': 'envoyé'
        })
    
    return relances