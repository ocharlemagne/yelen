# formalites/views.py
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from .models import DemarcheAdministrative, EtapeFormalite
from clients.models import Boutique

@login_required
def liste_demarches(request):
    boutique = Boutique.objects.filter(proprietaire=request.user).first()
    if not boutique:
        messages.error(request, "Vous devez créer une boutique d'abord.")
        return redirect('boutiques:creer')
    
    statut_filter = request.GET.get('statut')
    demarches = DemarcheAdministrative.objects.filter(boutique=boutique)
    if statut_filter:
        demarches = demarches.filter(statut=statut_filter)
    
    return render(request, 'formalites/liste.html', {'demarches': demarches})

@login_required
def creer_demarche(request):
    boutique = Boutique.objects.filter(proprietaire=request.user).first()
    if not boutique:
        messages.error(request, "Vous devez créer une boutique d'abord.")
        return redirect('boutiques:creer')
    
    if request.method == 'POST':
        demarche = DemarcheAdministrative.objects.create(
            boutique=boutique,
            categorie=request.POST.get('categorie'),
            titre=request.POST.get('titre'),
            description=request.POST.get('description'),
            date_limite=request.POST.get('date_limite') or None,
            documents=request.POST.getlist('documents')
        )
        messages.success(request, f"Démarche '{demarche.titre}' créée.")
        return redirect('formalites:detail', demarche.pk)
    
    return render(request, 'formalites/creer.html')

@login_required
def detail_demarche(request, pk):
    boutique = Boutique.objects.filter(proprietaire=request.user).first()
    demarche = get_object_or_404(DemarcheAdministrative, pk=pk, boutique=boutique)
    return render(request, 'formalites/detail.html', {'demarche': demarche})