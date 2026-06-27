# formalites/models.py
from django.db import models
from django.contrib.auth.models import User
from clients.models import Boutique

class DemarcheAdministrative(models.Model):
    CATEGORIE_CHOICES = [
        ('creation', 'Création d\'entreprise'),
        ('registre', 'Registre de commerce'),
        ('impots', 'Déclaration fiscale'),
        ('cnss', 'CNSS / Sécurité sociale'),
        ('patente', 'Patente / Licence'),
        ('autres', 'Autres démarches'),
    ]
    
    STATUT_CHOICES = [
        ('a_faire', 'À faire'),
        ('en_cours', 'En cours'),
        ('termine', 'Terminé'),
        ('bloque', 'Bloqué'),
    ]
    
    boutique = models.ForeignKey(Boutique, on_delete=models.CASCADE, related_name='demarches')
    categorie = models.CharField(max_length=20, choices=CATEGORIE_CHOICES)
    titre = models.CharField(max_length=200)
    description = models.TextField()
    statut = models.CharField(max_length=20, choices=STATUT_CHOICES, default='a_faire')
    date_limite = models.DateField(null=True, blank=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    date_completion = models.DateField(null=True, blank=True)
    documents = models.JSONField(default=list, blank=True)  # Liste des docs requis
    notes = models.TextField(blank=True)
    
    class Meta:
        ordering = ['-date_creation']
        verbose_name = 'Démarche administrative'
    
    def __str__(self):
        return f"{self.get_categorie_display()} - {self.titre}"

class DocumentAdministratif(models.Model):
    demarche = models.ForeignKey(DemarcheAdministrative, on_delete=models.CASCADE, related_name='documents_uploades')
    nom = models.CharField(max_length=200)
    fichier = models.FileField(upload_to='documents_administratifs/')
    date_upload = models.DateTimeField(auto_now_add=True)
    remarques = models.TextField(blank=True)
    
    def __str__(self):
        return self.nom

class EtapeFormalite(models.Model):
    """
    Suivi des étapes pour une démarche administrative
    """
    demarche = models.ForeignKey(DemarcheAdministrative, on_delete=models.CASCADE, related_name='etapes')
    nom = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    ordre = models.IntegerField(default=0)
    est_termine = models.BooleanField(default=False)
    date_creation = models.DateTimeField(auto_now_add=True)
    date_completion = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        ordering = ['ordre']
    
    def __str__(self):
        return self.nom