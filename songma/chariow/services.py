# chariow/services.py
import requests
import json
from django.conf import settings
from django.utils import timezone
from .models import ConfigurationChariow, ProduitChariow, CommandeChariow, LigneCommandeChariow
from clients.models import Produit, Vente, Client, LigneVente, CategorieProduit

class ChariowService:
    def __init__(self, boutique):
        self.boutique = boutique
        self.config = ConfigurationChariow.objects.get(boutique=boutique)
        self.base_url = 'https://api.chariow.com/v1'
        
    def is_configured(self):
        self.config.refresh_from_db()
        return self.config.actif and bool(self.config.api_key)
    
    def headers(self):
        if not self.is_configured():
            raise Exception("API non configurée")
        return {
            'Authorization': f'Bearer {self.config.api_key}',
            'Content-Type': 'application/json'
        }
    
    def importer_produits(self):
        """Importe les produits depuis Chariow vers Songma"""
        if not self.is_configured():
            raise Exception("L'intégration Chariow n'est pas configurée.")
        
        # Récupérer les produits depuis Chariow
        response = requests.get(
            f"{self.base_url}/products",
            headers=self.headers(),
            timeout=30
        )
        
        if response.status_code != 200:
            raise Exception(f"Erreur Chariow: {response.text}")
        
        data = response.json()
        
        # Gérer le format de réponse
        products_data = []
        if isinstance(data, list):
            products_data = data
        elif isinstance(data, dict):
            products_data = data.get('data', [])
        
        resultats = []
        
        # Créer une catégorie par défaut si besoin
        categorie_default, _ = CategorieProduit.objects.get_or_create(
            boutique=self.boutique,
            nom='Importé de Chariow'
        )
        
        for product_data in products_data:
            if not product_data or not isinstance(product_data, dict):
                continue
                
            product_id = product_data.get('id')
            if not product_id:
                continue
            
            product_name = product_data.get('name', 'Produit sans nom')
            
            # Vérifier si le produit existe déjà dans Songma
            existing_product = Produit.objects.filter(
                boutique=self.boutique,
                nom__iexact=product_name
            ).first()
            
            # Si le produit existe déjà, on le met à jour
            if existing_product:
                # Mettre à jour les informations
                pricing = product_data.get('pricing', {})
                effective = pricing.get('effective', {})
                current_price = pricing.get('current_price', {})
                
                existing_product.description = product_data.get('description', '')
                existing_product.prix_vente = effective.get('value', current_price.get('value', 0))
                existing_product.reference = product_id
                existing_product.save()
                
                # Mettre à jour ou créer le lien Chariow
                ProduitChariow.objects.update_or_create(
                    produit=existing_product,
                    defaults={
                        'id_chariow': product_id,
                        'est_synchro': True,
                        'derniere_synchro': timezone.now()
                    }
                )
                
                resultats.append({
                    'produit': product_name,
                    'status': 'success',
                    'action': 'mis à jour'
                })
            else:
                # Créer un nouveau produit dans Songma
                pricing = product_data.get('pricing', {})
                effective = pricing.get('effective', {})
                current_price = pricing.get('current_price', {})
                
                # Déterminer la catégorie
                category_data = product_data.get('category', {})
                category_name = category_data.get('label', 'Autre')
                categorie, _ = CategorieProduit.objects.get_or_create(
                    boutique=self.boutique,
                    nom=category_name
                )
                
                # Créer le produit
                nouveau_produit = Produit.objects.create(
                    boutique=self.boutique,
                    categorie=categorie,
                    nom=product_name,
                    description=product_data.get('description', ''),
                    prix_vente=effective.get('value', current_price.get('value', 0)),
                    stock_actuel=0,  # Le stock n'est pas géré par Chariow
                    reference=product_id,
                    est_actif=True
                )
                
                # Créer le lien Chariow
                ProduitChariow.objects.create(
                    produit=nouveau_produit,
                    id_chariow=product_id,
                    est_synchro=True,
                    derniere_synchro=timezone.now()
                )
                
                resultats.append({
                    'produit': product_name,
                    'status': 'success',
                    'action': 'importé'
                })
        
        self.config.derniere_synchro = timezone.now()
        self.config.save()
        
        return resultats
    
    def importer_commandes(self):
        """Importe les commandes depuis l'API Sales de Chariow"""
        if not self.is_configured():
            raise Exception("L'intégration Chariow n'est pas configurée.")
        
        response = requests.get(
            f"{self.base_url}/sales",
            headers=self.headers(),
            timeout=30
        )
        
        if response.status_code != 200:
            raise Exception(f"Erreur Chariow: {response.text}")
        
        data = response.json()
        
        sales_data = []
        if isinstance(data, list):
            sales_data = data
        elif isinstance(data, dict):
            if data.get('id'):
                sales_data = [data]
            else:
                sales_data = data.get('data', [])
                if not isinstance(sales_data, list):
                    sales_data = [sales_data] if sales_data else []
        
        resultats = []
        
        for sale in sales_data:
            if not sale or not isinstance(sale, dict):
                continue
                
            sale_id = sale.get('id')
            if not sale_id:
                continue
                
            if CommandeChariow.objects.filter(id_chariow=sale_id).exists():
                continue
            
            customer = sale.get('customer', {})
            client_nom = f"{customer.get('first_name', '')} {customer.get('last_name', '')}".strip() or 'Client Inconnu'
            client_email = customer.get('email', '')
            
            product = sale.get('product', {})
            product_name = product.get('name', 'Produit Inconnu')
            
            amount = sale.get('amount', {})
            montant_total = amount.get('value', 0)
            
            client, _ = Client.objects.get_or_create(
                boutique=self.boutique,
                email=client_email,
                defaults={
                    'nom': client_nom,
                    'telephone': customer.get('phone', ''),
                    'email': client_email,
                    'localisation': sale.get('shipping', {}).get('city', '')
                }
            )
            
            commande = CommandeChariow.objects.create(
                boutique=self.boutique,
                id_chariow=sale_id,
                client_nom=client_nom,
                client_telephone=customer.get('phone', ''),
                client_email=client_email,
                adresse_livraison=json.dumps(sale.get('shipping', {})),
                montant_total=montant_total,
                date_commande=sale.get('created_at', timezone.now()),
                statut='importee',
                livraison=sale.get('shipping', {})
            )
            
            LigneCommandeChariow.objects.create(
                commande=commande,
                produit=None,
                id_produit_chariow=product.get('id', ''),
                nom_produit=product_name,
                quantite=1,
                prix_unitaire=montant_total,
                sous_total=montant_total
            )
            
            resultats.append({'commande': sale_id, 'status': 'importe'})
        
        return resultats
    
    def transformer_commande_en_vente(self, commande_chariow):
        """Transforme une commande Chariow en vente locale"""
        if not self.is_configured():
            raise Exception("L'intégration Chariow n'est pas configurée.")
        
        client, _ = Client.objects.get_or_create(
            boutique=self.boutique,
            email=commande_chariow.client_email,
            defaults={
                'nom': commande_chariow.client_nom,
                'telephone': commande_chariow.client_telephone,
                'email': commande_chariow.client_email,
                'localisation': commande_chariow.adresse_livraison[:150] if commande_chariow.adresse_livraison else ''
            }
        )
        
        vente = Vente.objects.create(
            boutique=self.boutique,
            client=client,
            montant_total=commande_chariow.montant_total,
            moyen_paiement='especes',
            statut='paye',
            notes=f"Commande Chariow #{commande_chariow.id_chariow}"
        )
        
        for ligne_chariow in commande_chariow.lignes.all():
            produit = Produit.objects.filter(
                boutique=self.boutique,
                nom__icontains=ligne_chariow.nom_produit
            ).first()
            
            LigneVente.objects.create(
                vente=vente,
                produit=produit,
                nom_produit=ligne_chariow.nom_produit,
                quantite=ligne_chariow.quantite,
                prix_unitaire=ligne_chariow.prix_unitaire,
                sous_total=ligne_chariow.sous_total
            )
            
            if produit:
                produit.stock_actuel -= ligne_chariow.quantite
                produit.save(update_fields=['stock_actuel'])
        
        commande_chariow.vente = vente
        commande_chariow.statut = 'validee'
        commande_chariow.save()
        
        return vente