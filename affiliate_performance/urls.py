from django.urls import path
from . import views

urlpatterns = [
    path("", views.index_view, name="affiliate_performance"),
    path("api/summary/", views.api_summary_data, name="affiliate_api_summary"),
    path("api/brand-breakdown/", views.api_brand_breakdown, name="affiliate_api_brand_breakdown"),
    path("api/creator-overview/", views.api_creator_overview, name="affiliate_api_creator_overview"),
    path("api/creators/", views.api_creator_list, name="affiliate_api_creators"),
    path("api/creator-detail/", views.api_creator_detail, name="affiliate_api_creator_detail"),
]
