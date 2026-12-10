from django.urls import path
from . import views

app_name = 'livestream'

urlpatterns = [
    path('', views.index_view, name='index'),
    path('api/summary/', views.api_summary_data, name='api_summary'),
    path('api/brand-breakdown/', views.api_brand_breakdown, name='api_brand_breakdown'),
    path('api/creators/', views.api_creators_data, name='api_creators'),
    path('api/creator-breakdown/', views.api_creator_breakdown, name='api_creator_breakdown'),
    path('api/creator-detail/', views.api_creator_detail, name='api_creator_detail'),
    path('api/ai-insight/', views.api_ai_insight, name='api_ai_insight'),
]
