from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.api.app import create_app
from app.api.deps import dev_verifier
from app.repositories.in_memory import InMemoryRepository
from app.services import trips
from app.settings import Settings

ADMIN = {"X-Role": "admin"}
OPERATOR = {"X-Role": "operator"}


def seeded_repo():
    repo = InMemoryRepository()
    repo.add("vehicles", "car-001", {"vehicle_id": "car-001", "plate": "К123АА"})
    repo.add("geozones", "zone-1", {
        "geozone_id": "zone-1",
        "name": "Центр",
        "type": "circle",
        "center": [55.75, 37.61],
        "radius_m": 5000,
        "speed_limit_kmh": 30,
        "forbidden": False,
    })
    return repo


def gps_body(speed=20, timestamp=None):
    return {
        "vehicle_id": "car-001",
        "latitude": 55.75,
        "longitude": 37.61,
        "speed": speed,
        "timestamp": timestamp or datetime.now(timezone.utc).isoformat(),
    }


def test_health_is_public():
    client = TestClient(create_app(seeded_repo(), verify_token=dev_verifier))
    assert client.get("/health").json()["status"] == "ok"


def test_authorization_required():
    client = TestClient(create_app(seeded_repo(), verify_token=dev_verifier))
    assert client.get("/vehicles").status_code == 401


def test_operator_cannot_create_vehicle():
    client = TestClient(create_app(seeded_repo(), verify_token=dev_verifier))
    response = client.post("/vehicles", json={"vehicle_id": "car-002"}, headers=OPERATOR)
    assert response.status_code == 403


def test_admin_creates_vehicle():
    client = TestClient(create_app(seeded_repo(), verify_token=dev_verifier))
    response = client.post("/vehicles", json={"vehicle_id": "car-002"}, headers=ADMIN)
    assert response.status_code == 201 and response.json()["vehicle_id"] == "car-002"


def test_accepts_gps_and_records_zone():
    client = TestClient(create_app(seeded_repo(), verify_token=dev_verifier))
    response = client.post("/gps/points", json=gps_body(), headers=OPERATOR)
    assert response.status_code == 201
    assert response.json()["geozone_id"] == "zone-1"
    assert not response.json()["speed_violation"]


def test_rejects_invalid_point_with_reason():
    repo = seeded_repo()
    client = TestClient(create_app(repo, verify_token=dev_verifier))
    body = gps_body()
    body["latitude"] = 95
    response = client.post("/gps/points", json=body, headers=OPERATOR)
    assert response.status_code == 422 and "Широта" in response.json()["detail"]
    assert len(repo.list("rejected_gps_points")) == 1
    assert repo.list("gps_points") == []


def test_zone_speed_limit_creates_violation():
    client = TestClient(create_app(seeded_repo(), verify_token=dev_verifier))
    response = client.post("/gps/points", json=gps_body(speed=45), headers=OPERATOR)
    assert response.status_code == 201 and response.json()["speed_violation"]
    assert len(client.get("/geozones", headers=OPERATOR).json()) == 1


def test_trip_lifecycle_with_paid_waiting():
    repo = seeded_repo()
    settings = Settings()
    base = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)
    trip_id = trips.start_trip(repo, "car-001", "dev", now=base)
    trips.arrive(repo, trip_id, now=base + timedelta(minutes=10))
    result = trips.finish_trip(repo, settings, trip_id, now=base + timedelta(minutes=22, seconds=30))
    assert result["status"] == "finished"
    assert result["paid_waiting_minutes"] == 13
    assert result["paid_waiting_cost_rub"] == 130


def test_gps_history_endpoint():
    client = TestClient(create_app(seeded_repo(), verify_token=dev_verifier))
    client.post("/gps/points", json=gps_body(), headers=OPERATOR)
    response = client.get("/gps/points?vehicle_id=car-001", headers=OPERATOR)
    assert response.status_code == 200 and len(response.json()) == 1


def test_mileage_report_filters_by_vehicle():
    repo = seeded_repo()
    client = TestClient(create_app(repo, verify_token=dev_verifier))
    client.post("/gps/points", json=gps_body(), headers=OPERATOR)
    response = client.get("/reports/mileage?vehicle_id=car-001", headers=OPERATOR)
    assert response.status_code == 200
    assert response.json()[0]["vehicle_id"] == "car-001"
