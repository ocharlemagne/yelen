


from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


# ──────────────────────────────────────────
# BOUTIQUE
# ──────────────────────────────────────────

class Boutique(models.Model):

    TYPE_CHOICES = [
        ('boutique_pagne',   'Boutique pagne / tissu'),
        ('epicerie',         'Épicerie / alimentation'),
        ('salon_coiffure',   'Salon de coiffure / beauté'),
        ('restaurant',       'Restaurant / maquis'),
        ('pharmacie',        'Pharmacie / santé'),
        ('electronique',     'Électronique / téléphones'),
        ('quincaillerie',    'Quincaillerie / matériaux'),
        ('transport',        'Transport / logistique'),
        ('service',          'Prestation de services'),
        ('autre',            'Autre activité'),
    ]

    proprietaire  = models.ForeignKey(User, on_delete=models.CASCADE, related_name='boutiques')
    nom           = models.CharField(max_length=150)
    description   = models.TextField(blank=True)
    type_activite = models.CharField(max_length=50, choices=TYPE_CHOICES, default='autre')
    pays          = models.CharField(max_length=100, default='Burkina Faso')
    ville         = models.CharField(max_length=100, blank=True)
    telephone     = models.CharField(max_length=20, blank=True)
    logo          = models.ImageField(upload_to='logos/', blank=True, null=True)
    est_active    = models.BooleanField(default=True)
    date_creation = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date_creation']
        verbose_name = 'Boutique'

    def __str__(self):
        return f"{self.nom} ({self.proprietaire.username})"

    def peut_creer_boutique(user):
        """Vérifie si l'utilisateur peut créer une nouvelle boutique"""
        nb = Boutique.objects.filter(proprietaire=user).count()
        est_premium = getattr(user, 'profil', None) and user.profil.est_premium
        if nb == 0:
            return True, None
        if est_premium:
            return True, None
        return False, "Passez en mode Premium pour gérer plusieurs boutiques."


# ──────────────────────────────────────────
# PROFIL UTILISATEUR (premium, etc.)
# ──────────────────────────────────────────

class ProfilUtilisateur(models.Model):
    user       = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profil')
    est_premium = models.BooleanField(default=False)
    date_expiration_premium = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Profil de {self.user.username}"


# ──────────────────────────────────────────
# CLIENT
# ──────────────────────────────────────────

class Client(models.Model):

    SEGMENT_NOUVEAU  = 'nouveau'
    SEGMENT_FIDELE   = 'fidele'
    SEGMENT_VIP      = 'vip'
    SEGMENT_INACTIF  = 'inactif'

    SEGMENT_CHOICES = [
        (SEGMENT_NOUVEAU, 'Nouveau'),
        (SEGMENT_FIDELE,  'Fidèle'),
        (SEGMENT_VIP,     'VIP'),
        (SEGMENT_INACTIF, 'Inactif'),
    ]
    proprietaire = models.ForeignKey(
        User, 
        on_delete=models.CASCADE,
        related_name='clients',
        null=True,  
        blank=True
    )
    boutique      = models.ForeignKey(Boutique, on_delete=models.CASCADE, related_name='clients')
    nom           = models.CharField(max_length=100)
    prenom        = models.CharField(max_length=100, blank=True)
    telephone     = models.CharField(max_length=20)
    email         = models.EmailField(max_length=50, null=True, blank=True)
    localisation  = models.CharField(max_length=150, blank=True, null=True)
    segment       = models.CharField(max_length=20, choices=SEGMENT_CHOICES, default=SEGMENT_NOUVEAU)
    notes         = models.TextField(blank=True)
    date_creation = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date_creation']
        # Téléphone unique par boutique (pas global)
        unique_together = [['boutique', 'telephone']]

    def __str__(self):
        return self.nom_complet()

    def nom_complet(self):
        return f"{self.prenom} {self.nom}".strip() or self.telephone

    def initiales(self):
        mots = self.nom_complet().split()
        return ''.join(m[0].upper() for m in mots[:2])

    def total_depense(self):
        return self.ventes.aggregate(
            total=models.Sum('montant_total')
        )['total'] or 0

    def nb_achats(self):
        return self.ventes.count()

    def derniere_vente(self):
        return self.ventes.order_by('-date').first()

    def jours_depuis_dernier_achat(self):
        derniere = self.derniere_vente()
        if not derniere:
            return None
        return (timezone.now() - derniere.date).days

    def calculer_segment(self):
        nb    = self.nb_achats()
        total = self.total_depense()
        jours = self.jours_depuis_dernier_achat()

        if jours is None:
            return self.SEGMENT_NOUVEAU
        if jours > 30:
            return self.SEGMENT_INACTIF
        if nb >= 5 or total >= 100000:
            return self.SEGMENT_VIP
        if nb >= 2:
            return self.SEGMENT_FIDELE
        return self.SEGMENT_NOUVEAU

    def mettre_a_jour_segment(self):
        nouveau = self.calculer_segment()
        if self.segment != nouveau:
            self.segment = nouveau
            self.save(update_fields=['segment'])
    
    def total_depense(self):
        return self.ventes.filter(
            statut=self.ventes.model.STATUT_PAYE
        ).aggregate(total=models.Sum('montant_total'))['total'] or 0

    def nb_achats(self):
        return self.ventes.filter(statut=self.ventes.model.STATUT_PAYE).count()


