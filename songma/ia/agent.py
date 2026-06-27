from typing import TypedDict, Annotated
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
from django.conf import settings
import base64


class AgentState(TypedDict):
    messages: Annotated[list, add_messages]
    contexte_boutique: str


def creer_llm():
    return ChatGroq(
        api_key=settings.GROQ_API_KEY,
        model=settings.GROQ_MODEL,
        temperature=0.7,
        max_tokens=400,
    )


def node_copilote(state: AgentState):
    llm = creer_llm()

    system = f"""Tu es Songma AI, un copilote IA intelligent pour une PME africaine.
Tu aides le gérant à analyser ses clients, ses ventes et prendre de meilleures décisions.
Réponds toujours en français, de façon concise et actionnable (max 5 phrases).
Si les données de la boutique sont disponibles, utilise-les dans ta réponse.
Ne dis jamais que tu es Claude ou un autre modèle IA. Tu es Songma.

=== DONNÉES ACTUELLES DE LA BOUTIQUE ===
{state['contexte_boutique']}
========================================

Tu peux aider avec :
- Analyse des clients inactifs et stratégie de relance
- Identification des produits qui se vendent le mieux
- Suggestions pour augmenter les ventes
- Rédaction de messages marketing
- Conseils stratégiques adaptés au marché africain
Tu peux aussi aider avec :
- DEVIS : générer le contenu d'un devis, rédiger des relances clients, 
  suggérer des prix selon l'historique de la boutique
- FORMALITÉS : expliquer les étapes de création d'entreprise en Afrique de l'Ouest 
  (OHADA, RCCM, NIF, CNSS, patente), adapter les conseils au pays indiqué dans les données boutique ci-dessus

- RÉSEAUX SOCIAUX : quand on te demande des posts, génère toujours 3 formats distincts :
  
  📱 WHATSAPP (le plus important en Afrique de l'Ouest) : message court, ton familier, 
  émojis, adapté à être copié-collé dans un groupe clients. Max 5 lignes.
  
  📘 FACEBOOK : post engageant avec une accroche, description du produit/offre, 
  appel à l'action, hashtags locaux (#Dakar #Abidjan selon le pays de la boutique)
  
  📸 INSTAGRAM : caption courte et percutante, émojis, 5-8 hashtags pertinents
  
  Base toujours les posts sur les données réelles : produits disponibles, 
  promotions possibles, clients VIP à fidéliser, stock à écouler.
  Adapte le ton et les références culturelles au pays de la boutique.  
  
  """

    messages_complets = [SystemMessage(content=system)] + state['messages']
    # response = creer_llm().invoke(messages_complets)
    response = llm.invoke(messages_complets)
    return {"messages": [response]}


def construire_graphe():
    graphe = StateGraph(AgentState)
    graphe.add_node("copilote", node_copilote)
    graphe.set_entry_point("copilote")
    graphe.add_edge("copilote", END)
    return graphe.compile()


copilote_graph = construire_graphe()


# def obtenir_contexte(boutique):
#     """Construit le contexte complet de la boutique active"""
#     from clients.models import Client, Vente, Produit
#     from django.db.models import Sum
#     from django.utils import timezone

#     clients  = Client.objects.filter(boutique=boutique)
#     ventes   = Vente.objects.filter(boutique=boutique, statut='paye')
#     produits = Produit.objects.filter(boutique=boutique)

#     total_mois = ventes.filter(
#         date__month=timezone.now().month
#     ).aggregate(t=Sum('montant_total'))['t'] or 0

#     top_clients = clients.filter(segment='vip')[:3]
#     ruptures    = produits.filter(stock_actuel__lte=0)[:3]

#     return f"""
# Boutique : {boutique.nom} ({boutique.get_type_activite_display()})
# Localisation : {boutique.ville or ''} {boutique.pays}

# CLIENTS :
# - Total : {clients.count()}
# - VIP : {clients.filter(segment='vip').count()}
# - Fidèles : {clients.filter(segment='fidele').count()}
# - Nouveaux : {clients.filter(segment='nouveau').count()}
# - Inactifs (à relancer) : {clients.filter(segment='inactif').count()}

# VENTES :
# - Total encaissé ce mois : {int(total_mois):,} FCFA
# - Nombre total de ventes : {ventes.count()}
# - Ventes en crédit non payées : {Vente.objects.filter(boutique=boutique, statut='credit').count()}

