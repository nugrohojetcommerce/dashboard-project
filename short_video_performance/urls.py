from django.urls import path
from . import views

urlpatterns = [
    path("", views.summary_view, name="short_video_performance"),
    path("summary/", views.summary_view, name="short_video_performance_summary"),
    path("api/summary/", views.summary_api, name="short_video_performance_summary_api"),
    path("analytics/", views.analytics_view, name="short_video_performance_analytics"),
    path("api/analytics/", views.analytics_api, name="short_video_performance_analytics_api"),
    path("api/creators/", views.creators_api, name="short_video_performance_creators_api"),
]
