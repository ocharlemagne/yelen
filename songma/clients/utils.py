# clients/utils.py
from .models import Boutique
from django.shortcuts import redirect


def get_boutique_active(request):
    """
    Retourne la boutique active de l'utilisateur.
    Si l'utilisateur a plusieurs boutiques, on utilise
    celle stockée en session. Sinon la première.
    """
    boutique_id = request.session.get('boutique_active_id')

    if boutique_id:
        boutique = Boutique.objects.filter(
            id=boutique_id, proprietaire=request.user
        ).first()
        if boutique:
            return boutique

    # Par défaut : première boutique
    boutique = Boutique.objects.filter(
        proprietaire=request.user
    ).first()

    if boutique:
        request.session['boutique_active_id'] = boutique.id

    return boutique