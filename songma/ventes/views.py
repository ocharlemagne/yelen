from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Sum, F
from django.utils import timezone
from clients.models import Boutique, Client, Produit, Vente, LigneVente, CategorieProduit
from clients.utils import get_boutique_active
import json
import csv
import io
from django.http import HttpResponse

@login_required(login_url='/accounts/connexion/')
def liste_ventes(request):
    boutique = get_boutique_active(request)
    if not boutique:
        return redirect('boutiques:creer')

    ventes = Vente.objects.filter(boutique=boutique).select_related('client')

    total_jour = ventes.filter(
        date__date=timezone.now().date(), statut='paye'
    ).aggregate(t=Sum('montant_total'))['t'] or 0

    total_mois = ventes.filter(
        date__month=timezone.now().month, statut='paye'
    ).aggregate(t=Sum('montant_total'))['t'] or 0

    return render(request, 'ventes/liste.html', {
        'ventes': ventes[:30],
        'total_jour': total_jour,
        'total_mois': total_mois,
        'nb_credit': ventes.filter(statut='credit').count(),
    })


@login_required(login_url='/accounts/connexion/')
def nouvelle_vente(request):
    boutique = get_boutique_active(request)
    if not boutique:
        return redirect('boutiques:creer')

    clients  = Client.objects.filter(boutique=boutique)
    produits = Produit.objects.filter(boutique=boutique, est_actif=True)

    if request.method == 'POST':
        client_id      = request.POST.get('client_id')
        moyen_paiement = request.POST.get('moyen_paiement', 'especes')
        statut         = request.POST.get('statut', 'paye')
        notes          = request.POST.get('notes', '')
        lignes_json    = request.POST.get('lignes', '[]')

        try:
            lignes = json.loads(lignes_json)
        except Exception:
            lignes = []

        if not lignes:
            messages.error(request, "Ajoutez au moins un produit à la vente.")
            return render(request, 'ventes/nouvelle.html', {
                'clients': clients, 'produits': produits
            })

        montant_total = sum(
            float(l['quantite']) * float(l['prix_unitaire']) for l in lignes
        )

        vente = Vente.objects.create(
            boutique=boutique,
            client=Client.objects.filter(pk=client_id).first() if client_id else None,
            montant_total=montant_total,
            moyen_paiement=moyen_paiement,
            statut=statut,
            notes=notes,
        )

        for l in lignes:
            produit = Produit.objects.filter(pk=l.get('produit_id')).first()
            LigneVente.objects.create(
                vente=vente,
                produit=produit,
                nom_produit=l['nom'],
                quantite=l['quantite'],
                prix_unitaire=l['prix_unitaire'],
            )

        messages.success(request, f"Vente de {int(montant_total):,} FCFA enregistrée.")
        return redirect('ventes:liste')

    return render(request, 'ventes/nouvelle.html', {
        'clients': clients,
        'produits': produits,
        'moyen_choices': Vente.MOYEN_CHOICES,
    })


@login_required(login_url='/accounts/connexion/')
def detail_vente(request, pk):
    boutique = get_boutique_active(request)
    vente = get_object_or_404(Vente, pk=pk, boutique=boutique)
    return render(request, 'ventes/detail.html', {'vente': vente})


@login_required(login_url='/accounts/connexion/')
def liste_produits(request):
    boutique = get_boutique_active(request)
    if not boutique:
        return redirect('boutiques:creer')

    produits = Produit.objects.filter(boutique=boutique)

    nb_total    = produits.count()
    nb_rupture  = sum(1 for p in produits if p.est_en_rupture())
    nb_en_stock = nb_total - nb_rupture
    valeur_stock = sum(p.valeur_stock() for p in produits)

    return render(request, 'ventes/produits.html', {
        'produits':    produits,
        'nb_total':    nb_total,
        'nb_rupture':  nb_rupture,
        'nb_en_stock': nb_en_stock,
        'valeur_stock': valeur_stock,
    })



@login_required(login_url='/accounts/connexion/')
def template_csv_produits(request):
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = 'attachment; filename="modele_produits.csv"'
    response.write('\ufeff')          # BOM pour Excel
    writer = csv.writer(response, delimiter=';')
    writer.writerow(['nom', 'prix_vente', 'prix_achat', 'stock_actuel', 'stock_minimum', 'unite', 'reference', 'description'])
    writer.writerow(['Exemple Produit', '5000', '3000', '100', '10', 'piece', 'REF-001', 'Description facultative'])
    return response


