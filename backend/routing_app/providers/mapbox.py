from __future__ import annotations

from typing import Any
from urllib.parse import quote

import requests

from routing_app.domain.models import LatLng, RawRoute

from .base import ProviderError

METERS_PER_MILE = 1609.344
MAX_ROUTES = 3


class MapboxProvider:
    BASE_URL = "https://api.mapbox.com"

    def __init__(
        self,
        access_token: str,
        session: requests.Session | None = None,
        timeout: float = 10.0,
    ):
        self.access_token = access_token.strip()
        self.session = session or requests.Session()
        self.timeout = timeout

    def _require_token(self) -> str:
        if not self.access_token:
            raise ProviderError(
                "routing_unavailable",
                "MAPBOX_SECRET_TOKEN is not configured on the server.",
                status_code=503,
            )
        return self.access_token

    def geocode(self, query: str, limit: int = 5) -> list[dict[str, Any]]:
        token = self._require_token()
        cleaned = query.strip()
        if not cleaned:
            return []

        url = f"{self.BASE_URL}/geocoding/v5/mapbox.places/{quote(cleaned)}.json"
        try:
            resp = self.session.get(
                url,
                params={
                    "access_token": token,
                    "autocomplete": "true",
                    "limit": limit,
                    "types": "place,locality,address,poi",
                },
                timeout=self.timeout,
            )
            resp.raise_for_status()
            payload = resp.json()
        except requests.HTTPError as exc:
            status = exc.response.status_code if exc.response is not None else 502
            raise ProviderError(
                "geocoding_unavailable",
                f"Location search returned an error (HTTP {status}).",
                status_code=502,
            ) from exc
        except requests.RequestException as exc:
            raise ProviderError(
                "geocoding_unavailable",
                "Could not reach the location search service. Please try again.",
                status_code=502,
            ) from exc

        results: list[dict[str, Any]] = []
        for feature in payload.get("features", []):
            center = feature.get("center") or []
            if len(center) < 2:
                continue
            results.append(
                {
                    "label": feature.get("place_name") or feature.get("text") or cleaned,
                    "lng": float(center[0]),
                    "lat": float(center[1]),
                }
            )
        return results

    def get_routes(self, origin: LatLng, destination: LatLng) -> list[RawRoute]:
        token = self._require_token()
        coords_str = f"{origin.lng},{origin.lat};{destination.lng},{destination.lat}"
        url = f"{self.BASE_URL}/directions/v5/mapbox/driving/{coords_str}"

        try:
            resp = self.session.get(
                url,
                params={
                    "access_token": token,
                    "alternatives": "true",
                    "geometries": "geojson",
                    "overview": "full",
                    "annotations": "duration,distance",
                },
                timeout=self.timeout,
            )
            if resp.status_code in (400, 404, 422):
                payload = resp.json()
                mb_code = payload.get("code", "")
                if mb_code in {"NoRoute", "NoSegment"} or resp.status_code == 422:
                    raise ProviderError(
                        "no_route_found",
                        "No drivable route is available for truck vehicles between these locations (locations may be separated by water or outside the connected road network).",
                        status_code=404,
                    )
                raise ProviderError(
                    "invalid_route_request",
                    payload.get("message")
                    or "Unable to calculate a truck route for the selected locations.",
                    status_code=400,
                )
            resp.raise_for_status()
            payload = resp.json()
        except ProviderError:
            raise
        except requests.HTTPError as exc:
            status = exc.response.status_code if exc.response is not None else 502
            raise ProviderError(
                "routing_unavailable",
                f"Routing service returned an error (HTTP {status}). Please try again.",
                status_code=502,
            ) from exc
        except requests.RequestException as exc:
            raise ProviderError(
                "routing_unavailable",
                "Could not reach the routing service. Please try again.",
                status_code=502,
            ) from exc

        if payload.get("code") != "Ok" or not payload.get("routes"):
            raise ProviderError(
                "no_route_found",
                "No drivable route is available for truck vehicles between these locations (locations may be separated by water or outside the connected road network).",
                status_code=404,
            )

        raw_routes: list[RawRoute] = []
        for idx, route in enumerate(payload["routes"][:MAX_ROUTES]):
            geometry = route.get("geometry") or {}
            coordinates = [
                (float(pt[0]), float(pt[1]))
                for pt in geometry.get("coordinates", [])
                if len(pt) >= 2
            ]
            segment_durations: list[float] = []
            for leg in route.get("legs", []):
                annotation = leg.get("annotation") or {}
                segment_durations.extend(
                    float(d) for d in annotation.get("duration", [])
                )

            raw_routes.append(
                RawRoute(
                    id=f"r{idx + 1}",
                    label=f"Route {idx + 1}",
                    distance_miles=round(float(route.get("distance", 0.0)) / METERS_PER_MILE, 2),
                    duration_min=round(float(route.get("duration", 0.0)) / 60.0, 2),
                    coordinates=coordinates,
                    segment_durations_sec=segment_durations,
                )
            )
        return raw_routes
