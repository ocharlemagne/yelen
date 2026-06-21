from django import forms
from .models import Client, Transaction


class ClientForm(forms.ModelForm):
    class Meta:
        model = Client
        fields = ['prenom', 'nom', 'telephone', 'localisation', 'notes']
        widgets = {
            'prenom': forms.TextInput(attrs={'placeholder': 'Prénom'}),
            'nom': forms.TextInput(attrs={'placeholder': 'Nom'}),
            'telephone': forms.TextInput(attrs={'placeholder': '+221 77 000 00 00'}),
            'localisation': forms.TextInput(attrs={'placeholder': 'Ex: Médina, Dakar'}),
            'notes': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Notes sur le client...'}),
        }


class TransactionForm(forms.ModelForm):
    class Meta:
        model = Transaction
        fields = ['montant', 'produit', 'moyen_paiement', 'notes']
        widgets = {
            'montant': forms.NumberInput(attrs={'placeholder': 'Ex: 15000'}),
            'produit': forms.TextInput(attrs={'placeholder': 'Ex: Pagne wax 6 yards'}),
            'notes': forms.Textarea(attrs={'rows': 2, 'placeholder': 'Notes...'}),
        }