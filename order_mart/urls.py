from django.urls import path
from . import views

urlpatterns = [
    path("", views.index, name="order_mart"),
    path("daily_sales_api", views.daily_sales_api, name="daily_sales_api"),
    path("api/ai-insight/", views.ai_insight_api, name="order_mart_ai_insight"),
]