# ──────────────────────────────────────────
# PRODUIT & STOCK
# ──────────────────────────────────────────

class CategorieProduit(models.Model):
    boutique = models.ForeignKey(Boutique, on_delete=models.CASCADE, related_name='categories')
    nom      = models.CharField(max_length=100)

    def __str__(self):
        return self.nom


class Produit(models.Model):

    UNITE_CHOICES = [
        ('piece',  'Pièce'),
        ('kg',     'Kilogramme'),
        ('g',      'Gramme'),
        ('litre',  'Litre'),
        ('ml',     'Millilitre'),
        ('metre',  'Mètre'),
        ('boite',  'Boîte'),
        ('sac',    'Sac'),
        ('carton', 'Carton'),
        ('autre',  'Autre'),
    ]

    boutique       = models.ForeignKey(Boutique, on_delete=models.CASCADE, related_name='produits')
    categorie      = models.ForeignKey(CategorieProduit, on_delete=models.SET_NULL, null=True, blank=True)
    nom            = models.CharField(max_length=200)
    description    = models.TextField(blank=True)
    reference      = models.CharField(max_length=50, blank=True)
    prix_achat     = models.DecimalField(max_digits=12, decimal_places=0, default=0)
    prix_vente     = models.DecimalField(max_digits=12, decimal_places=0)
    stock_actuel   = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    stock_minimum  = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    unite          = models.CharField(max_length=20, choices=UNITE_CHOICES, default='piece')
    est_actif      = models.BooleanField(default=True)
    date_creation  = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['nom']

    def __str__(self):
        return f"{self.nom} ({self.boutique.nom})"

    def est_en_rupture(self):
        return self.stock_actuel <= self.stock_minimum

    def marge(self):
        if self.prix_achat > 0:
            return ((self.prix_vente - self.prix_achat) / self.prix_achat) * 100
        return 0

    def valeur_stock(self):
        return self.stock_actuel * self.prix_vente


class Vente(models.Model):

    STATUT_PAYE   = 'paye'
    STATUT_CREDIT = 'credit'
    STATUT_ANNULE = 'annule'

    STATUT_CHOICES = [
        (STATUT_PAYE,   'Payé'),
        (STATUT_CREDIT, 'Crédit'),
        (STATUT_ANNULE, 'Annulé'),
    ]

    MOYEN_CHOICES = [
        ('wave',         'Wave'),
        ('orange_money', 'Orange Money'),
        ('mtn',          'MTN Mobile Money'),
        ('especes',      'Espèces'),
        ('virement',     'Virement bancaire'),
    ]

    boutique       = models.ForeignKey(Boutique, on_delete=models.CASCADE, related_name='ventes')
    client         = models.ForeignKey(Client, on_delete=models.SET_NULL, null=True, blank=True, related_name='ventes')
    montant_total  = models.DecimalField(max_digits=12, decimal_places=0)
    moyen_paiement = models.CharField(max_length=20, choices=MOYEN_CHOICES, default='especes')
    statut         = models.CharField(max_length=20, choices=STATUT_CHOICES, default=STATUT_PAYE)
    notes          = models.TextField(blank=True)
    date           = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-date']

    def __str__(self):
        return f"Vente {self.id} — {self.montant_total} FCFA"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.client:
            self.client.mettre_a_jour_segment()
    
    def montant_rembourse(self):
        return self.remboursements.aggregate(total=models.Sum('montant'))['total'] or 0

    def solde_du(self):
        if self.statut != self.STATUT_CREDIT:
            return 0
        return self.montant_total - self.montant_rembourse()

    def enregistrer_remboursement(self, montant, moyen_paiement='especes', notes=''):
        if self.statut != self.STATUT_CREDIT:
            raise ValueError("Cette vente n'est pas un crédit en cours.")
        if montant <= 0:
            raise ValueError("Le montant du remboursement doit être positif.")
        if montant > self.solde_du():
            raise ValueError("Le montant dépasse le solde dû.")

        remboursement = self.remboursements.create(
            montant=montant,
            moyen_paiement=moyen_paiement,
            notes=notes,
        )

        if self.solde_du() <= 0:
            self.statut = self.STATUT_PAYE
            self.save(update_fields=['statut'])
            if self.client:
                self.client.mettre_a_jour_segment()

        return remboursement


