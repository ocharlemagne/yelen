# devis/models.py
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from clients.models import Client, Boutique, Produit

class Devis(models.Model):
    STATUS_CHOICES = [
        ('brouillon', 'Brouillon'),
        ('envoye', 'Envoyé'),
        ('accepte', 'Accepté'),
        ('refuse', 'Refusé'),
        ('transforme', 'Transformé en vente'),
    ]
    
    boutique = models.ForeignKey(Boutique, on_delete=models.CASCADE, related_name='devis')
    client = models.ForeignKey(Client, on_delete=models.SET_NULL, null=True, blank=True, related_name='devis')
    client_nom = models.CharField(max_length=200)  # Snapshot
    client_telephone = models.CharField(max_length=20)
    client_email = models.EmailField(blank=True)
    
    numero = models.CharField(max_length=50, unique=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    date_expiration = models.DateTimeField()
    date_envoi = models.DateTimeField(null=True, blank=True)
    
    remise = models.DecimalField(max_digits=5, decimal_places=2, default=0)  # Pourcentage
    montant_total = models.DecimalField(max_digits=12, decimal_places=0, default=0)
    note = models.TextField(blank=True)
    conditions = models.TextField(blank=True, default="Paiement à la livraison")
    statut = models.CharField(max_length=20, choices=STATUS_CHOICES, default='brouillon')
    
    class Meta:
        ordering = ['-date_creation']
        verbose_name = 'Devis'
        
    def __str__(self):
        return f"Devis {self.numero} - {self.client_nom}"
    
    def save(self, *args, **kwargs):
        if not self.numero:
            self.numero = self.generer_numero()
        super().save(*args, **kwargs)
    
    def generer_numero(self):
        prefix = "DEV"
        annee = timezone.now().strftime("%Y")
        mois = timezone.now().strftime("%m")
        dernier = Devis.objects.filter(numero__startswith=f"{prefix}-{annee}{mois}").count()
        return f"{prefix}-{annee}{mois}-{dernier+1:04d}"
    
    def total_ht(self):
        return sum(ligne.sous_total for ligne in self.lignes.all())
    
    def total_ttc(self):
        total = self.total_ht()
        if self.remise:
            total = total * (1 - self.remise / 100)
        return total

class LigneDevis(models.Model):
    devis = models.ForeignKey(Devis, on_delete=models.CASCADE, related_name='lignes')
    produit = models.ForeignKey(Produit, on_delete=models.SET_NULL, null=True, blank=True)
    nom_produit = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    quantite = models.DecimalField(max_digits=10, decimal_places=2)
    prix_unitaire = models.DecimalField(max_digits=12, decimal_places=0)
    sous_total = models.DecimalField(max_digits=12, decimal_places=0, editable=False)
    
    def save(self, *args, **kwargs):
        self.sous_total = self.quantite * self.prix_unitaire
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"{self.nom_produit} x{self.quantite}"