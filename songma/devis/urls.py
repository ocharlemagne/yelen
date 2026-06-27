# devis/urls.py
from django.urls import path
from . import views

app_name = 'devis'

urlpatterns = [
    path('', views.liste_devis, name='liste'),
    path('creer/', views.creer_devis, name='creer'),
    path('<int:pk>/', views.detail_devis, name='detail'),
     path('modifier/<int:pk>/', views.modifier_devis, name='modifier'),
    path('envoyer/<int:pk>/', views.envoyer_devis, name='envoyer'),
    path('accepter/<int:pk>/', views.accepter_devis, name='accepter'),
    path('refuser/<int:pk>/', views.refuser_devis, name='refuser'),
    path('transforme/<int:pk>/', views.transformer_vente, name='transforme_vente'),
    path('supprimer/<int:pk>/', views.supprimer_devis, name='supprimer'),
    path('pdf/<int:pk>/', views.exporter_pdf, name='pdf'),
    path('<int:pk>/word/',   views.exporter_word,  name='exporter_word'),
    path('imprimer/<int:pk>/', views.exporter_pdf, name='imprimer'),  
]