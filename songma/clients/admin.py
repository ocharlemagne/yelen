from django.contrib import admin
from .models import (
    Boutique, 
    ProfilUtilisateur, 
    Client, 
    CategorieProduit, 
    Produit, 
    Vente, 
    LigneVente,
    Campagne, 
    MessageEnvoye, 
    RemboursementCredit
)


# ──────────────────────────────────────────
# INLINES
# ──────────────────────────────────────────

class ClientInline(admin.TabularInline):
    model = Client
    extra = 0
    readonly_fields = ['date_creation']
    fields = ['nom', 'prenom', 'telephone', 'email', 'segment', 'date_creation']
    show_change_link = True


class ProduitInline(admin.TabularInline):
    model = Produit
    extra = 0
    fields = ['nom', 'prix_vente', 'stock_actuel', 'est_actif']
    show_change_link = True


class LigneVenteInline(admin.TabularInline):
    model = LigneVente
    extra = 0
    readonly_fields = ['sous_total']
    fields = ['produit', 'nom_produit', 'quantite', 'prix_unitaire', 'sous_total']


class RemboursementInline(admin.TabularInline):
    model = RemboursementCredit
    extra = 0
    readonly_fields = ['date']
    fields = ['montant', 'moyen_paiement', 'date', 'notes']


class MessageEnvoyeInline(admin.TabularInline):
    model = MessageEnvoye
    extra = 0
    readonly_fields = ['date']
    fields = ['client', 'contenu', 'statut', 'date', 'canal', 'erreur']


# ──────────────────────────────────────────
# ADMIN - BOUTIQUE
# ──────────────────────────────────────────

@admin.register(Boutique)
class BoutiqueAdmin(admin.ModelAdmin):
    list_display = ['nom', 'proprietaire', 'type_activite', 'ville', 'pays', 'est_active', 'date_creation']
    list_filter = ['type_activite', 'est_active', 'pays']
    search_fields = ['nom', 'proprietaire__username', 'ville', 'telephone']
    readonly_fields = ['date_creation']
    inlines = [ClientInline, ProduitInline]
    fieldsets = (
        ('Informations générales', {
            'fields': ('proprietaire', 'nom', 'description', 'type_activite')
        }),
        ('Coordonnées', {
            'fields': ('pays', 'ville', 'telephone', 'logo')
        }),
        ('Statut', {
            'fields': ('est_active', 'date_creation')
        }),
    )


# ──────────────────────────────────────────
# ADMIN - PROFIL UTILISATEUR
# ──────────────────────────────────────────

@admin.register(ProfilUtilisateur)
class ProfilUtilisateurAdmin(admin.ModelAdmin):
    list_display = ['user', 'est_premium', 'date_expiration_premium']
    list_filter = ['est_premium']
    search_fields = ['user__username', 'user__email']
    readonly_fields = ['date_expiration_premium']
    fields = ['user', 'est_premium', 'date_expiration_premium']


# ──────────────────────────────────────────
# ADMIN - CLIENT
# ──────────────────────────────────────────

@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ['nom_complet', 'telephone', 'boutique', 'segment', 'nb_achats', 'total_depense', 'date_creation']
    list_filter = ['segment', 'boutique']
    search_fields = ['nom', 'prenom', 'telephone', 'email']
    readonly_fields = ['date_creation']
    fieldsets = (
        ('Identité', {
            'fields': ('boutique', 'nom', 'prenom', 'telephone', 'email')
        }),
        ('Informations', {
            'fields': ('localisation', 'segment', 'notes', 'date_creation')
        }),
    )


# ──────────────────────────────────────────
# ADMIN - CATEGORIE PRODUIT
# ──────────────────────────────────────────

@admin.register(CategorieProduit)
class CategorieProduitAdmin(admin.ModelAdmin):
    list_display = ['nom', 'boutique']
    list_filter = ['boutique']
    search_fields = ['nom']


# ──────────────────────────────────────────
# ADMIN - PRODUIT
# ──────────────────────────────────────────

