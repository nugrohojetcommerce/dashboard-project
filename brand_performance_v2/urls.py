from django.urls import path
from . import views

urlpatterns = [
    path("", views.summary_view, name="brand_performance_v2"),
    path("summary/", views.summary_view, name="brand_performance_v2_summary"),
    path("api/summary/", views.summary_api, name="brand_performance_v2_summary_api"),
    path("api/summary/ai-insight/", views.summary_ai_insight_api, name="brand_performance_v2_summary_ai_insight"),
    path("analytics/", views.analytics_view, name="brand_performance_v2_analytics"),
    path("api/analytics/", views.analytics_api, name="brand_performance_v2_analytics_api"),
    path("api/analytics/ai-insight/", views.analytics_ai_insight_api, name="brand_performance_v2_analytics_ai_insight"),
]

