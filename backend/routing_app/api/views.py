from __future__ import annotations

from django.conf import settings
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from routing_app.domain.models import LatLng
from routing_app.providers.base import ProviderError
from routing_app.providers.mapbox import MapboxProvider
from routing_app.providers.mock_weather import MockWeatherProvider
from routing_app.providers.open_meteo import OpenMeteoProvider
from routing_app.services.analyze import analyze_trip

from .serializers import AnalyzeRequestSerializer


def _get_routing_provider() -> MapboxProvider:
    return MapboxProvider(access_token=settings.MAPBOX_SECRET_TOKEN)


def _get_weather_provider():
    if settings.WEATHER_PROVIDER.lower() == "mock":
        return MockWeatherProvider()
    return OpenMeteoProvider()


@api_view(["GET"])
def health_view(request):
    return Response(
        {
            "status": "ok",
            "service": "truck-weather-router",
            "weather_provider": settings.WEATHER_PROVIDER,
        }
    )


@api_view(["GET"])
def geocode_view(request):
    query = (request.query_params.get("q") or "").strip()
    if len(query) < 2:
        return Response({"results": []})

    try:
        results = _get_routing_provider().geocode(query)
    except ProviderError as exc:
        return Response(
            {"code": exc.code, "message": exc.message},
            status=exc.status_code,
        )
    return Response({"results": results})


@api_view(["POST"])
def analyze_view(request):
    serializer = AnalyzeRequestSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(
            {
                "code": "invalid_input",
                "message": "Invalid trip analysis parameters.",
                "errors": serializer.errors,
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    data = serializer.validated_data
    origin = LatLng(lat=data["origin"]["lat"], lng=data["origin"]["lng"])
    destination = LatLng(
        lat=data["destination"]["lat"], lng=data["destination"]["lng"]
    )

    try:
        result = analyze_trip(
            origin=origin,
            destination=destination,
            departure_time=data["departure_time"],
            load_lbs=data["load_lbs"],
            interval_miles=data["interval_miles"],
            routing_provider=_get_routing_provider(),
            weather_provider=_get_weather_provider(),
            truck_duration_factor=settings.TRUCK_DURATION_FACTOR,
        )
    except ProviderError as exc:
        return Response(
            {"code": exc.code, "message": exc.message},
            status=exc.status_code,
        )

    return Response(result, status=status.HTTP_200_OK)