@login_required(login_url='/accounts/connexion/')
def importer_produits(request):
    boutique = get_boutique_active(request)
    if not boutique:
        return redirect('boutiques:creer')

    if request.method != 'POST':
        return redirect('ventes:produits')

    fichier = request.FILES.get('fichier_csv')
    sep     = request.POST.get('separateur', ';')

    if not fichier:
        messages.error(request, "Aucun fichier sélectionné.")
        return redirect('ventes:produits')

    try:
        content = fichier.read().decode('utf-8-sig')  # gère le BOM UTF-8
        reader  = csv.DictReader(io.StringIO(content), delimiter=sep)

        colonnes_requises = {'nom', 'prix_vente'}
        if not colonnes_requises.issubset(set(reader.fieldnames or [])):
            messages.error(request, "Colonnes requises manquantes : nom, prix_vente.")
            return redirect('ventes:produits')

        UNITES_VALIDES = {u[0] for u in Produit.UNITE_CHOICES}
        crees = 0
        ignores = 0

        for row in reader:
            nom = row.get('nom', '').strip()
            if not nom:
                ignores += 1
                continue

            try:
                prix_vente   = float(row.get('prix_vente', 0) or 0)
                prix_achat   = float(row.get('prix_achat', 0) or 0)
                stock_actuel = float(row.get('stock_actuel', 0) or 0)
                stock_min    = float(row.get('stock_minimum', 0) or 0)
            except (ValueError, TypeError):
                ignores += 1
                continue

            unite = row.get('unite', 'piece').strip().lower()
            if unite not in UNITES_VALIDES:
                unite = 'piece'

            # On ne crée pas de doublon (même nom + boutique)
            _, created = Produit.objects.get_or_create(
                boutique=boutique,
                nom=nom,
                defaults={
                    'prix_vente':   prix_vente,
                    'prix_achat':   prix_achat,
                    'stock_actuel': stock_actuel,
                    'stock_minimum': stock_min,
                    'unite':        unite,
                    'reference':    row.get('reference', '').strip(),
                    'description':  row.get('description', '').strip(),
                }
            )
            if created:
                crees += 1
            else:
                ignores += 1

        if crees:
            messages.success(request, f"{crees} produit(s) importé(s) avec succès.")
        if ignores:
            messages.warning(request, f"{ignores} ligne(s) ignorée(s) (doublon ou données invalides).")

    except Exception as e:
        messages.error(request, f"Erreur lors de la lecture du fichier : {e}")

    return redirect('ventes:produits')


def models_stock_min():
    from django.db.models import F
    return F('stock_minimum')


@login_required(login_url='/accounts/connexion/')
def ajouter_produit(request):
    boutique    = get_boutique_active(request)
    categories  = CategorieProduit.objects.filter(boutique=boutique)

    if request.method == 'POST':
        Produit.objects.create(
            boutique=boutique,
            nom=request.POST.get('nom'),
            description=request.POST.get('description', ''),
            reference=request.POST.get('reference', ''),
            prix_achat=request.POST.get('prix_achat', 0),
            prix_vente=request.POST.get('prix_vente'),
            stock_actuel=request.POST.get('stock_actuel', 0),
            stock_minimum=request.POST.get('stock_minimum', 0),
            unite=request.POST.get('unite', 'piece'),
            categorie=CategorieProduit.objects.filter(
                pk=request.POST.get('categorie_id')
            ).first(),
        )
        messages.success(request, "Produit ajouté.")
        return redirect('ventes:produits')

    return render(request, 'ventes/form_produit.html', {
        'categories': categories,
        'unite_choices': Produit.UNITE_CHOICES,
        'titre': 'Nouveau produit',
    })


@login_required(login_url='/accounts/connexion/')
def modifier_produit(request, pk):
    boutique = get_boutique_active(request)
    produit  = get_object_or_404(Produit, pk=pk, boutique=boutique)
    categories = CategorieProduit.objects.filter(boutique=boutique)

    if request.method == 'POST':
        produit.nom           = request.POST.get('nom', produit.nom)
        produit.prix_achat    = request.POST.get('prix_achat', produit.prix_achat)
        produit.prix_vente    = request.POST.get('prix_vente', produit.prix_vente)
        produit.stock_actuel  = request.POST.get('stock_actuel', produit.stock_actuel)
        produit.stock_minimum = request.POST.get('stock_minimum', produit.stock_minimum)
        produit.unite         = request.POST.get('unite', produit.unite)
        produit.description   = request.POST.get('description', produit.description)
        produit.save()
        messages.success(request, "Produit mis à jour.")
        return redirect('ventes:produits')

    return render(request, 'ventes/form_produit.html', {
        'produit': produit,
        'categories': categories,
        'unite_choices': Produit.UNITE_CHOICES,
        'titre': 'Modifier le produit',
    })

@login_required(login_url='/accounts/connexion/')
def supprimer_produit(request, pk):
    boutique = get_boutique_active(request)
    produit  = get_object_or_404(Produit, pk=pk, boutique=boutique)
 
    if request.method == 'POST':
        nom = produit.nom
        produit.delete()
        messages.success(request, f"Produit « {nom} » supprimé.")
 
    return redirect('ventes:produits')

from decimal import Decimal, InvalidOperation
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from clients.models import Vente


@login_required(login_url='/accounts/connexion/')
def rembourser_credit(request, pk):
    vente = get_object_or_404(Vente, pk=pk, statut=Vente.STATUT_CREDIT)

    if request.method == 'POST':
        moyen_paiement = request.POST.get('moyen_paiement', 'especes')
        notes = request.POST.get('notes', '').strip()
        try:
            montant = Decimal(request.POST.get('montant', '0'))
        except InvalidOperation:
            messages.error(request, "Montant invalide.")
        else:
            try:
                vente.enregistrer_remboursement(montant, moyen_paiement, notes)
                messages.success(request, "Remboursement enregistré.")
                return redirect('ventes:detail', pk=vente.pk)
            except ValueError as e:
                messages.error(request, str(e))

    return render(request, 'ventes/rembourser.html', {
        'vente': vente,
        'solde_du': vente.solde_du(),
        'montant_rembourse': vente.montant_rembourse(),
    })