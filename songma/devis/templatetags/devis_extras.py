# devis/templatetags/devis_extras.py
from django import template

register = template.Library()

@register.filter
def sum_values(queryset, field_name):
    """Calcule la somme d'un champ sur un queryset"""
    if not queryset:
        return 0
    total = 0
    for item in queryset:
        value = getattr(item, field_name, 0)
        if value:
            total += value
    return total