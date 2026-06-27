from django.urls import path
from . import views

app_name = 'communication'

urlpatterns = [
    path('', views.liste_campagnes, name='liste'),
    path('nouvelle/', views.nouvelle_campagne, name='nouvelle'),
    path('<int:pk>/', views.detail_campagne, name='detail'),
    path('<int:pk>/envoyer/', views.envoyer_campagne, name='envoyer'),
    path('generer-message/', views.generer_message_ia, name='generer_message'),
    path('<int:pk>/supprimer/', views.supprimer_campagne, name='supprimer'),
]