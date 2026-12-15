from django.test import Client


def test_health_endpoint():
    client = Client()
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "truck-weather-router"
    assert "weather_provider" in data
