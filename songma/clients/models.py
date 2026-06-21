from django.db import models
from django.utils import timezone
from datetime import timedelta


class Client(models.Model):

    SEGMENT_NOUVEAU = 'nouveau'
    SEGMENT_FIDELE = 'fidele'
    SEGMENT_VIP = 'vip'
    SEGMENT_INACTIF = 'inactif'

    SEGMENT_CHOICES = [
        (SEGMENT_NOUVEAU, 'Nouveau'),
        (SEGMENT_FIDELE, 'Fidèle'),
        (SEGMENT_VIP, 'VIP'),
        (SEGMENT_INACTIF, 'Inactif'),
    ]

    nom = models.CharField(max_length=100)
    prenom = models.CharField(max_length=100, blank=True)
    telephone = models.CharField(max_length=20, unique=True)
    localisation = models.CharField(max_length=150, blank=True)
    segment = models.CharField(max_length=20, choices=SEGMENT_CHOICES, default=SEGMENT_NOUVEAU)
    notes = models.TextField(blank=True)
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Client'
        ordering = ['-date_creation']

    def __str__(self):
        return f"{self.prenom} {self.nom}".strip() or self.telephone

    def nom_complet(self):
        return f"{self.prenom} {self.nom}".strip() or self.telephone

    def initiales(self):
        mots = self.nom_complet().split()
        return ''.join(m[0].upper() for m in mots[:2])

    def total_depense(self):
        return self.transactions.aggregate(
            total=models.Sum('montant')
        )['total'] or 0

    def nb_achats(self):
        return self.transactions.count()

    def derniere_transaction(self):
        return self.transactions.order_by('-date').first()

    def jours_depuis_dernier_achat(self):
        derniere = self.derniere_transaction()
        if not derniere:
            return None
        delta = timezone.now() - derniere.date
        return delta.days

    def calculer_segment(self):
        nb = self.nb_achats()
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
        nouveau_segment = self.calculer_segment()
        if self.segment != nouveau_segment:
            self.segment = nouveau_segment
            self.save(update_fields=['segment'])


class Transaction(models.Model):

    MOYEN_WAVE = 'wave'
    MOYEN_ORANGE = 'orange_money'
    MOYEN_MTN = 'mtn'
    MOYEN_ESPECES = 'especes'

    MOYEN_CHOICES = [
        (MOYEN_WAVE, 'Wave'),
        (MOYEN_ORANGE, 'Orange Money'),
        (MOYEN_MTN, 'MTN Mobile Money'),
        (MOYEN_ESPECES, 'Espèces'),
    ]

    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='transactions')
    montant = models.DecimalField(max_digits=12, decimal_places=0)
    produit = models.CharField(max_length=200, blank=True)
    moyen_paiement = models.CharField(max_length=20, choices=MOYEN_CHOICES, default=MOYEN_ESPECES)
    date = models.DateTimeField(default=timezone.now)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['-date']
        verbose_name = 'Transaction'

    def __str__(self):
        return f"{self.client} — {self.montant} FCFA"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # Mettre à jour le segment après chaque transaction
        self.client.mettre_a_jour_segment()