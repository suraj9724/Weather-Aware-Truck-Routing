from datetime import datetime, timedelta, timezone

import pytest
import requests_mock
from django.test import override_settings
from rest_framework.test import APIClient

from routing_app.providers.mock_weather import MockWeatherProvider


@override_settings(MAPBOX_SECRET_TOKEN="sk.test-token", WEATHER_PROVIDER="mock")
def test_analyze_endpoint_contract_and_mock_storm_recommendation():
    client = APIClient()
    dep = (datetime.now(timezone.utc) + timedelta(hours=2)).replace(
        minute=0, second=0, microsecond=0
    )

    # Route 1 passes directly through the MockWeatherProvider storm center (lat=41.2, lng=-88.0)
    # Route 2 detours south (lat=38.0) around the storm core and is slightly longer/slower
    directions_payload = {
        "code": "Ok",
        "routes": [
            {
                "distance": 321868.8,  # 200 miles
                "duration": 10800.0,  # 180 min
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[-89.0, 41.2], [-88.0, 41.2], [-87.0, 41.2]],
                },
                "legs": [{"annotation": {"duration": [5400.0, 5400.0]}}],
            },
            {
                "distance": 354055.68,  # 220 miles
                "duration": 12000.0,  # 200 min
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[-89.0, 41.2], [-88.0, 38.0], [-87.0, 41.2]],
                },
                "legs": [{"annotation": {"duration": [6000.0, 6000.0]}}],
            },
        ],
    }

    with requests_mock.Mocker() as m:
        m.get(
            "https://api.mapbox.com/directions/v5/mapbox/driving/-89.0,41.2;-87.0,41.2",
            json=directions_payload,
        )

        resp = client.post(
            "/api/analyze",
            data={
                "origin": {"label": "West", "lat": 41.2, "lng": -89.0},
                "destination": {"label": "East", "lat": 41.2, "lng": -87.0},
                "departure_time": dep.isoformat(),
                "load_lbs": 42000,
                "interval_miles": None,
            },
            format="json",
        )

    assert resp.status_code == 200
    body = resp.json()

    # Validate top-level contract
    assert body["meta"]["interval_miles"] == 25
    assert body["meta"]["weather_source"] == "mock"
    assert body["meta"]["fewer_than_3_routes"] is True
    assert body["meta"]["route_count"] == 2
    assert "generated_at" in body["meta"]

    # Mock storm over route 1 makes route 2 (longer/slower) the winner
    assert body["recommended_route_id"] == "r2"
    assert "Route 2" in body["recommendation_reason"]

    # Validate route shape
    assert len(body["routes"]) == 2
    r2 = body["routes"][1]
    assert r2["id"] == "r2"
    assert r2["label"] == "Route 2"
    assert r2["geometry"]["type"] == "LineString"
    assert set(r2["summary"]["miles_by_level"].keys()) == {
        "low",
        "moderate",
        "high",
        "severe",
        "no_travel",
    }
    cp0 = r2["checkpoints"][0]
    assert set(cp0.keys()) == {"index", "mile", "lat", "lng", "eta", "weather", "risk"}
    assert cp0["weather"]["available"] is True
    assert set(cp0["risk"].keys()) == {"wind", "rain", "snow", "final", "reasons"}

    # Validate heatmap contract
    assert body["heatmap"]["hours"] == 48
    assert len(body["heatmap"]["points"]) > 0
    assert len(body["heatmap"]["points"][0]["risk"]) == 48
    route_ids_in_heatmap = {
        rid for pt in body["heatmap"]["points"] for rid in pt["route_ids"]
    }
    assert {"r1", "r2"}.issubset(route_ids_in_heatmap)


def test_analyze_validation_errors():
    client = APIClient()
    # Naive datetime rejected, invalid load rejected
    resp = client.post(
        "/api/analyze",
        data={
            "origin": {"label": "A", "lat": 41.88, "lng": -87.63},
            "destination": {"label": "B", "lat": 39.74, "lng": -104.99},
            "departure_time": "2026-12-16T14:00:00",
            "load_lbs": 200000,
            "interval_miles": None,
        },
        format="json",
    )
    assert resp.status_code == 400
    body = resp.json()
    assert body["code"] == "invalid_input"
    assert "errors" in body
    assert "departure_time" in body["errors"]
    assert "load_lbs" in body["errors"]


@override_settings(MAPBOX_SECRET_TOKEN="", WEATHER_PROVIDER="mock")
def test_analyze_missing_mapbox_token_returns_clean_json_error():
    client = APIClient()
    dep = datetime.now(timezone.utc) + timedelta(hours=1)
    resp = client.post(
        "/api/analyze",
        data={
            "origin": {"label": "A", "lat": 41.88, "lng": -87.63},
            "destination": {"label": "B", "lat": 39.74, "lng": -104.99},
            "departure_time": dep.isoformat(),
            "load_lbs": 42000,
            "interval_miles": None,
        },
        format="json",
    )
    assert resp.status_code == 503
    assert resp.json()["code"] == "routing_unavailable"


