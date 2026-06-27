from django.urls import path
from . import views

app_name = 'ia'

urlpatterns = [
    path('chat/', views.chat_view, name='chat'),
    path('chat/api/', views.chat_api, name='chat_api'),
    path('vocal/', views.transcription_vocale, name='vocal'),
]