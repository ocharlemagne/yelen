# marketing/urls.py
from . import views
from django.urls import path
app_name = 'marketing'
urlpatterns = [
    path('posts/', views.generateur_posts, name='posts'),
]