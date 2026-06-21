from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.db.models import Q
from .models import Client, Transaction
from .forms import ClientForm, TransactionForm


def liste_clients(request):
    segment = request.GET.get('segment', '')
    recherche = request.GET.get('q', '')

    clients = Client.objects.all()

    if segment:
        clients = clients.filter(segment=segment)
    if recherche:
        clients = clients.filter(
            Q(nom__icontains=recherche) |
            Q(prenom__icontains=recherche) |
            Q(telephone__icontains=recherche)
        )

    contexte = {
        'clients': clients,
        'segment_actif': segment,
        'recherche': recherche,
        'nb_total': Client.objects.count(),
        'nb_vip': Client.objects.filter(segment='vip').count(),
        'nb_inactifs': Client.objects.filter(segment='inactif').count(),
        'nb_nouveaux': Client.objects.filter(segment='nouveau').count(),
    }
    return render(request, 'clients/liste.html', contexte)


def detail_client(request, pk):
    client = get_object_or_404(Client, pk=pk)
    transactions = client.transactions.all()[:10]
    conseil_ia = _conseil_ia(client)

    contexte = {
        'client': client,
        'transactions': transactions,
        'conseil_ia': conseil_ia,
    }
    return render(request, 'clients/detail.html', contexte)


def creer_client(request):
    if request.method == 'POST':
        form = ClientForm(request.POST)
        if form.is_valid():
            client = form.save()
            messages.success(request, f"Client {client.nom_complet()} créé avec succès.")
            return redirect('clients:detail', pk=client.pk)
    else:
        form = ClientForm()
    return render(request, 'clients/form.html', {'form': form, 'titre': 'Nouveau client'})


def modifier_client(request, pk):
    client = get_object_or_404(Client, pk=pk)
    if request.method == 'POST':
        form = ClientForm(request.POST, instance=client)
        if form.is_valid():
            form.save()
            messages.success(request, "Client mis à jour.")
            return redirect('clients:detail', pk=client.pk)
    else:
        form = ClientForm(instance=client)
    return render(request, 'clients/form.html', {'form': form, 'titre': 'Modifier le client', 'client': client})


def ajouter_paiement(request, pk):
    client = get_object_or_404(Client, pk=pk)
    if request.method == 'POST':
        form = TransactionForm(request.POST)
        if form.is_valid():
            transaction = form.save(commit=False)
            transaction.client = client
            transaction.save()
            messages.success(request, f"Paiement de {transaction.montant} FCFA enregistré.")
            return redirect('clients:detail', pk=client.pk)
    else:
        form = TransactionForm()
    return render(request, 'clients/paiement.html', {'form': form, 'client': client})


def _conseil_ia(client):
    """Génère un conseil via Ollama (IA locale gratuite). Retourne un texte par défaut si indisponible."""
    import requests
    from django.conf import settings

    jours = client.jours_depuis_dernier_achat()
    nb = client.nb_achats()
    total = client.total_depense()

    prompt = f"""Tu es un copilote IA pour une petite boutique africaine.
Analyse ce client et donne UN conseil court et actionnable en français (2-3 phrases max).

Client : {client.nom_complet()}
Segment : {client.get_segment_display()}
Nombre d'achats : {nb}
Total dépensé : {total} FCFA
Jours depuis dernier achat : {jours if jours is not None else 'jamais acheté'}

Donne un conseil pratique pour fidéliser ou relancer ce client."""

    try:
        response = requests.post(
            settings.OLLAMA_URL,
            json={"model": settings.OLLAMA_MODEL, "prompt": prompt, "stream": False},
            timeout=10
        )
        if response.status_code == 200:
            return response.json().get('response', '').strip()
    except Exception:
        pass

    # Conseil par défaut si Ollama est absent
    if jours is None:
        return "Ce client n'a pas encore effectué d'achat. Proposez-lui une offre de bienvenue pour l'encourager à acheter."
    if jours > 30:
        return f"Ce client est inactif depuis {jours} jours. Envoyez-lui un SMS de relance avec une promotion."
    if client.segment == 'vip':
        return "Client VIP très actif. Offrez-lui un avantage exclusif pour renforcer sa fidélité."
    if client.segment == 'fidele':
        return "Bon client fidèle. Pensez à lui proposer vos nouveaux produits en avant-première."
    return "Nouveau client. Assurez un suivi de qualité pour le transformer en client fidèle."