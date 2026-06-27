# social_media/views.py
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from django.db.models import Q
from .models import PostSocial, PlateformeSociale, TemplatePost
from clients.models import Boutique
import json

@login_required
def index(request):
    boutique = Boutique.objects.filter(proprietaire=request.user).first()
    if not boutique:
        return redirect('boutiques:creer')
    return render(request, 'social/index.html', {'boutique': boutique})

@login_required
def liste_posts(request):
    boutique = Boutique.objects.filter(proprietaire=request.user).first()
    if not boutique:
        messages.error(request, "Vous devez créer une boutique d'abord.")
        return redirect('boutiques:creer')
    
    posts = PostSocial.objects.filter(boutique=boutique)
    
    # Filtrage par statut
    statut_filter = request.GET.get('statut')
    if statut_filter:
        posts = posts.filter(statut=statut_filter)
    
    context = {
        'posts': posts,
        'total_posts': posts.count(),
        'brouillons': posts.filter(statut='brouillon').count(),
        'planifies': posts.filter(statut='planifie').count(),
        'envoyes': posts.filter(statut='envoye').count(),
    }
    return render(request, 'social/posts.html', context)

@login_required
def creer_post(request):
    boutique = Boutique.objects.filter(proprietaire=request.user).first()
    if not boutique:
        messages.error(request, "Vous devez créer une boutique d'abord.")
        return redirect('boutiques:creer')
    
    plateformes = PlateformeSociale.objects.filter(boutique=boutique, actif=True)
    templates = TemplatePost.objects.filter(boutique=boutique)
    
    if request.method == 'POST':
        try:
            # Récupérer les données
            titre = request.POST.get('titre')
            contenu = request.POST.get('contenu')
            date_programmation = request.POST.get('date_programmation')
            plateformes_ids = request.POST.getlist('plateformes')
            
            # Créer le post
            post = PostSocial.objects.create(
                boutique=boutique,
                titre=titre,
                contenu=contenu,
                date_programmation=date_programmation or timezone.now(),
                hashtags=request.POST.get('hashtags', ''),
                statut='brouillon' if not date_programmation else 'planifie',
                contenu_facebook=request.POST.get('contenu_facebook', ''),
                contenu_instagram=request.POST.get('contenu_instagram', ''),
                contenu_linkedin=request.POST.get('contenu_linkedin', ''),
                contenu_tiktok=request.POST.get('contenu_tiktok', ''),
                contenu_twitter=request.POST.get('contenu_twitter', ''),
                contenu_whatsapp=request.POST.get('contenu_whatsapp', ''),
            )
            
            # Ajouter les plateformes
            if plateformes_ids:
                post.plateformes.set(plateformes_ids)
            
            # Gérer l'image
            if request.FILES.get('image'):
                post.image = request.FILES['image']
                post.save()
            
            # Si le post est planifié, ajouter à la file d'attente
            if post.statut == 'planifie':
                # Logique pour planifier l'envoi (à implémenter avec Celery ou cron)
                pass
            
            messages.success(request, f"Post '{post.titre}' créé avec succès.")
            
            # Rediriger selon l'action
            if request.POST.get('action') == 'publier_maintenant':
                # Publier immédiatement
                post.statut = 'envoye'
                post.date_envoi = timezone.now()
                post.save()
                messages.success(request, "Post publié immédiatement.")
                return redirect('social:posts')
            
            return redirect('social:posts')
            
        except Exception as e:
            messages.error(request, f"Erreur: {str(e)}")
    
    context = {
        'plateformes': plateformes,
        'templates': templates,
        'date_now': timezone.now(),
        'hashtags_suggestions': '#Songma #PME #Afrique #Business #Entrepreneuriat #Commerce'
    }
    return render(request, 'social/creer.html', context)

