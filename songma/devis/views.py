# devis/views.py
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from django.db.models import Sum, Count, Q
from .models import Devis, LigneDevis
from clients.models import Client, Produit, Boutique
from datetime import date

@login_required
def liste_devis(request):
    boutique = Boutique.objects.filter(proprietaire=request.user).first()
    if not boutique:
        messages.error(request, "Vous devez créer une boutique d'abord.")
        return redirect('boutiques:creer')
    
    devis = Devis.objects.filter(boutique=boutique)
    
    context = {
        'devis': devis,
        'total_devis': devis.count(),
        'devis_attente': devis.filter(statut__in=['brouillon', 'envoye']).count(),
        'devis_acceptes': devis.filter(statut='accepte').count(),
        'devis_transformes': devis.filter(statut='transforme').count(),
    }
    return render(request, 'devis/liste.html', context)

@login_required
def creer_devis(request):
    boutique = Boutique.objects.filter(proprietaire=request.user).first()
    if not boutique:
        messages.error(request, "Vous devez créer une boutique d'abord.")
        return redirect('boutiques:creer')
    
    clients = Client.objects.filter(boutique=boutique)
    produits = Produit.objects.filter(boutique=boutique, est_actif=True)
    
    if request.method == 'POST':
        try:
            # Créer ou récupérer le client
            client_id = request.POST.get('client')
            if client_id == 'nouveau':
                client = Client.objects.create(
                    boutique=boutique,
                    nom=request.POST.get('client_nom'),
                    telephone=request.POST.get('client_telephone'),
                    email=request.POST.get('client_email', ''),
                    localisation=request.POST.get('client_adresse', '')
                )
            else:
                client = get_object_or_404(Client, id=client_id, boutique=boutique)
            
            # Créer le devis
            devis = Devis.objects.create(
                boutique=boutique,
                client=client,
                client_nom=client.nom_complet(),
                client_telephone=client.telephone,
                client_email=client.email or '',
                date_expiration=request.POST.get('date_expiration'),
                remise=float(request.POST.get('remise', 0)),
                note=request.POST.get('note', '')
            )
            
            # Créer les lignes
            total = 0
            i = 0
            while True:
                produit_id = request.POST.get(f'produit_{i}')
                if not produit_id:
                    break
                    
                quantite = float(request.POST.get(f'quantite_{i}', 0))
                prix = float(request.POST.get(f'prix_{i}', 0))
                
                if quantite > 0 and prix > 0:
                    produit = Produit.objects.filter(id=produit_id, boutique=boutique).first()
                    ligne = LigneDevis.objects.create(
                        devis=devis,
                        produit=produit,
                        nom_produit=produit.nom if produit else 'Produit',
                        quantite=quantite,
                        prix_unitaire=prix,
                        sous_total=quantite * prix
                    )
                    total += ligne.sous_total
                i += 1
            
            # Mettre à jour le total avec remise
            if devis.remise > 0:
                total = total * (1 - devis.remise / 100)
            devis.montant_total = total
            devis.save()
            
            # Envoyer ou sauvegarder
            action = request.POST.get('action')
            if action == 'envoyer':
                devis.statut = 'envoye'
                devis.date_envoi = timezone.now()
                devis.save()
                messages.success(request, f"Devis {devis.numero} envoyé avec succès.")
            else:
                messages.success(request, f"Devis {devis.numero} sauvegardé en brouillon.")
            
            return redirect('devis:detail', devis.pk)
            
        except Exception as e:
            messages.error(request, f"Erreur: {str(e)}")
    
    context = {
        'clients': clients,
        'produits': produits,
        'date_expiration': (timezone.now() + timezone.timedelta(days=30)).date(),
    }
    return render(request, 'devis/creer.html', context)

@login_required
def detail_devis(request, pk):
    boutique = Boutique.objects.filter(proprietaire=request.user).first()
    devis = get_object_or_404(Devis, pk=pk, boutique=boutique)
    quantite_totale = devis.lignes.aggregate(total=Sum('quantite'))['total'] or 0

    context = {
        'devis': devis,
        'quantite_totale': quantite_totale,
        'now': timezone.now(),
    }
    return render(request, 'devis/detail.html', context)


# Ajouter dans devis/views.py

