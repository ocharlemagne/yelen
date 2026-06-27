from django.urls import path
from . import views

app_name = 'ventes'

urlpatterns = [
    path('', views.liste_ventes, name='liste'),
    path('nouvelle/', views.nouvelle_vente, name='nouvelle'),
    path('<int:pk>/', views.detail_vente, name='detail'),
    path('produits/', views.liste_produits, name='produits'),
    path('produits/ajouter/', views.ajouter_produit, name='ajouter_produit'),
    path('produits/<int:pk>/modifier/', views.modifier_produit, name='modifier_produit'),
    path('<int:pk>/rembourser/', views.rembourser_credit, name='rembourser'),
    path('produits/importer/',  views.importer_produits,      name='importer_produits'),
    path('produits/template/',  views.template_csv_produits,  name='template_csv'),
    path('produit/supprimer/<int:pk>/', views.supprimer_produit, name='supprimer_produit'),
]