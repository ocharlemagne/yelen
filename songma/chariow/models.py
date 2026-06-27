# chariow/models.py
from django.db import models
from clients.models import Boutique, Produit, Vente
from django.utils import timezone

class ConfigurationChariow(models.Model):
    boutique = models.OneToOneField(Boutique, on_delete=models.CASCADE, related_name='config_chariow')
    api_key = models.CharField(max_length=255)
    api_secret = models.CharField(max_length=255)
    boutique_id_chariow = models.CharField(max_length=100, blank=True)
    synchro_auto = models.BooleanField(default=True)
    derniere_synchro = models.DateTimeField(null=True, blank=True)
    actif = models.BooleanField(default=False)
    webhook_secret = models.CharField(max_length=255, blank=True)
    
    def __str__(self):
        return f"Config Chariow - {self.boutique.nom}"

class ProduitChariow(models.Model):
    produit = models.OneToOneField(Produit, on_delete=models.CASCADE, related_name='chariow')
    id_chariow = models.CharField(max_length=100)
    url_produit = models.URLField(blank=True)
    derniere_synchro = models.DateTimeField(null=True, blank=True)
    est_synchro = models.BooleanField(default=False)
    
    def __str__(self):
        return f"Chariow - {self.produit.nom}"

class CommandeChariow(models.Model):
    STATUT_CHOICES = [
        ('importee', 'Importée'),
        ('en_attente', 'En attente de validation'),
        ('validee', 'Validée'),
        ('expediee', 'Expédiée'),
        ('livree', 'Livrée'),
        ('annulee', 'Annulée'),
    ]
    
    boutique = models.ForeignKey(Boutique, on_delete=models.CASCADE, related_name='commandes_chariow')
    vente = models.ForeignKey(Vente, on_delete=models.SET_NULL, null=True, blank=True)
    id_chariow = models.CharField(max_length=100, unique=True)
    client_nom = models.CharField(max_length=200)
    client_telephone = models.CharField(max_length=20)
    client_email = models.EmailField(blank=True)
    adresse_livraison = models.TextField()
    montant_total = models.DecimalField(max_digits=12, decimal_places=0)
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='importee')
    date_commande = models.DateTimeField()
    date_import = models.DateTimeField(auto_now_add=True)
    notes = models.TextField(blank=True)
    livraison = models.JSONField(default=dict, blank=True)  # Infos de livraison
    
    class Meta:
        ordering = ['-date_commande']
        verbose_name = 'Commande Chariow'
    
    def __str__(self):
        return f"Commande Chariow {self.id_chariow} - {self.client_nom}"

class LigneCommandeChariow(models.Model):
    commande = models.ForeignKey(CommandeChariow, on_delete=models.CASCADE, related_name='lignes')
    produit = models.ForeignKey(Produit, on_delete=models.SET_NULL, null=True, blank=True)
    id_produit_chariow = models.CharField(max_length=100)
    nom_produit = models.CharField(max_length=200)
    quantite = models.DecimalField(max_digits=10, decimal_places=2)
    prix_unitaire = models.DecimalField(max_digits=12, decimal_places=0)
    sous_total = models.DecimalField(max_digits=12, decimal_places=0, editable=False)
    
    def save(self, *args, **kwargs):
        self.sous_total = self.quantite * self.prix_unitaire
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"{self.nom_produit} x{self.quantite}"