@login_required
def modifier_devis(request, pk):
    boutique = Boutique.objects.filter(proprietaire=request.user).first()
    devis = get_object_or_404(Devis, pk=pk, boutique=boutique)
    
    if devis.statut not in ['brouillon', 'refuse']:
        messages.error(request, "Ce devis ne peut plus être modifié.")
        return redirect('devis:detail', pk)
    
    clients = Client.objects.filter(boutique=boutique)
    produits = Produit.objects.filter(boutique=boutique, est_actif=True)
    
    if request.method == 'POST':
        try:
            devis.client_nom = request.POST.get('client_nom')
            devis.client_telephone = request.POST.get('client_telephone')
            devis.client_email = request.POST.get('client_email', '')
            devis.date_expiration = request.POST.get('date_expiration')
            devis.remise = float(request.POST.get('remise', 0))
            devis.note = request.POST.get('note', '')
            devis.save()
            
            # Supprimer les anciennes lignes
            devis.lignes.all().delete()
            
            # Créer les nouvelles lignes
            total = 0
            i = 0
            while True:
                nom_produit = request.POST.get(f'nom_produit_{i}')
                if not nom_produit:
                    break
                    
                quantite = float(request.POST.get(f'quantite_{i}', 0))
                prix = float(request.POST.get(f'prix_{i}', 0))
                
                if quantite > 0 and prix > 0:
                    ligne = LigneDevis.objects.create(
                        devis=devis,
                        nom_produit=nom_produit,
                        description=request.POST.get(f'description_{i}', ''),
                        quantite=quantite,
                        prix_unitaire=prix,
                        sous_total=quantite * prix
                    )
                    total += ligne.sous_total
                i += 1
            
            if devis.remise > 0:
                total = total * (1 - devis.remise / 100)
            devis.montant_total = total
            devis.save()
            
            messages.success(request, f"Devis {devis.numero} modifié avec succès.")
            return redirect('devis:detail', devis.pk)
            
        except Exception as e:
            messages.error(request, f"Erreur: {str(e)}")
    
    context = {
        'devis': devis,
        'clients': clients,
        'produits': produits,
    }
    return render(request, 'devis/modifier.html', context)

@login_required
def envoyer_devis(request, pk):
    boutique = Boutique.objects.filter(proprietaire=request.user).first()
    devis = get_object_or_404(Devis, pk=pk, boutique=boutique)
    
    if devis.statut != 'brouillon':
        messages.error(request, "Ce devis ne peut pas être envoyé.")
        return redirect('devis:detail', pk)
    
    devis.statut = 'envoye'
    devis.date_envoi = timezone.now()
    devis.save()
    
    messages.success(request, f"Devis {devis.numero} envoyé avec succès.")
    return redirect('devis:detail', devis.pk)

@login_required
def accepter_devis(request, pk):
    boutique = Boutique.objects.filter(proprietaire=request.user).first()
    devis = get_object_or_404(Devis, pk=pk, boutique=boutique)
    
    if devis.statut != 'envoye':
        messages.error(request, "Ce devis ne peut pas être accepté.")
        return redirect('devis:detail', pk)
    
    devis.statut = 'accepte'
    devis.save()
    
    messages.success(request, f"Devis {devis.numero} accepté.")
    return redirect('devis:detail', devis.pk)

@login_required
def refuser_devis(request, pk):
    boutique = Boutique.objects.filter(proprietaire=request.user).first()
    devis = get_object_or_404(Devis, pk=pk, boutique=boutique)
    
    if devis.statut != 'envoye':
        messages.error(request, "Ce devis ne peut pas être refusé.")
        return redirect('devis:detail', pk)
    
    devis.statut = 'refuse'
    devis.save()
    
    messages.success(request, f"Devis {devis.numero} refusé.")
    return redirect('devis:detail', devis.pk)

