from django.urls import path
from . import views

app_name = 'boutiques'

urlpatterns = [
    path('', views.liste_boutiques, name='liste'),
    path('creer/', views.creer_boutique, name='creer'),
    path('<int:pk>/activer/', views.activer_boutique, name='activer'),
    path('<int:pk>/modifier/', views.modifier_boutique, name='modifier'),
]