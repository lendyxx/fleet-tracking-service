from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.api.app import create_app
from app.api.deps import dev_verifier
from app.repositories.in_memory import InMemoryRepository
from app.services.admin import InMemoryUserAdmin
from app.services.reports import forbidden_visits_report

ADMIN = {"X-Role": "admin"}
OPERATOR = {"X-Role": "operator"}
NOW = datetime.now(timezone.utc).isoformat()


def make_client():
    repo = InMemoryRepository()
    repo.add("vehicles", "car-001", {"vehicle_id": "car-001", "name": "ГАЗель"})
    repo.add("geozones", "z1", {
        "geozone_id": "z1", "name": "Зона", "type": "circle",
        "center": [55.75, 37.61], "radius_m": 3000,
        "speed_limit_kmh": 30, "forbidden": True,
    })
    users = InMemoryUserAdmin([
        {"uid": "u1", "email": "admin@test.local", "role": "admin"},
        {"uid": "u2", "email": "op@test.local", "role": "operator"},
    ])
    client = TestClient(create_app(repo, verify_token=dev_verifier, user_admin=users))
    return client, repo, users


def test_vehicle_update_and_delete():
    client, repo, _ = make_client()
    assert client.put("/vehicles/car-001", json={"name": "Новая"}, headers=ADMIN).status_code == 200
    assert repo.get("vehicles", "car-001")["name"] == "Новая"
    assert client.put("/vehicles/car-001", json={"name": "X"}, headers=OPERATOR).status_code == 403
    assert client.delete("/vehicles/car-001", headers=ADMIN).status_code == 204
    assert repo.list("vehicles") == []


def test_geozone_update_and_delete():
    client, repo, _ = make_client()
    body = {"type": "circle", "center": [55.75, 37.61], "radius_m": 5000,
            "speed_limit_kmh": 40, "forbidden": False}
    assert client.put("/geozones/z1", json=body, headers=ADMIN).status_code == 200
    assert repo.get("geozones", "z1")["radius_m"] == 5000
    assert client.delete("/geozones/z1", headers=ADMIN).status_code == 204
    assert repo.get("geozones", "z1") is None


def test_forbidden_geozone_visit_recorded():
    client, repo, _ = make_client()
    response = client.post("/gps/points", json={
        "vehicle_id": "car-001", "latitude": 55.75, "longitude": 37.61,
        "speed": 25, "timestamp": NOW,
    }, headers=OPERATOR)
    assert response.status_code == 201
    events = repo.list("geozone_events")
    assert events[0]["event"] == "forbidden_visit" and events[0]["forbidden"] is True
    assert len(forbidden_visits_report(repo)) == 1
    assert client.get("/reports/forbidden-visits", headers=OPERATOR).json() == forbidden_visits_report(repo)


def test_user_management_admin_only():
    client, _, users = make_client()
    assert client.get("/users", headers=OPERATOR).status_code == 403
    assert len(client.get("/users", headers=ADMIN).json()) == 2
    created = client.post("/users", json={"email": "new@test.local", "password": "p",
                                          "role": "operator"}, headers=ADMIN)
    assert created.status_code == 201
    uid = created.json()["uid"]
    assert client.put(f"/users/{uid}", json={"role": "admin"}, headers=ADMIN).json()["role"] == "admin"
    assert client.delete(f"/users/{uid}", headers=ADMIN).status_code == 204
    assert len(users.list()) == 2


def test_settings_can_be_changed():
    client, _, _ = make_client()
    assert client.get("/settings", headers=OPERATOR).json()["speed_limit_kmh"] == 60
    response = client.put("/settings", json={"speed_limit_kmh": 45}, headers=ADMIN)
    assert response.status_code == 200 and response.json()["speed_limit_kmh"] == 45
    assert client.get("/settings", headers=OPERATOR).json()["speed_limit_kmh"] == 45