@login_required
def transformer_vente(request, pk):
    from clients.models import Vente, LigneVente
    
    boutique = Boutique.objects.filter(proprietaire=request.user).first()
    devis = get_object_or_404(Devis, pk=pk, boutique=boutique)
    
    if devis.statut not in ['accepte', 'envoye']:
        messages.error(request, "Ce devis ne peut pas être transformé en vente.")
        return redirect('devis:detail', pk)
    
    try:
        # Récupérer ou créer le client
        client = devis.client
        if not client:
            client = Client.objects.create(
                boutique=boutique,
                nom=devis.client_nom,
                telephone=devis.client_telephone,
                email=devis.client_email
            )
        
        # Créer la vente
        vente = Vente.objects.create(
            boutique=boutique,
            client=client,
            montant_total=devis.montant_total,
            moyen_paiement='especes',
            statut='paye',
            notes=f"Transformé depuis le devis {devis.numero}"
        )
        
        # Créer les lignes de vente
        for ligne_devis in devis.lignes.all():
            LigneVente.objects.create(
                vente=vente,
                produit=ligne_devis.produit,
                nom_produit=ligne_devis.nom_produit,
                quantite=ligne_devis.quantite,
                prix_unitaire=ligne_devis.prix_unitaire,
                sous_total=ligne_devis.sous_total
            )
            
            # Mettre à jour le stock
            if ligne_devis.produit:
                ligne_devis.produit.stock_actuel -= ligne_devis.quantite
                ligne_devis.produit.save(update_fields=['stock_actuel'])
        
        devis.statut = 'transforme'
        devis.save()
        
        messages.success(request, f"Devis transformé en vente #{vente.id}")
        return redirect('ventes:detail', vente.pk)
        
    except Exception as e:
        messages.error(request, f"Erreur: {str(e)}")
        return redirect('devis:detail', devis.pk)

@login_required
def supprimer_devis(request, pk):
    boutique = Boutique.objects.filter(proprietaire=request.user).first()
    devis = get_object_or_404(Devis, pk=pk, boutique=boutique)
    
    if request.method == 'POST':
        numero = devis.numero
        devis.delete()
        messages.success(request, f"Devis {numero} supprimé.")
        return redirect('devis:liste')
    
    return redirect('devis:detail', devis.pk)


@login_required
def exporter_pdf(request, pk):
    """Exporter le devis en PDF"""
    from django.http import HttpResponse
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import cm
    from reportlab.pdfgen import canvas
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle
    from reportlab.lib.enums import TA_CENTER, TA_RIGHT
    
    boutique = Boutique.objects.filter(proprietaire=request.user).first()
    if not boutique:
        messages.error(request, "Vous devez créer une boutique d'abord.")
        return redirect('boutiques:creer')
    
    devis = get_object_or_404(Devis, pk=pk, boutique=boutique)
    
    # Créer la réponse PDF
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="devis_{devis.numero}.pdf"'
    
    # Utiliser SimpleDocTemplate pour un meilleur rendu
    doc = SimpleDocTemplate(response, pagesize=A4, 
                           rightMargin=2*cm, leftMargin=2*cm,
                           topMargin=2*cm, bottomMargin=2*cm)
    
    styles = getSampleStyleSheet()
    style_normal = styles['Normal']
    style_heading = styles['Heading1']
    style_heading2 = styles['Heading2']
    
    # Style personnalisé pour le titre
    title_style = ParagraphStyle(
        'TitleStyle',
        parent=styles['Title'],
        fontSize=20,
        textColor=colors.HexColor('#4F46E5'),
        alignment=TA_CENTER,
        spaceAfter=20
    )
    
    # Contenu du PDF
    elements = []
    
    # Titre
    elements.append(Paragraph(f"DEVIS {devis.numero}", title_style))
    
    # Informations
    info_data = [
        [Paragraph("<b>Date:</b>", style_normal), Paragraph(devis.date_creation.strftime('%d/%m/%Y'), style_normal)],
        [Paragraph("<b>Client:</b>", style_normal), Paragraph(devis.client_nom, style_normal)],
        [Paragraph("<b>Téléphone:</b>", style_normal), Paragraph(devis.client_telephone, style_normal)],
        [Paragraph("<b>Email:</b>", style_normal), Paragraph(devis.client_email or 'Non renseigné', style_normal)],
        [Paragraph("<b>Expiration:</b>", style_normal), Paragraph(devis.date_expiration.strftime('%d/%m/%Y'), style_normal)],
        [Paragraph("<b>Statut:</b>", style_normal), Paragraph(devis.get_statut_display(), style_normal)],
    ]
    
    if devis.note:
        info_data.append([Paragraph("<b>Notes:</b>", style_normal), Paragraph(devis.note, style_normal)])
    
    info_table = Table(info_data, colWidths=[4*cm, 10*cm])
    info_table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    elements.append(info_table)
    elements.append(Paragraph("<br/><br/>", style_normal))
    
    # Tableau des produits
    table_data = [
        ['Produit', 'Qté', 'Prix unit.', 'Total']
    ]
    
    for ligne in devis.lignes.all():
        table_data.append([
            Paragraph(ligne.nom_produit, style_normal),
            str(int(ligne.quantite)),
            f"{int(ligne.prix_unitaire):,} FCFA",
            f"{int(ligne.sous_total):,} FCFA"
        ])
    
    # Ajouter le total
    table_data.append(['', '', 'TOTAL:', f"{int(devis.montant_total):,} FCFA"])
    
    # Créer le tableau
    table = Table(table_data, colWidths=[7*cm, 2*cm, 3.5*cm, 3.5*cm])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#F8FAFC')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.HexColor('#0F172A')),
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('ALIGN', (0, 0), (0, -1), 'LEFT'),
        ('ALIGN', (1, 0), (-1, -1), 'RIGHT'),
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('GRID', (0, 0), (-2, -2), 1, colors.HexColor('#E2E8F0')),
        ('LINEABOVE', (0, -1), (-1, -1), 1, colors.HexColor('#E2E8F0')),
        ('FONTWEIGHT', (2, -1), (3, -1), 'BOLD'),
        ('FONTSIZE', (2, -1), (3, -1), 12),
    ]))
    elements.append(table)
    
    # Conditions si présentes
    if devis.conditions:
        elements.append(Paragraph("<br/>", style_normal))
        elements.append(Paragraph("<b>Conditions:</b>", style_heading2))
        elements.append(Paragraph(devis.conditions, style_normal))
    
    # Pied de page
    elements.append(Paragraph("<br/><br/>", style_normal))
    elements.append(Paragraph(
        "Ce devis a été généré automatiquement par Songma - Votre copilote PME",
        styles['Italic']
    ))
    
    # Générer le PDF
    doc.build(elements)
    return response