@override_settings(MAPBOX_SECRET_TOKEN="sk.test-token", WEATHER_PROVIDER="mock")
def test_analyze_same_origin_and_destination():
    client = APIClient()
    dep = (datetime.now(timezone.utc) + timedelta(hours=1)).replace(
        minute=0, second=0, microsecond=0
    )
    directions_payload = {
        "code": "Ok",
        "routes": [
            {
                "distance": 0.0,
                "duration": 0.0,
                "geometry": {"type": "LineString", "coordinates": [[-87.63, 41.88]]},
                "legs": [{"annotation": {"duration": []}}],
            }
        ],
    }

    with requests_mock.Mocker() as m:
        m.get(
            "https://api.mapbox.com/directions/v5/mapbox/driving/-87.63,41.88;-87.63,41.88",
            json=directions_payload,
        )
        resp = client.post(
            "/api/analyze",
            data={
                "origin": {"label": "Chicago, IL", "lat": 41.88, "lng": -87.63},
                "destination": {"label": "Chicago, IL", "lat": 41.88, "lng": -87.63},
                "departure_time": dep.isoformat(),
                "load_lbs": 35000,
                "interval_miles": None,
            },
            format="json",
        )

    assert resp.status_code == 200
    body = resp.json()
    assert len(body["routes"]) == 1
    assert len(body["routes"][0]["checkpoints"]) == 1
    assert body["meta"]["fewer_than_3_routes"] is True


@override_settings(MAPBOX_SECRET_TOKEN="sk.test-token", WEATHER_PROVIDER="open_meteo")
def test_analyze_eta_beyond_forecast_marks_unavailable():
    client = APIClient()
    dep = (datetime.now(timezone.utc) + timedelta(days=5, hours=12)).replace(
        minute=0, second=0, microsecond=0
    )
    directions_payload = {
        "code": "Ok",
        "routes": [
            {
                "distance": 3218688.0,  # 2000 miles -> pushes ETA past 7-day window
                "duration": 180000.0,  # 50 hours
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[-87.63, 41.88], [-104.99, 39.74]],
                },
                "legs": [{"annotation": {"duration": [180000.0]}}],
            }
        ],
    }
    # Open-Meteo sample only covers today + 1 hour, so far-future checkpoints have no match
    now_hour = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    om_block = {
        "hourly": {
            "time": [now_hour.strftime("%Y-%m-%dT%H:%M")],
            "wind_speed_10m": [10.0],
            "rain": [0.0],
            "showers": [0.0],
            "snowfall": [0.0],
        }
    }

    with requests_mock.Mocker() as m:
        m.get(
            "https://api.mapbox.com/directions/v5/mapbox/driving/-87.63,41.88;-104.99,39.74",
            json=directions_payload,
        )
        m.get(
            "https://api.open-meteo.com/v1/forecast",
            json=om_block,
        )
        resp = client.post(
            "/api/analyze",
            data={
                "origin": {"label": "Chicago, IL", "lat": 41.88, "lng": -87.63},
                "destination": {"label": "Denver, CO", "lat": 39.74, "lng": -104.99},
                "departure_time": dep.isoformat(),
                "load_lbs": 42000,
                "interval_miles": 10,  # would be 201 checkpoints without 120 cap
            },
            format="json",
        )

    assert resp.status_code == 200
    body = resp.json()
    cps = body["routes"][0]["checkpoints"]
    assert len(cps) <= 120
    assert cps[-1]["weather"]["available"] is False
    assert "Forecast unavailable" in cps[-1]["risk"]["reasons"]


@override_settings(MAPBOX_SECRET_TOKEN="sk.test-token", WEATHER_PROVIDER="mock")
def test_analyze_unroutable_locations_returns_clear_truck_route_error():
    client = APIClient()
    dep = (datetime.now(timezone.utc) + timedelta(hours=1)).replace(
        minute=0, second=0, microsecond=0
    )
    with requests_mock.Mocker() as m:
        m.get(
            "https://api.mapbox.com/directions/v5/mapbox/driving/-74.0,40.7;-0.1,51.5",
            status_code=422,
            json={"code": "NoRoute", "message": "No route found"},
        )
        resp = client.post(
            "/api/analyze",
            data={
                "origin": {"label": "New York, NY", "lat": 40.7, "lng": -74.0},
                "destination": {"label": "London, UK", "lat": 51.5, "lng": -0.1},
                "departure_time": dep.isoformat(),
                "load_lbs": 40000,
                "interval_miles": None,
            },
            format="json",
        )

    assert resp.status_code == 404
    body = resp.json()
    assert body["code"] == "no_route_found"
    assert "truck" in body["message"].lower()

