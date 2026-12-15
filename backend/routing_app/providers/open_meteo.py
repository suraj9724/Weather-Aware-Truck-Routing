from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any

import requests
from django.core.cache import cache

from routing_app.domain.models import HourlyWeather, LatLng

from .base import ProviderError, SnappedCoord, snap_coord


class OpenMeteoProvider:
    source_name = "open-meteo"
    BASE_URL = "https://api.open-meteo.com/v1/forecast"
    CACHE_TTL_SECONDS = 30 * 60
    BATCH_SIZE = 50
    MAX_WORKERS = 4

    def __init__(
        self,
        session: requests.Session | None = None,
        timeout: float = 10.0,
        max_retries: int = 3,
    ):
        self.session = session or requests.Session()
        self.timeout = timeout
        self.max_retries = max_retries

    @staticmethod
    def _cache_key(coord: SnappedCoord) -> str:
        return f"weather:open_meteo:{coord[0]:.1f}:{coord[1]:.1f}"

    @staticmethod
    def _parse_hourly_block(block: dict[str, Any]) -> list[HourlyWeather]:
        hourly = block.get("hourly") or {}
        times = hourly.get("time") or []
        winds = hourly.get("wind_speed_10m") or []
        rains = hourly.get("rain") or []
        showers = hourly.get("showers") or []
        snows = hourly.get("snowfall") or []

        series: list[HourlyWeather] = []
        for idx, ts in enumerate(times):
            dt = datetime.fromisoformat(ts)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            else:
                dt = dt.astimezone(timezone.utc)

            wind_mph = float(winds[idx] or 0.0) if idx < len(winds) else 0.0
            rain_val = float(rains[idx] or 0.0) if idx < len(rains) else 0.0
            shower_val = float(showers[idx] or 0.0) if idx < len(showers) else 0.0
            snow_val = float(snows[idx] or 0.0) if idx < len(snows) else 0.0

            series.append(
                HourlyWeather(
                    forecast_hour=dt,
                    wind_mph=wind_mph,
                    rain_in_hr=rain_val + shower_val,
                    snow_in_hr=snow_val,
                )
            )
        return series

    def _fetch_batch(
        self, batch: list[SnappedCoord]
    ) -> dict[SnappedCoord, list[HourlyWeather]]:
        params = {
            "latitude": ",".join(f"{lat:.1f}" for lat, _ in batch),
            "longitude": ",".join(f"{lng:.1f}" for _, lng in batch),
            "hourly": "wind_speed_10m,rain,showers,snowfall",
            "wind_speed_unit": "mph",
            "precipitation_unit": "inch",
            "timezone": "UTC",
            "forecast_days": 7,
        }

        last_exc: Exception | None = None
        for attempt in range(self.max_retries):
            try:
                resp = self.session.get(
                    self.BASE_URL, params=params, timeout=self.timeout
                )
                if resp.status_code == 429 or resp.status_code >= 500:
                    last_exc = requests.HTTPError(
                        f"Open-Meteo HTTP {resp.status_code}", response=resp
                    )
                    if attempt < self.max_retries - 1:
                        time.sleep(0.4 * (2**attempt))
                        continue
                    resp.raise_for_status()
                resp.raise_for_status()
                payload = resp.json()
                blocks = payload if isinstance(payload, list) else [payload]

                parsed: dict[SnappedCoord, list[HourlyWeather]] = {}
                for coord, block in zip(batch, blocks):
                    series = self._parse_hourly_block(block)
                    if series:
                        parsed[coord] = series
                        cache.set(
                            self._cache_key(coord),
                            series,
                            timeout=self.CACHE_TTL_SECONDS,
                        )
                return parsed
            except requests.RequestException as exc:
                last_exc = exc
                if attempt < self.max_retries - 1:
                    time.sleep(0.4 * (2**attempt))
                    continue
        raise ProviderError(
            "weather_unavailable",
            f"Open-Meteo request failed: {last_exc}",
            status_code=502,
        )

    def get_series(
        self,
        points: list[LatLng],
        start_time: datetime | None = None,
    ) -> dict[SnappedCoord, list[HourlyWeather]]:
        unique_snapped = list(dict.fromkeys(snap_coord(p.lat, p.lng) for p in points))
        if not unique_snapped:
            return {}

        results: dict[SnappedCoord, list[HourlyWeather]] = {}
        missing: list[SnappedCoord] = []
        for coord in unique_snapped:
            cached = cache.get(self._cache_key(coord))
            if cached is not None:
                results[coord] = cached
            else:
                missing.append(coord)

        if not missing:
            return results

        batches = [
            missing[i : i + self.BATCH_SIZE]
            for i in range(0, len(missing), self.BATCH_SIZE)
        ]

        errors: list[Exception] = []
        with ThreadPoolExecutor(max_workers=min(self.MAX_WORKERS, len(batches))) as pool:
            futures = [pool.submit(self._fetch_batch, b) for b in batches]
            for fut in as_completed(futures):
                try:
                    results.update(fut.result())
                except Exception as exc:
                    errors.append(exc)

        if not results and errors:
            first = errors[0]
            if isinstance(first, ProviderError):
                raise first
            raise ProviderError(
                "weather_unavailable",
                f"Unable to fetch weather forecast: {first}",
                status_code=502,
            )

        return results
