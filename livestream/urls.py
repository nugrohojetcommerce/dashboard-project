from django.urls import path
from . import views

app_name = 'livestream'

urlpatterns = [
    path('', views.index_view, name='index'),
    path('api/summary/', views.api_summary_data, name='api_summary'),
    path('api/creators/', views.api_creators_data, name='api_creators'),
    path('api/creator-detail/', views.api_creator_detail, name='api_creator_detail'),
]
