# chariow/urls.py
from django.urls import path
from . import views

app_name = 'chariow'

urlpatterns = [
    path('', views.configuration, name='configuration'),
    path('importer-produits/', views.importer_produits, name='importer_produits'),  
    path('importer-ventes/', views.importer_ventes, name='importer_ventes'),
    # path('synchroniser/', views.synchroniser_produits, name='synchroniser'),
    # path('commandes/', views.commandes, name='commandes'),
    # path('importer/', views.importer_commandes, name='importer'),
    # path('transformer/<int:pk>/', views.transformer_commande, name='transformer'),


]