from django.contrib import admin
from django.urls import path, include
from clients.views import prediction_rupture, assistant_vocal
from clients.messaging import campagne_relance

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('landing.urls', namespace='landing')),
    path('clients/', include('clients.urls', namespace='clients')),
    path('dashboard/', include('dashboard.urls', namespace='dashboard')),
    path('accounts/', include('accounts.urls', namespace='accounts')),
    path('ia/', include('ia.urls', namespace='ia')),
    path('produits/prediction/', prediction_rupture, name='prediction_rupture'),
    
    path('api/assistant/', assistant_vocal, name='assistant_vocal'),
    
    # Gestion des messages
    path('clients/relance/', campagne_relance, name='campagne_relance'),
    path('boutiques/', include('boutiques.urls', namespace='boutiques')),
    path('ventes/', include('ventes.urls', namespace='ventes')),
    path('communication/', include('communication.urls', namespace='communication')),
    path('rapports/', include('rapports.urls', namespace='rapports')),
    path('devis/', include('devis.urls')),
    path('formalites/', include('formalites.urls')),
    path('social/', include('social.urls')),
    path('chariow/', include('chariow.urls')),
    path('marketing/', include('marketing.urls')),

]