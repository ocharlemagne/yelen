from django import forms
from .models import Client, Vente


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


class VenteForm(forms.ModelForm):
    class Meta:
        model = Vente
        fields = ['montant_total', 'moyen_paiement', 'statut', 'notes']
        widgets = {
            'montant_total': forms.NumberInput(attrs={
                'class': 'w-full border rounded-lg px-3 py-2',
                'placeholder': 'Montant en FCFA',
                'min': '0',
            }),
            'moyen_paiement': forms.Select(attrs={
                'class': 'w-full border rounded-lg px-3 py-2',
            }),
            'statut': forms.Select(attrs={
                'class': 'w-full border rounded-lg px-3 py-2',
            }),
            'notes': forms.Textarea(attrs={
                'class': 'w-full border rounded-lg px-3 py-2',
                'rows': 3,
                'placeholder': 'Notes (optionnel)',
            }),
        }
        labels = {
            'montant_total': 'Montant',
            'moyen_paiement': 'Moyen de paiement',
            'statut': 'Statut',
            'notes': 'Notes',
        }

    def clean_montant_total(self):
        montant = self.cleaned_data['montant_total']
        if montant <= 0:
            raise forms.ValidationError("Le montant doit être supérieur à zéro.")
        return montant