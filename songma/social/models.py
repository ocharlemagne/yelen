# social_media/models.py
from django.db import models
from clients.models import Boutique
from django.utils import timezone

class PlateformeSociale(models.Model):
    PLATEFORMES = [
        ('facebook', 'Facebook'),
        ('instagram', 'Instagram'),
        ('linkedin', 'LinkedIn'),
        ('tiktok', 'TikTok'),
        ('twitter', 'Twitter/X'),
        ('whatsapp', 'WhatsApp Business'),
    ]
    
    boutique = models.ForeignKey(Boutique, on_delete=models.CASCADE, related_name='plateformes')
    nom = models.CharField(max_length=50, choices=PLATEFORMES)
    url = models.URLField(blank=True)
    actif = models.BooleanField(default=True)
    
    def __str__(self):
        return f"{self.boutique.nom} - {self.get_nom_display()}"

class PostSocial(models.Model):
    STATUT_CHOICES = [
        ('brouillon', 'Brouillon'),
        ('planifie', 'Planifié'),
        ('envoye', 'Envoyé'),
        ('echec', 'Échec'),
    ]
    
    boutique = models.ForeignKey(Boutique, on_delete=models.CASCADE, related_name='posts')
    plateformes = models.ManyToManyField(PlateformeSociale)
    
    titre = models.CharField(max_length=200)
    contenu = models.TextField()
    image = models.ImageField(upload_to='social_posts/', blank=True, null=True)
    
    # Adaptation par plateforme
    contenu_facebook = models.TextField(blank=True)
    contenu_instagram = models.TextField(blank=True)
    contenu_linkedin = models.TextField(blank=True)
    contenu_tiktok = models.TextField(blank=True)
    contenu_twitter = models.TextField(blank=True, max_length=280)
    contenu_whatsapp = models.TextField(blank=True)
    
    hashtags = models.CharField(max_length=500, blank=True, help_text="Séparés par des virgules")
    date_programmation = models.DateTimeField()
    date_envoi = models.DateTimeField(null=True, blank=True)
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='brouillon')
    date_creation = models.DateTimeField(auto_now_add=True)
    resultat = models.JSONField(default=dict, blank=True)  # Stats d'engagement
    erreur = models.TextField(blank=True)
    
    class Meta:
        ordering = ['-date_programmation']
        verbose_name = 'Post social'
    
    def __str__(self):
        return f"{self.titre} - {self.date_programmation}"
    
    def get_contenu_adapte(self, plateforme):
        """Retourne le contenu adapté pour une plateforme spécifique"""
        mapping = {
            'facebook': self.contenu_facebook or self.contenu,
            'instagram': self.contenu_instagram or self.contenu,
            'linkedin': self.contenu_linkedin or self.contenu,
            'tiktok': self.contenu_tiktok or self.contenu,
            'twitter': self.contenu_twitter or self.contenu[:280],
            'whatsapp': self.contenu_whatsapp or self.contenu,
        }
        return mapping.get(plateforme, self.contenu)

class TemplatePost(models.Model):
    CATEGORIE_CHOICES = [
        ('promo', 'Promotion'),
        ('info', 'Information'),
        ('story', 'Histoire'),
        ('temoignage', 'Témoignage'),
        ('produit', 'Présentation produit'),
        ('event', 'Événement'),
        ('autre', 'Autre'),
    ]
    
    boutique = models.ForeignKey(Boutique, on_delete=models.CASCADE, related_name='templates_posts')
    nom = models.CharField(max_length=100)
    categorie = models.CharField(max_length=20, choices=CATEGORIE_CHOICES, default='autre')
    contenu = models.TextField()
    hashtags = models.CharField(max_length=500, blank=True)
    variables = models.JSONField(default=list)  # Liste des variables personnalisables
    
    def __str__(self):
        return self.nom