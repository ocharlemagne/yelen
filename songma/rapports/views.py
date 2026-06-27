from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from django.db.models import Sum, Count
from clients.models import Client, Vente, Produit, Campagne
from clients.utils import get_boutique_active
from groq import Groq
from django.conf import settings
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from datetime import timedelta


@login_required(login_url='/accounts/connexion/')
def dashboard_rapports(request):
    boutique = get_boutique_active(request)
    if not boutique:
        from django.shortcuts import redirect
        return redirect('boutiques:creer')

    now      = timezone.now()
    clients  = Client.objects.filter(boutique=boutique)
    ventes   = Vente.objects.filter(boutique=boutique, statut='paye')

    # Ventes par jour sur 7 jours
    ventes_semaine = []
    for i in range(6, -1, -1):
        jour = now.date() - timedelta(days=i)
        total = ventes.filter(date__date=jour).aggregate(
            t=Sum('montant_total')
        )['t'] or 0
        ventes_semaine.append({
            'jour': jour.strftime('%a'),
            'total': int(total),
        })

    # Ventes par moyen de paiement
    par_moyen = ventes.values('moyen_paiement').annotate(
        total=Sum('montant_total'),
        nb=Count('id')
    ).order_by('-total')

    total_mois = ventes.filter(
        date__month=now.month
    ).aggregate(t=Sum('montant_total'))['t'] or 0

    total_semaine = ventes.filter(
        date__gte=now - timedelta(days=7)
    ).aggregate(t=Sum('montant_total'))['t'] or 0

    produits_rupture = Produit.objects.filter(
        boutique=boutique, stock_actuel__lte=0
    )

    return render(request, 'rapports/index.html', {
        'boutique':          boutique,
        'nb_clients':        clients.count(),
        'nb_vip':            clients.filter(segment='vip').count(),
        'nb_inactifs':       clients.filter(segment='inactif').count(),
        'total_mois':        total_mois,
        'total_semaine':     total_semaine,
        'nb_ventes':         ventes.count(),
        'ventes_semaine':    ventes_semaine,
        'par_moyen':         par_moyen,
        'produits_rupture':  produits_rupture,
        'nb_campagnes':      Campagne.objects.filter(boutique=boutique, statut='envoyee').count(),
    })


@login_required(login_url='/accounts/connexion/')
def export_clients_excel(request):
    boutique = get_boutique_active(request)
    clients  = Client.objects.filter(boutique=boutique).prefetch_related('ventes')

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Clients"

    # Style header
    header_font    = Font(bold=True, color="FFFFFF", size=11)
    header_fill    = PatternFill("solid", fgColor="6366F1")
    header_align   = Alignment(horizontal="center", vertical="center")
    border         = Border(
        bottom=Side(style='thin', color='E2E8F0'),
        right=Side(style='thin', color='E2E8F0'),
    )

    headers = [
        "Nom complet", "Téléphone", "Localisation",
        "Segment", "Nb achats", "Total dépensé (FCFA)",
        "Dernier achat", "Date création"
    ]

    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font   = header_font
        cell.fill   = header_fill
        cell.alignment = header_align
        cell.border = border
        ws.column_dimensions[get_column_letter(col)].width = 18

    # Couleurs segment
    couleurs_segment = {
        'vip':      'DCFCE7',
        'fidele':   'EDE9FE',
        'nouveau':  'FEF3C7',
        'inactif':  'FEE2E2',
    }

    for row, client in enumerate(clients, 2):
        derniere = client.derniere_vente()
        couleur  = couleurs_segment.get(client.segment, 'FFFFFF')
        fill     = PatternFill("solid", fgColor=couleur)

        donnees = [
            client.nom_complet(),
            client.telephone,
            client.localisation or '—',
            client.get_segment_display(),
            client.nb_achats(),
            int(client.total_depense()),
            derniere.date.strftime('%d/%m/%Y') if derniere else '—',
            client.date_creation.strftime('%d/%m/%Y'),
        ]

        for col, valeur in enumerate(donnees, 1):
            cell = ws.cell(row=row, column=col, value=valeur)
            cell.fill   = fill
            cell.border = border
            cell.alignment = Alignment(vertical="center")

        ws.row_dimensions[row].height = 20

    # Figer la première ligne
    ws.freeze_panes = "A2"

    # Onglet résumé
    ws2 = wb.create_sheet("Résumé")
    ws2['A1'] = f"Rapport clients — {boutique.nom}"
    ws2['A1'].font = Font(bold=True, size=14)
    ws2['A3'] = "Total clients"
    ws2['B3'] = clients.count()
    ws2['A4'] = "Clients VIP"
    ws2['B4'] = clients.filter(segment='vip').count()
    ws2['A5'] = "Clients inactifs"
    ws2['B5'] = clients.filter(segment='inactif').count()
    ws2['A6'] = "Date d'export"
    ws2['B6'] = timezone.now().strftime('%d/%m/%Y %H:%M')

    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="clients_{boutique.nom}_{timezone.now().strftime("%Y%m%d")}.xlsx"'
    wb.save(response)
    return response


