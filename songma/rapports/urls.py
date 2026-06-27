from django.urls import path
from . import views

app_name = 'rapports'

urlpatterns = [
    path('', views.dashboard_rapports, name='index'),
    path('export/clients/', views.export_clients_excel, name='export_clients'),
    path('export/ventes/', views.export_ventes_excel, name='export_ventes'),
    path('rapport-ia/', views.rapport_ia, name='rapport_ia'),
]