@login_required
def exporter_word(request, pk):
    from django.http import HttpResponse
    from docx import Document
    from docx.shared import Pt, Cm, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.enum.table import WD_ALIGN_VERTICAL

    boutique = Boutique.objects.filter(proprietaire=request.user).first()
    devis = get_object_or_404(Devis, pk=pk, boutique=boutique)

    doc = Document()

    # Marges
    for section in doc.sections:
        section.top_margin    = Cm(2)
        section.bottom_margin = Cm(2)
        section.left_margin   = Cm(2.5)
        section.right_margin  = Cm(2.5)

    # ── Titre ──────────────────────────────────────────────
    titre = doc.add_heading('', level=0)
    run = titre.add_run(f'DEVIS {devis.numero}')
    run.font.color.rgb = RGBColor(0x4F, 0x46, 0xE5)
    run.font.size = Pt(22)
    titre.alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.add_paragraph()

    # ── Infos boutique + client côte à côte ───────────────
    table_header = doc.add_table(rows=1, cols=2)
    table_header.style = 'Table Grid'

    # Colonne boutique
    cell_boutique = table_header.cell(0, 0)
    cell_boutique.text = ''
    p = cell_boutique.paragraphs[0]
    p.add_run(f'{boutique.nom}\n').bold = True
    p.add_run(f'{boutique.ville or ""} {boutique.pays}\n')
    p.add_run(f'Tel : {boutique.telephone or ""}')

    # Colonne client
    cell_client = table_header.cell(0, 1)
    cell_client.text = ''
    p2 = cell_client.paragraphs[0]
    p2.add_run('Client :\n').bold = True
    p2.add_run(f'{devis.client_nom}\n')
    p2.add_run(f'Tel : {devis.client_telephone}\n')
    if devis.client_email:
        p2.add_run(f'Email : {devis.client_email}')

    doc.add_paragraph()

    # ── Infos devis ────────────────────────────────────────
    infos = doc.add_paragraph()
    infos.add_run('Date : ').bold = True
    infos.add_run(f"{devis.date_creation.strftime('%d/%m/%Y')}    ")
    infos.add_run('Expiration : ').bold = True
    infos.add_run(f"{devis.date_expiration.strftime('%d/%m/%Y')}    ")
    infos.add_run('Statut : ').bold = True
    infos.add_run(devis.get_statut_display())

    doc.add_paragraph()

    # ── Tableau des produits ───────────────────────────────
    lignes = devis.lignes.all()
    table = doc.add_table(rows=1 + len(lignes) + 1, cols=4)
    table.style = 'Table Grid'

    # En-tête
    headers = ['Produit', 'Quantité', 'Prix unitaire', 'Total']
    for i, h in enumerate(headers):
        cell = table.cell(0, i)
        cell.text = h
        cell.paragraphs[0].runs[0].bold = True
        cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER

    # Lignes produits
    for row_idx, ligne in enumerate(lignes, start=1):
        table.cell(row_idx, 0).text = ligne.nom_produit
        table.cell(row_idx, 1).text = str(int(ligne.quantite))
        table.cell(row_idx, 2).text = f"{int(ligne.prix_unitaire):,} FCFA"
        table.cell(row_idx, 3).text = f"{int(ligne.sous_total):,} FCFA"
        for col in range(4):
            table.cell(row_idx, col).paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER

    # Ligne total
    total_row = len(lignes) + 1
    table.cell(total_row, 0).merge(table.cell(total_row, 2))
    cell_total_label = table.cell(total_row, 0)
    cell_total_label.text = 'TOTAL'
    cell_total_label.paragraphs[0].runs[0].bold = True
    cell_total_label.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT

    cell_total = table.cell(total_row, 3)
    cell_total.text = f"{int(devis.montant_total):,} FCFA"
    cell_total.paragraphs[0].runs[0].bold = True
    cell_total.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.add_paragraph()

    # ── Note et conditions ─────────────────────────────────
    if devis.note:
        p = doc.add_paragraph()
        p.add_run('Note : ').bold = True
        p.add_run(devis.note)

    if devis.conditions:
        p = doc.add_paragraph()
        p.add_run('Conditions : ').bold = True
        p.add_run(devis.conditions)

    doc.add_paragraph()

    # ── Pied de page ───────────────────────────────────────
    pied = doc.add_paragraph('Document généré par Songma — Votre copilote PME')
    pied.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pied.runs[0].font.color.rgb = RGBColor(0x94, 0xA3, 0xB8)
    pied.runs[0].font.size = Pt(9)

    # ── Réponse HTTP ───────────────────────────────────────
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    )
    response['Content-Disposition'] = f'attachment; filename="devis_{devis.numero}.docx"'
    doc.save(response)
    return response

