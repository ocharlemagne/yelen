# social_media/urls.py
from django.urls import path
from . import views

app_name = 'social'

urlpatterns = [
    path('', views.index, name='index'),
    # path('', views.liste_posts, name='posts'),
    path('creer/', views.creer_post, name='creer'),
    path('modifier/<int:pk>/', views.modifier_post, name='modifier'),
]