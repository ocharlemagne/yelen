from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from clients.models import Boutique


@login_required
def generateur_posts(request):
    boutique = Boutique.objects.filter(proprietaire=request.user).first()
    
    types_posts = [
        {'id': 'promo',    'label': 'Promotion / Soldes',      'icon': 'ti-tag'},
        {'id': 'produit',  'label': 'Mise en avant produit',   'icon': 'ti-package'},
        {'id': 'relance',  'label': 'Relance clients inactifs', 'icon': 'ti-user-off'},
        {'id': 'rupture',  'label': 'Alerte stock limité',     'icon': 'ti-alert-triangle'},
        {'id': 'fidelite', 'label': 'Programme fidélité',      'icon': 'ti-heart'},
    ]
    
    return render(request, 'marketing/posts.html', {
        'boutique': boutique,
        'types_posts': types_posts,
    })