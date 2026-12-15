from datetime import datetime, timezone

import pytest
import requests_mock
from django.core.cache import cache

from routing_app.domain.models import LatLng
from routing_app.providers.base import ProviderError, snap_coord
from routing_app.providers.mapbox import MapboxProvider
from routing_app.providers.mock_weather import MockWeatherProvider
from routing_app.providers.open_meteo import OpenMeteoProvider


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()
    yield
    cache.clear()


def test_mapbox_geocode_and_directions_mocked():
    provider = MapboxProvider(access_token="sk.test-token")

    geocode_payload = {
        "features": [
            {"place_name": "Chicago, Illinois, United States", "center": [-87.63, 41.88]}
        ]
    }
    directions_payload = {
        "code": "Ok",
        "routes": [
            {
                "distance": 160934.4,  # 100.0 miles
                "duration": 6000.0,  # 100.0 minutes
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[-87.63, 41.88], [-89.0, 41.88]],
                },
                "legs": [{"annotation": {"duration": [6000.0], "distance": [160934.4]}}],
            },
            {
                "distance": 177027.84,  # 110.0 miles
                "duration": 6600.0,  # 110.0 minutes
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[-87.63, 41.88], [-88.3, 42.3], [-89.0, 41.88]],
                },
                "legs": [{"annotation": {"duration": [3300.0, 3300.0]}}],
            },
        ],
    }

    with requests_mock.Mocker() as m:
        m.get(
            "https://api.mapbox.com/geocoding/v5/mapbox.places/Chicago.json",
            json=geocode_payload,
        )
        m.get(
            "https://api.mapbox.com/directions/v5/mapbox/driving/-87.63,41.88;-89.0,41.88",
            json=directions_payload,
        )

        places = provider.geocode("Chicago")
        assert places == [
            {"label": "Chicago, Illinois, United States", "lng": -87.63, "lat": 41.88}
        ]

        routes = provider.get_routes(
            LatLng(41.88, -87.63), LatLng(41.88, -89.0)
        )
        assert len(routes) == 2
        assert routes[0].id == "r1"
        assert routes[0].distance_miles == pytest.approx(100.0)
        assert routes[0].duration_min == pytest.approx(100.0)
        assert routes[0].segment_durations_sec == [6000.0]
        assert routes[1].segment_durations_sec == [3300.0, 3300.0]


def test_mapbox_no_route_raises_provider_error():
    provider = MapboxProvider(access_token="sk.test-token")
    with requests_mock.Mocker() as m:
        m.get(
            "https://api.mapbox.com/directions/v5/mapbox/driving/-87.63,41.88;-89.0,41.88",
            json={"code": "NoRoute", "routes": []},
        )
        with pytest.raises(ProviderError) as exc:
            provider.get_routes(LatLng(41.88, -87.63), LatLng(41.88, -89.0))
        assert exc.value.code == "no_route_found"
        assert "truck" in exc.value.message.lower()


def test_mapbox_422_unroutable_locations_raises_clean_no_route():
    provider = MapboxProvider(access_token="sk.secret-should-not-leak")
    with requests_mock.Mocker() as m:
        m.get(
            "https://api.mapbox.com/directions/v5/mapbox/driving/-74.0,40.7;-0.1,51.5",
            status_code=422,
            json={"code": "NoRoute", "message": "No route found"},
        )
        with pytest.raises(ProviderError) as exc:
            provider.get_routes(LatLng(40.7, -74.0), LatLng(51.5, -0.1))
        assert exc.value.code == "no_route_found"
        assert exc.value.status_code == 404
        assert "truck" in exc.value.message.lower()
        assert "sk.secret" not in exc.value.message


def test_open_meteo_snapping_batching_cache_and_retry():
    provider = OpenMeteoProvider(max_retries=2)
    sample_block = {
        "hourly": {
            "time": ["2026-12-16T20:00", "2026-12-16T21:00"],
            "wind_speed_10m": [15.0, 32.0],
            "rain": [0.1, 0.2],
            "showers": [0.05, 0.1],
            "snowfall": [0.0, 0.5],
        }
    }

    with requests_mock.Mocker() as m:
        # First call returns 429, second succeeds
        m.get(
            OpenMeteoProvider.BASE_URL,
            [
                {"status_code": 429, "json": {"error": True}},
                {"status_code": 200, "json": sample_block},
            ],
        )

        # Two points that snap to the same 0.1 deg cell
        pts = [LatLng(41.88, -87.63), LatLng(41.86, -87.61)]
        series = provider.get_series(pts)
        assert m.call_count == 2
        snapped = snap_coord(41.88, -87.63)
        assert snapped in series
        assert len(series[snapped]) == 2
        assert series[snapped][0].wind_mph == 15.0
        assert series[snapped][0].rain_in_hr == pytest.approx(0.15)

        # Second call hits cache -> 0 new HTTP requests
        series_cached = provider.get_series([LatLng(41.89, -87.59)])
        assert m.call_count == 2
        assert snapped in series_cached


def test_mock_weather_provider_is_deterministic_and_moves():
    provider = MockWeatherProvider()
    start = datetime(2026, 12, 16, 14, 0, tzinfo=timezone.utc)
    pt = LatLng(41.2, -88.0)
    s1 = provider.get_series([pt], start_time=start)
    s2 = provider.get_series([pt], start_time=start)

    snapped = snap_coord(pt.lat, pt.lng)
    assert s1[snapped] == s2[snapped]
    assert len(s1[snapped]) == 168
    # Storm moves away from the start point over time so hour 0 wind > hour 20 wind
    assert s1[snapped][0].wind_mph > s1[snapped][20].wind_mph
