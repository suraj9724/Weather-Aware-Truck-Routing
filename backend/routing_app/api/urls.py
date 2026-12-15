from django.urls import path

from . import views

urlpatterns = [
    path("health", views.health_view, name="health"),
    path("geocode", views.geocode_view, name="geocode"),
    path("analyze", views.analyze_view, name="analyze"),
]
