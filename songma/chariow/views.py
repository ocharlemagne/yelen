# chariow/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from .models import ConfigurationChariow, CommandeChariow
from .services import ChariowService
from clients.models import Boutique

@login_required
def configuration(request):
    boutique = Boutique.objects.filter(proprietaire=request.user).first()
    if not boutique:
        messages.error(request, "Vous devez créer une boutique d'abord.")
        return redirect('boutiques:creer')
    
    config, _ = ConfigurationChariow.objects.get_or_create(boutique=boutique)
    
    if request.method == 'POST':
        config.api_key = request.POST.get('api_key', '').strip()
        config.boutique_id_chariow = request.POST.get('boutique_id', '').strip()
        config.actif = request.POST.get('actif') == 'on'
        config.synchro_auto = request.POST.get('synchro_auto') == 'on'
        config.save()
        
        if config.actif and config.api_key:
            messages.success(request, "Configuration Chariow sauvegardée avec succès !")
        else:
            messages.warning(request, "Configuration sauvegardée mais l'intégration est désactivée.")
        
        return redirect('chariow:configuration')
    
    return render(request, 'chariow/configuration.html', {
        'config': config,
        'is_configured': config.actif and bool(config.api_key)
    })

@login_required
def synchroniser_produits(request):
    """Synchronise les produits vers Chariow"""
    boutique = Boutique.objects.filter(proprietaire=request.user).first()
    if not boutique:
        messages.error(request, "Boutique non trouvée.")
        return redirect('boutiques:creer')
    
    try:
        service = ChariowService(boutique)
        
        if not service.is_configured():
            messages.warning(request, "Veuillez configurer l'intégration Chariow d'abord.")
            return redirect('chariow:configuration')
        
        resultats = service.synchroniser_produits()
        
        if isinstance(resultats, dict) and resultats.get('error'):
            messages.error(request, resultats['error'])
        else:
            nb_success = sum(1 for r in resultats if r['status'] == 'success')
            nb_error = len(resultats) - nb_success
            
            if nb_error > 0:
                # Afficher les erreurs en détail
                for r in resultats:
                    if r['status'] == 'error':
                        messages.error(request, f"{r['produit']}: {r.get('erreur', 'Erreur inconnue')}")
                messages.warning(request, f"{nb_success} produits synchronisés, {nb_error} erreurs.")
            else:
                messages.success(request, f"{nb_success} produits synchronisés avec Chariow.")
                
    except Exception as e:
        messages.error(request, f"Erreur de synchronisation: {str(e)}")
    
    return redirect('chariow:configuration')

@login_required
def commandes(request):
    """Liste des commandes Chariow"""
    boutique = Boutique.objects.filter(proprietaire=request.user).first()
    if not boutique:
        messages.error(request, "Boutique non trouvée.")
        return redirect('boutiques:creer')
    
    commandes = CommandeChariow.objects.filter(boutique=boutique)
    
    # Filtrer par statut
    statut_filter = request.GET.get('statut')
    if statut_filter:
        commandes = commandes.filter(statut=statut_filter)
    
    config = ConfigurationChariow.objects.filter(boutique=boutique).first()
    is_configured = config and config.actif and bool(config.api_key)
    
    context = {
        'commandes': commandes,
        'is_configured': is_configured,
        'total_commandes': commandes.count(),
        'commandes_importees': commandes.filter(statut='importee').count(),
        'commandes_validees': commandes.filter(statut='validee').count(),
    }
    return render(request, 'chariow/commandes.html', context)

@login_required
def importer_commandes(request):
    """Importe les commandes depuis Chariow"""
    boutique = Boutique.objects.filter(proprietaire=request.user).first()
    if not boutique:
        messages.error(request, "Boutique non trouvée.")
        return redirect('boutiques:creer')
    
    try:
        service = ChariowService(boutique)
        
        if not service.is_configured():
            messages.warning(request, "Veuillez configurer l'intégration Chariow d'abord.")
            return redirect('chariow:configuration')
        
        resultats = service.importer_commandes()
        messages.success(request, f"{len(resultats)} commandes importées depuis Chariow.")
                
    except Exception as e:
        messages.error(request, f"Erreur d'import: {str(e)}")
    
    return redirect('chariow:commandes')

@login_required
def transformer_commande(request, pk):
    """Transforme une commande Chariow en vente locale"""
    boutique = Boutique.objects.filter(proprietaire=request.user).first()
    if not boutique:
        messages.error(request, "Boutique non trouvée.")
        return redirect('boutiques:creer')
    
    commande = get_object_or_404(CommandeChariow, pk=pk, boutique=boutique)
    
    if commande.statut != 'importee':
        messages.warning(request, "Cette commande a déjà été traitée.")
        return redirect('chariow:commandes')
    
    try:
        service = ChariowService(boutique)
        
        if not service.is_configured():
            messages.warning(request, "L'intégration Chariow n'est pas configurée.")
            return redirect('chariow:configuration')
        
        vente = service.transformer_commande_en_vente(commande)
        messages.success(request, f"Commande transformée en vente #{vente.id}")
        
    except Exception as e:
        messages.error(request, f"Erreur: {str(e)}")
    
    return redirect('chariow:commandes')



# chariow/views.py
@login_required
def importer_produits(request):
    """Importe les produits depuis Chariow vers Songma"""
    boutique = Boutique.objects.filter(proprietaire=request.user).first()
    if not boutique:
        messages.error(request, "Boutique non trouvée.")
        return redirect('boutiques:creer')
    
    try:
        service = ChariowService(boutique)
        
        if not service.is_configured():
            messages.warning(request, "Veuillez configurer l'intégration Chariow d'abord.")
            return redirect('chariow:configuration')
        
        resultats = service.importer_produits()
        
        success_count = sum(1 for r in resultats if r['status'] == 'success')
        error_count = sum(1 for r in resultats if r['status'] == 'error')
        
        if error_count > 0:
            for r in resultats:
                if r['status'] == 'error':
                    messages.error(request, f"{r['produit']}: {r.get('erreur', 'Erreur inconnue')}")
            messages.warning(request, f"{success_count} produits importés, {error_count} erreurs.")
        else:
            messages.success(request, f"{success_count} produits importés depuis Chariow.")
                
    except Exception as e:
        messages.error(request, f"Erreur d'import: {str(e)}")
    
    return redirect('chariow:configuration')



# chariow/views.py
@login_required
def importer_ventes(request):
    """Importe les ventes depuis Chariow"""
    boutique = Boutique.objects.filter(proprietaire=request.user).first()
    if not boutique:
        messages.error(request, "Boutique non trouvee.")
        return redirect('boutiques:creer')
    
    try:
        service = ChariowService(boutique)
        
        if not service.is_configured():
            messages.warning(request, "Veuillez configurer l'integration Chariow d'abord.")
            return redirect('chariow:configuration')
        
        resultats = service.importer_commandes()  # Utilise la methode qui appelle /sales
        messages.success(request, f"{len(resultats)} ventes importees depuis Chariow.")
                
    except Exception as e:
        messages.error(request, f"Erreur d'import: {str(e)}")
    
    return redirect('chariow:configuration')