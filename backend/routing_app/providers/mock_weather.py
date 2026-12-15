from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

from routing_app.domain.models import HourlyWeather, LatLng

from .base import SnappedCoord, snap_coord


class MockWeatherProvider:
    """Deterministic moving storm generator for reliable demos and tests."""

    source_name = "mock"
    FORECAST_HOURS = 168  # 7 days

    def _weather_at(
        self, lat: float, lng: float, hour_utc: datetime, base_hour: datetime
    ) -> HourlyWeather:
        elapsed_hours = (hour_utc - base_hour).total_seconds() / 3600.0
        # Start the primary storm near the eastern corridor start (-88.0, 41.2) at +0h
        # and sweep westward across the corridor (~17 deg over 48 hours).
        storm_lng = -88.0 - 0.36 * elapsed_hours
        dlng = ((lng - storm_lng + 9.0) % 18.0) - 9.0
        dlat = ((lat - 41.2 + 4.5) % 9.0) - 4.5

        dist_sq = (dlng / 1.8) ** 2 + (dlat / 1.3) ** 2
        intensity = math.exp(-dist_sq)

        wind_mph = round(10.0 + 44.0 * intensity, 1)  # 10 mph calm up to 54 mph core
        rain_in_hr = round(0.85 * max(0.0, intensity - 0.35) / 0.65, 2) if lat < 40.2 else 0.0
        snow_in_hr = round(2.6 * max(0.0, intensity - 0.35) / 0.65, 2) if lat >= 40.2 else 0.0

        return HourlyWeather(
            forecast_hour=hour_utc,
            wind_mph=wind_mph,
            rain_in_hr=rain_in_hr,
            snow_in_hr=snow_in_hr,
        )

    def get_series(
        self,
        points: list[LatLng],
        start_time: datetime | None = None,
    ) -> dict[SnappedCoord, list[HourlyWeather]]:
        anchor = (start_time or datetime.now(timezone.utc)).astimezone(timezone.utc)
        base_hour = anchor.replace(minute=0, second=0, microsecond=0)
        unique_snapped = list(dict.fromkeys(snap_coord(p.lat, p.lng) for p in points))

        results: dict[SnappedCoord, list[HourlyWeather]] = {}
        for lat, lng in unique_snapped:
            results[(lat, lng)] = [
                self._weather_at(
                    lat, lng, base_hour + timedelta(hours=h), base_hour
                )
                for h in range(self.FORECAST_HOURS)
            ]
        return results
