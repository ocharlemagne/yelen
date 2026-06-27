# clients/templatetags/boutique_tags.py
from django import template
from clients.models import Boutique

register = template.Library()

@register.simple_tag
def get_boutique_active(request):
    if not request.user.is_authenticated:
        return None
    boutique_id = request.session.get('boutique_active_id')
    if boutique_id:
        boutique = Boutique.objects.filter(
            id=boutique_id, proprietaire=request.user
        ).first()
        if boutique:
            return boutique
    boutique = Boutique.objects.filter(proprietaire=request.user).first()
    if boutique:
        request.session['boutique_active_id'] = boutique.id
    return boutique