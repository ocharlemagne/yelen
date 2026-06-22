from django.shortcuts import render
from clients.models import Client, Transaction
from django.contrib.auth.decorators import login_required
from django.utils import timezone


@login_required(login_url='/accounts/connexion/')
def index(request):
    contexte = {
        'today': timezone.now(),
        'nb_clients': Client.objects.count(),
        'nb_vip': Client.objects.filter(segment='vip').count(),
        'nb_fideles': Client.objects.filter(segment='fidele').count(),
        'nb_nouveaux': Client.objects.filter(segment='nouveau').count(),
        'nb_inactifs': Client.objects.filter(segment='inactif').count(),
        'total_ventes': Transaction.objects.aggregate(
            total=__import__('django.db.models', fromlist=['Sum']).Sum('montant')
        )['total'] or 0,
        'derniers_clients': Client.objects.all()[:5],
        'dernieres_transactions': Transaction.objects.select_related('client').all()[:3],
    }
    return render(request, 'dashboard/index.html', contexte)