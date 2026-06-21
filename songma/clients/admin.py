from django.contrib import admin
from .models import Client, Transaction


class TransactionInline(admin.TabularInline):
    model = Transaction
    extra = 0
    readonly_fields = ['date']


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ['nom_complet', 'telephone', 'segment', 'nb_achats', 'total_depense', 'date_creation']
    list_filter = ['segment']
    search_fields = ['nom', 'prenom', 'telephone']
    inlines = [TransactionInline]


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ['client', 'montant', 'moyen_paiement', 'produit', 'date']
    list_filter = ['moyen_paiement']