@admin.register(Produit)
class ProduitAdmin(admin.ModelAdmin):
    list_display = ['nom', 'boutique', 'categorie', 'prix_vente', 'stock_actuel', 'est_actif', 'est_en_rupture']
    list_filter = ['boutique', 'categorie', 'est_actif', 'unite']
    search_fields = ['nom', 'reference']
    readonly_fields = ['date_creation']
    fieldsets = (
        ('Informations générales', {
            'fields': ('boutique', 'categorie', 'nom', 'description', 'reference')
        }),
        ('Prix et stock', {
            'fields': ('prix_achat', 'prix_vente', 'stock_actuel', 'stock_minimum', 'unite')
        }),
        ('Statut', {
            'fields': ('est_actif', 'date_creation')
        }),
    )


# ──────────────────────────────────────────
# ADMIN - VENTE
# ──────────────────────────────────────────

@admin.register(Vente)
class VenteAdmin(admin.ModelAdmin):
    list_display = ['id', 'client', 'boutique', 'montant_total', 'moyen_paiement', 'statut', 'solde_du', 'date']
    list_filter = ['moyen_paiement', 'statut', 'boutique']
    search_fields = ['client__nom', 'client__prenom', 'client__telephone', 'id']
    readonly_fields = ['date']
    inlines = [LigneVenteInline, RemboursementInline]
    fieldsets = (
        ('Informations principales', {
            'fields': ('boutique', 'client', 'montant_total', 'moyen_paiement', 'statut')
        }),
        ('Informations complémentaires', {
            'fields': ('notes', 'date')
        }),
    )


# ──────────────────────────────────────────
# ADMIN - LIGNE VENTE
# ──────────────────────────────────────────

@admin.register(LigneVente)
class LigneVenteAdmin(admin.ModelAdmin):
    list_display = ['vente', 'nom_produit', 'quantite', 'prix_unitaire', 'sous_total']
    list_filter = ['vente__boutique']
    search_fields = ['nom_produit', 'produit__nom']
    readonly_fields = ['sous_total']


# ──────────────────────────────────────────
# ADMIN - CAMPAGNE
# ──────────────────────────────────────────

@admin.register(Campagne)
class CampagneAdmin(admin.ModelAdmin):
    list_display = ['nom', 'boutique', 'type_campagne', 'statut', 'segment_cible', 'nb_destinataires', 'date_creation']
    list_filter = ['boutique', 'type_campagne', 'statut', 'segment_cible']
    search_fields = ['nom', 'message']
    readonly_fields = ['date_creation']
    inlines = [MessageEnvoyeInline]
    fieldsets = (
        ('Informations générales', {
            'fields': ('boutique', 'nom', 'type_campagne')
        }),
        ('Contenu et ciblage', {
            'fields': ('message', 'segment_cible', 'canaux')
        }),
        ('Statistiques', {
            'fields': ('statut', 'nb_destinataires', 'date_creation', 'date_envoi')
        }),
    )


# ──────────────────────────────────────────
# ADMIN - MESSAGE ENVOYE
# ──────────────────────────────────────────

@admin.register(MessageEnvoye)
class MessageEnvoyeAdmin(admin.ModelAdmin):
    list_display = ['id', 'client', 'boutique', 'campagne', 'statut', 'canal', 'date']
    list_filter = ['boutique', 'statut', 'canal']
    search_fields = ['client__nom', 'client__telephone', 'contenu']
    readonly_fields = ['date']
    fields = ['campagne', 'boutique', 'client', 'contenu', 'statut', 'canal', 'erreur', 'date']


# ──────────────────────────────────────────
# ADMIN - REMBOURSEMENT CREDIT
# ──────────────────────────────────────────

@admin.register(RemboursementCredit)
class RemboursementCreditAdmin(admin.ModelAdmin):
    list_display = ['vente', 'montant', 'moyen_paiement', 'date', 'notes']
    list_filter = ['moyen_paiement', 'vente__boutique']
    search_fields = ['vente__client__nom', 'vente__client__telephone']
    readonly_fields = ['date']
    fields = ['vente', 'montant', 'moyen_paiement', 'date', 'notes']