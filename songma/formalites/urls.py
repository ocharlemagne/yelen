# formalites/urls.py
from django.urls import path
from . import views

app_name = 'formalites'

urlpatterns = [
    path('', views.liste_demarches, name='liste'),
    path('creer/', views.creer_demarche, name='creer'),
    path('<int:pk>/', views.detail_demarche, name='detail'),
]