@login_required(login_url='/accounts/connexion/')
def export_ventes_excel(request):
    boutique = get_boutique_active(request)
    ventes   = Vente.objects.filter(boutique=boutique).select_related('client').prefetch_related('lignes')

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Ventes"

    header_font  = Font(bold=True, color="FFFFFF", size=11)
    header_fill  = PatternFill("solid", fgColor="10B981")
    border       = Border(bottom=Side(style='thin', color='E2E8F0'))

    headers = [
        "#", "Date", "Client", "Montant (FCFA)",
        "Moyen paiement", "Statut", "Produits"
    ]
    largeurs = [6, 14, 20, 16, 16, 10, 40]

    for col, (header, larg) in enumerate(zip(headers, largeurs), 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font   = header_font
        cell.fill   = header_fill
        cell.alignment = Alignment(horizontal="center")
        ws.column_dimensions[get_column_letter(col)].width = larg

    for row, vente in enumerate(ventes, 2):
        produits_str = ', '.join([
            f"{l.nom_produit} x{int(l.quantite)}" for l in vente.lignes.all()
        ])
        donnees = [
            vente.id,
            vente.date.strftime('%d/%m/%Y %H:%M'),
            vente.client.nom_complet() if vente.client else 'Anonyme',
            int(vente.montant_total),
            vente.get_moyen_paiement_display(),
            vente.get_statut_display(),
            produits_str or '—',
        ]
        fill_color = 'DCFCE7' if vente.statut == 'paye' else 'FEF3C7'
        fill = PatternFill("solid", fgColor=fill_color)

        for col, valeur in enumerate(donnees, 1):
            cell = ws.cell(row=row, column=col, value=valeur)
            cell.border = border
            if col in [1, 4]:
                cell.fill = fill

    # Onglet stats
    ws2 = wb.create_sheet("Statistiques")
    from django.db.models import Sum as DSum
    total = ventes.filter(statut='paye').aggregate(t=DSum('montant_total'))['t'] or 0
    ws2['A1'] = f"Rapport ventes — {boutique.nom}"
    ws2['A1'].font = Font(bold=True, size=14)
    ws2['A3'] = "Total encaissé"
    ws2['B3'] = f"{int(total):,} FCFA"
    ws2['A4'] = "Nombre de ventes"
    ws2['B4'] = ventes.count()
    ws2['A5'] = "Ventes en crédit"
    ws2['B5'] = ventes.filter(statut='credit').count()
    ws2['A6'] = "Date d'export"
    ws2['B6'] = timezone.now().strftime('%d/%m/%Y %H:%M')

    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="ventes_{boutique.nom}_{timezone.now().strftime("%Y%m%d")}.xlsx"'
    wb.save(response)
    return response


@login_required(login_url='/accounts/connexion/')
def rapport_ia(request):
    """Génère un rapport analytique complet via Groq"""
    boutique = get_boutique_active(request)
    clients  = Client.objects.filter(boutique=boutique)
    ventes   = Vente.objects.filter(boutique=boutique, statut='paye')
    produits = Produit.objects.filter(boutique=boutique)

    from django.db.models import Sum as DSum
    total_mois = ventes.filter(
        date__month=timezone.now().month
    ).aggregate(t=DSum('montant_total'))['t'] or 0

    prompt = f"""Tu es un consultant business expert pour PME africaines.
Génère un rapport analytique complet et actionnable pour cette boutique.

DONNÉES :
- Boutique : {boutique.nom} ({boutique.get_type_activite_display()}) à {boutique.ville or boutique.pays}
- Clients total : {clients.count()} | VIP: {clients.filter(segment='vip').count()} | Inactifs: {clients.filter(segment='inactif').count()}
- Ventes ce mois : {int(total_mois):,} FCFA
- Produits en rupture : {produits.filter(stock_actuel__lte=0).count()}

Génère un rapport structuré avec :
1. Résumé de la performance (2 phrases)
2. Points forts (2-3 points)
3. Points d'amélioration (2-3 points)
4. Recommandations prioritaires (3 actions concrètes)
5. Conseil stratégique pour le mois prochain

Réponds en français, sois concis et actionnable."""

    try:
        groq_client = Groq(api_key=settings.GROQ_API_KEY)
        response = groq_client.chat.completions.create(
            model=settings.GROQ_MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=600,
            temperature=0.6,
        )
        rapport = response.choices[0].message.content.strip()
    except Exception:
        rapport = "Impossible de générer le rapport IA. Vérifiez votre connexion."

    return JsonResponse({'rapport': rapport})