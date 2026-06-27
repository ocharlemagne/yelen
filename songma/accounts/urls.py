from django.urls import path
from . import views

app_name = 'accounts'

urlpatterns = [
    path('inscription/', views.inscription, name='inscription'),
    path('connexion/', views.connexion, name='connexion'),
    path('deconnexion/', views.deconnexion, name='deconnexion'),
    
    path('profil/', views.profil, name='profil'),
    path('paiement-premium/', views.paiement_premium, name='paiement_premium'),
    path('paiement-callback/', views.paiement_callback, name='paiement_callback'),
    path('paiement-annule/', views.paiement_annule, name='paiement_annule'),
]