@login_required
def modifier_post(request, pk):
    boutique = Boutique.objects.filter(proprietaire=request.user).first()
    if not boutique:
        messages.error(request, "Vous devez créer une boutique d'abord.")
        return redirect('boutiques:creer')
    
    post = get_object_or_404(PostSocial, pk=pk, boutique=boutique)
    plateformes = PlateformeSociale.objects.filter(boutique=boutique, actif=True)
    templates = TemplatePost.objects.filter(boutique=boutique)
    
    if request.method == 'POST':
        try:
            post.titre = request.POST.get('titre')
            post.contenu = request.POST.get('contenu')
            post.date_programmation = request.POST.get('date_programmation') or timezone.now()
            post.hashtags = request.POST.get('hashtags', '')
            post.contenu_facebook = request.POST.get('contenu_facebook', '')
            post.contenu_instagram = request.POST.get('contenu_instagram', '')
            post.contenu_linkedin = request.POST.get('contenu_linkedin', '')
            post.contenu_tiktok = request.POST.get('contenu_tiktok', '')
            post.contenu_twitter = request.POST.get('contenu_twitter', '')
            post.contenu_whatsapp = request.POST.get('contenu_whatsapp', '')
            
            plateformes_ids = request.POST.getlist('plateformes')
            if plateformes_ids:
                post.plateformes.set(plateformes_ids)
            
            if request.FILES.get('image'):
                post.image = request.FILES['image']
            
            # Mettre à jour le statut
            if post.statut == 'brouillon' and post.date_programmation:
                post.statut = 'planifie'
            elif post.statut == 'planifie' and not post.date_programmation:
                post.statut = 'brouillon'
            
            post.save()
            messages.success(request, f"Post '{post.titre}' modifié avec succès.")
            
            if request.POST.get('action') == 'publier_maintenant':
                post.statut = 'envoye'
                post.date_envoi = timezone.now()
                post.save()
                messages.success(request, "Post publié immédiatement.")
                return redirect('social:posts')
            
            return redirect('social:posts')
            
        except Exception as e:
            messages.error(request, f"Erreur: {str(e)}")
    
    context = {
        'post': post,
        'plateformes': plateformes,
        'templates': templates,
        'hashtags_suggestions': '#Songma #PME #Afrique #Business #Entrepreneuriat #Commerce'
    }
    return render(request, 'social/modifier.html', context)

@login_required
def supprimer_post(request, pk):
    boutique = Boutique.objects.filter(proprietaire=request.user).first()
    post = get_object_or_404(PostSocial, pk=pk, boutique=boutique)
    
    if request.method == 'POST':
        titre = post.titre
        post.delete()
        messages.success(request, f"Post '{titre}' supprimé.")
        return redirect('social:posts')
    
    return render(request, 'social/confirmer_suppression.html', {'post': post})

@login_required
def dupliquer_post(request, pk):
    boutique = Boutique.objects.filter(proprietaire=request.user).first()
    post_original = get_object_or_404(PostSocial, pk=pk, boutique=boutique)
    
    # Dupliquer le post
    nouveau_post = PostSocial.objects.create(
        boutique=boutique,
        titre=f"{post_original.titre} (copie)",
        contenu=post_original.contenu,
        hashtags=post_original.hashtags,
        contenu_facebook=post_original.contenu_facebook,
        contenu_instagram=post_original.contenu_instagram,
        contenu_linkedin=post_original.contenu_linkedin,
        contenu_tiktok=post_original.contenu_tiktok,
        contenu_twitter=post_original.contenu_twitter,
        contenu_whatsapp=post_original.contenu_whatsapp,
        date_programmation=timezone.now() + timezone.timedelta(days=1),
        statut='brouillon'
    )
    
    # Copier les plateformes
    for plateforme in post_original.plateformes.all():
        nouveau_post.plateformes.add(plateforme)
    
    messages.success(request, f"Post '{post_original.titre}' dupliqué avec succès.")
    return redirect('social:modifier', nouveau_post.pk)

@login_required
def templates_list(request):
    boutique = Boutique.objects.filter(proprietaire=request.user).first()
    if not boutique:
        messages.error(request, "Vous devez créer une boutique d'abord.")
        return redirect('boutiques:creer')
    
    templates = TemplatePost.objects.filter(boutique=boutique)
    
    if request.method == 'POST':
        # Créer un nouveau template
        template = TemplatePost.objects.create(
            boutique=boutique,
            nom=request.POST.get('nom'),
            categorie=request.POST.get('categorie'),
            contenu=request.POST.get('contenu'),
            hashtags=request.POST.get('hashtags', ''),
            variables=request.POST.get('variables', '').split(',')
        )
        messages.success(request, f"Template '{template.nom}' créé.")
        return redirect('social:templates')
    
    return render(request, 'social/templates.html', {'templates': templates})

@login_required
def utiliser_template(request, pk):
    """Utiliser un template pour créer un nouveau post"""
    boutique = Boutique.objects.filter(proprietaire=request.user).first()
    template = get_object_or_404(TemplatePost, pk=pk, boutique=boutique)
    
    # Créer un post à partir du template
    post = PostSocial.objects.create(
        boutique=boutique,
        titre=f"Post depuis template: {template.nom}",
        contenu=template.contenu,
        hashtags=template.hashtags,
        date_programmation=timezone.now() + timezone.timedelta(days=1),
        statut='brouillon'
    )
    
    messages.success(request, f"Post créé depuis le template '{template.nom}'.")
    return redirect('social:modifier', post.pk)