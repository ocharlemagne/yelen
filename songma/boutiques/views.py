from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from clients.models import Boutique, ProfilUtilisateur


@login_required(login_url='/accounts/connexion/')
def liste_boutiques(request):
    boutiques = Boutique.objects.filter(proprietaire=request.user)
    return render(request, 'boutiques/liste.html', {'boutiques': boutiques})


@login_required(login_url='/accounts/connexion/')
def creer_boutique(request):
    # Vérifier si premium
    peut, message_erreur = Boutique.peut_creer_boutique(request.user)
    if not peut:
        messages.error(request, message_erreur)
        return redirect('boutiques:liste')

    if request.method == 'POST':
        nom           = request.POST.get('nom')
        type_activite = request.POST.get('type_activite', 'autre')
        pays          = request.POST.get('pays', 'Burkina Faso')
        ville         = request.POST.get('ville', '')
        description   = request.POST.get('description', '')

        boutique = Boutique.objects.create(
            proprietaire=request.user,
            nom=nom,
            type_activite=type_activite,
            pays=pays,
            ville=ville,
            description=description,
        )
        request.session['boutique_active_id'] = boutique.id
        messages.success(request, f"Boutique « {boutique.nom} » créée.")
        return redirect('dashboard:index')

    return render(request, 'boutiques/form.html', {
        'type_choices': Boutique.TYPE_CHOICES,
        'titre': 'Nouvelle boutique',
    })


@login_required(login_url='/accounts/connexion/')
def activer_boutique(request, pk):
    boutique = get_object_or_404(Boutique, pk=pk, proprietaire=request.user)
    request.session['boutique_active_id'] = boutique.id
    messages.success(request, f"Boutique active : {boutique.nom}")
    return redirect(request.META.get('HTTP_REFERER', 'dashboard:index'))


@login_required(login_url='/accounts/connexion/')
def modifier_boutique(request, pk):
    boutique = get_object_or_404(Boutique, pk=pk, proprietaire=request.user)
    if request.method == 'POST':
        boutique.nom           = request.POST.get('nom', boutique.nom)
        boutique.type_activite = request.POST.get('type_activite', boutique.type_activite)
        boutique.pays          = request.POST.get('pays', boutique.pays)
        boutique.ville         = request.POST.get('ville', boutique.ville)
        boutique.description   = request.POST.get('description', boutique.description)
        boutique.save()
        messages.success(request, "Boutique mise à jour.")
        return redirect('boutiques:liste')
    return render(request, 'boutiques/form.html', {
        'boutique': boutique,
        'type_choices': Boutique.TYPE_CHOICES,
        'titre': 'Modifier la boutique',
    })