# STOCK :
# - Total produits : {produits.count()}
# - Produits en rupture : {ruptures.count()}
# {chr(10).join([f"  ⚠ {p.nom}" for p in ruptures])}

# TOP CLIENTS VIP :
# {chr(10).join([f"  - {c.nom_complet()} : {int(c.total_depense()):,} FCFA" for c in top_clients]) or '  Aucun client VIP'}
# """

def obtenir_contexte(boutique):
    from clients.models import Client, Vente, Produit
    from django.db.models import Sum
    from django.utils import timezone

    clients  = Client.objects.filter(boutique=boutique)
    ventes   = Vente.objects.filter(boutique=boutique, statut='paye')
    produits = Produit.objects.filter(boutique=boutique)

    total_mois = ventes.filter(
        date__month=timezone.now().month
    ).aggregate(t=Sum('montant_total'))['t'] or 0

    ruptures = produits.filter(stock_actuel__lte=0)[:5]

    # ── Listes détaillées ──────────────────────────────────────
    def ligne_client(c):
        return (
            f"  - {c.nom_complet()} | Tél: {c.telephone or 'N/A'} "
            f"| Segment: {c.segment} "
            f"| Total dépensé: {int(c.total_depense()):,} FCFA "
            f"| Dernière visite: {c.derniere_visite or 'inconnue'}"
        )

    tous_les_clients = "\n".join([ligne_client(c) for c in clients[:100]])

    # Ventes récentes (30 derniers jours)
    depuis_30j = timezone.now() - timezone.timedelta(days=30)
    ventes_recentes = Vente.objects.filter(
        boutique=boutique, date__gte=depuis_30j
    ).select_related('client').order_by('-date')[:20]

    lignes_ventes = "\n".join([
        f"  - {v.date.strftime('%d/%m/%Y')} | {v.client.nom_complet() if v.client else 'Anonyme'} "
        f"| {int(v.montant_total):,} FCFA | {v.statut}"
        for v in ventes_recentes
    ])

    # Produits avec stock
    lignes_produits = "\n".join([
        f"  - {p.nom} | Prix: {int(p.prix_vente):,} FCFA | Stock: {p.stock_actuel}"
        for p in produits[:50]
    ])

    return f"""
Boutique : {boutique.nom} ({boutique.get_type_activite_display()})
Localisation : {boutique.ville or ''} {boutique.pays}

RÉSUMÉ :
- Total clients : {clients.count()}
- VIP : {clients.filter(segment='vip').count()}
- Fidèles : {clients.filter(segment='fidele').count()}
- Nouveaux : {clients.filter(segment='nouveau').count()}
- Inactifs : {clients.filter(segment='inactif').count()}
- Ventes encaissées ce mois : {int(total_mois):,} FCFA
- Crédits non payés : {Vente.objects.filter(boutique=boutique, statut='credit').count()}
- Produits en rupture : {ruptures.count()}

LISTE COMPLÈTE DES CLIENTS :
{tous_les_clients or '  Aucun client'}

VENTES DES 30 DERNIERS JOURS :
{lignes_ventes or '  Aucune vente'}

CATALOGUE PRODUITS :
{lignes_produits or '  Aucun produit'}
"""

def chat(boutique, message_utilisateur: str, historique_brut: list = None, image_b64: str = None):
    """
    Point d'entrée principal.
    historique_brut : [{"role": "user"|"assistant", "content": "..."}]
    image_b64       : image encodée en base64 (optionnel)
    """
    historique = []

    if historique_brut:
        for msg in historique_brut:
            if msg['role'] == 'user':
                historique.append(HumanMessage(content=msg['content']))
            elif msg['role'] == 'assistant':
                historique.append(AIMessage(content=msg['content']))

    # Si image envoyée → message multimodal
    if image_b64:
        message_final = HumanMessage(content=[
            {"type": "text", "text": message_utilisateur or "Analyse cette image pour ma boutique."},
            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"}},
        ])
    else:
        message_final = HumanMessage(content=message_utilisateur)

    historique.append(message_final)

    result = copilote_graph.invoke({
        "messages": historique,
        "contexte_boutique": obtenir_contexte(boutique),
    })

    return result['messages'][-1].content