class LigneVente(models.Model):
    vente         = models.ForeignKey(Vente, on_delete=models.CASCADE, related_name='lignes')
    produit       = models.ForeignKey(Produit, on_delete=models.SET_NULL, null=True, blank=True)
    nom_produit   = models.CharField(max_length=200)  # snapshot du nom au moment de la vente
    quantite      = models.DecimalField(max_digits=10, decimal_places=2)
    prix_unitaire = models.DecimalField(max_digits=12, decimal_places=0)
    sous_total    = models.DecimalField(max_digits=12, decimal_places=0, editable=False)

    def save(self, *args, **kwargs):
        self.sous_total = self.quantite * self.prix_unitaire
        # Décrémenter le stock automatiquement
        if self.produit and not self.pk:
            self.produit.stock_actuel -= self.quantite
            self.produit.save(update_fields=['stock_actuel'])
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.nom_produit} x{self.quantite}"
    
    
class Campagne(models.Model):

    TYPE_CHOICES = [
        ('relance',    'Relance clients inactifs'),
        ('promo',      'Promotion / offre spéciale'),
        ('bienvenue',  'Message de bienvenue'),
        ('rappel',     'Rappel de paiement'),
        ('custom',     'Message personnalisé'),
    ]

    STATUT_CHOICES = [
        ('brouillon',  'Brouillon'),
        ('envoyee',    'Envoyée'),
        ('planifiee',  'Planifiée'),
    ]

    boutique        = models.ForeignKey(Boutique, on_delete=models.CASCADE, related_name='campagnes')
    nom             = models.CharField(max_length=200)
    type_campagne   = models.CharField(max_length=20, choices=TYPE_CHOICES, default='custom')
    message         = models.TextField()
    segment_cible   = models.CharField(max_length=20, blank=True)  # vip, fidele, nouveau, inactif, tous
    statut          = models.CharField(max_length=20, choices=STATUT_CHOICES, default='brouillon')
    nb_destinataires = models.IntegerField(default=0)
    date_creation   = models.DateTimeField(auto_now_add=True)
    date_envoi      = models.DateTimeField(null=True, blank=True)
    canaux = models.CharField(max_length=50, default='sms') 

    class Meta:
        ordering = ['-date_creation']

    def __str__(self):
        return self.nom

    def get_clients_cibles(self):
        clients = Client.objects.filter(boutique=self.boutique)
        if self.segment_cible and self.segment_cible != 'tous':
            clients = clients.filter(segment=self.segment_cible)
        return clients


class MessageEnvoye(models.Model):

    STATUT_CHOICES = [
        ('envoye',   'Envoyé'),
        ('echec',    'Échec'),
        ('simule',   'Simulé'),
    ]

    campagne  = models.ForeignKey(Campagne, on_delete=models.CASCADE, related_name='messages', null=True, blank=True)
    boutique  = models.ForeignKey(Boutique, on_delete=models.CASCADE, related_name='messages')
    client    = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='messages_recus')
    contenu   = models.TextField()
    statut    = models.CharField(max_length=20, choices=STATUT_CHOICES, default='simule')
    date      = models.DateTimeField(auto_now_add=True)
    canal  = models.CharField(max_length=20, default='sms')  
    erreur = models.TextField(blank=True, default='')

    class Meta:
        ordering = ['-date']


class RemboursementCredit(models.Model):
    vente = models.ForeignKey(Vente, on_delete=models.CASCADE, related_name='remboursements')
    montant = models.DecimalField(max_digits=12, decimal_places=0)
    moyen_paiement = models.CharField(max_length=20, choices=Vente.MOYEN_CHOICES, default='especes')
    date = models.DateTimeField(default=timezone.now)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['-date']
        verbose_name = 'Remboursement de crédit'

    def __str__(self):
        return f"Remboursement {self.montant} FCFA — {self.vente}"