@login_required
def imprimer_devis(request, pk):
    """Redirige vers l'export PDF"""
    return exporter_pdf(request, pk)

# def exporter_pdf(request, pk):
#     """Exporter le devis en PDF"""
#     from django.http import HttpResponse
#     from reportlab.lib.pagesizes import A4
#     from reportlab.lib.units import cm
#     from reportlab.pdfgen import canvas
#     from reportlab.lib import colors
    
#     boutique = Boutique.objects.filter(proprietaire=request.user).first()
#     devis = get_object_or_404(Devis, pk=pk, boutique=boutique)
    
#     response = HttpResponse(content_type='application/pdf')
#     response['Content-Disposition'] = f'attachment; filename="devis_{devis.numero}.pdf"'
    
#     c = canvas.Canvas(response, pagesize=A4)
#     width, height = A4
    
#     # En-tête
#     c.setFont("Helvetica-Bold", 20)
#     c.drawString(2*cm, height - 2*cm, f"DEVIS {devis.numero}")
    
#     c.setFont("Helvetica", 10)
#     c.drawString(2*cm, height - 2.5*cm, f"Date: {devis.date_creation|date:'d/m/Y'}")
#     c.drawString(2*cm, height - 3*cm, f"Client: {devis.client_nom}")
#     c.drawString(2*cm, height - 3.5*cm, f"Téléphone: {devis.client_telephone}")
    
#     # Lignes
#     y = height - 5*cm
#     c.setFont("Helvetica-Bold", 10)
#     c.drawString(2*cm, y, "Produit")
#     c.drawString(10*cm, y, "Qté")
#     c.drawString(12*cm, y, "Prix")
#     c.drawString(15*cm, y, "Total")
    
#     y -= 0.5*cm
#     c.setFont("Helvetica", 9)
#     for ligne in devis.lignes.all():
#         c.drawString(2*cm, y, ligne.nom_produit[:30])
#         c.drawString(10*cm, y, str(int(ligne.quantite)))
#         c.drawString(12*cm, y, f"{int(ligne.prix_unitaire):,}")
#         c.drawString(15*cm, y, f"{int(ligne.sous_total):,}")
#         y -= 0.5*cm
    
#     # Total
#     y -= 0.5*cm
#     c.setFont("Helvetica-Bold", 12)
#     c.drawString(12*cm, y, "TOTAL:")
#     c.drawString(15*cm, y, f"{int(devis.montant_total):,} FCFA")
    
#     c.showPage()
#     c.save()
#     return response