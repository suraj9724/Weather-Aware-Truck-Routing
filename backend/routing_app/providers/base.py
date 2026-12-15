from __future__ import annotations

from datetime import datetime
from typing import Protocol

from routing_app.domain.models import HourlyWeather, LatLng, RawRoute

SnappedCoord = tuple[float, float]


def snap_coord(lat: float, lng: float) -> SnappedCoord:
    """Snap coordinates to a 0.1-degree grid (~7 miles) for weather batching and caching."""
    return (round(float(lat), 1), round(float(lng), 1))


class ProviderError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 502):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


class RoutingProvider(Protocol):
    def get_routes(self, origin: LatLng, destination: LatLng) -> list[RawRoute]:
        ...


class WeatherProvider(Protocol):
    source_name: str

    def get_series(
        self,
        points: list[LatLng],
        start_time: datetime | None = None,
    ) -> dict[SnappedCoord, list[HourlyWeather]]:
        ...
