from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.api.app import create_app
from app.api.deps import dev_verifier
from app.repositories.in_memory import InMemoryRepository
from app.services import reports
from app.validation import validate_gps_point

ADMIN = {"X-Role": "admin"}
OPERATOR = {"X-Role": "operator"}
NOW = datetime.now(timezone.utc) - timedelta(hours=1)
BASE = datetime(2026, 11, 15, 10, 0, tzinfo=timezone.utc)


def body(vehicle='car-001', speed=40):
    return {"vehicle_id": vehicle, "latitude": 55.75, "longitude": 37.61,
            "speed": speed, "timestamp": NOW.isoformat()}


def client_with_cars():
    repo = InMemoryRepository()
    repo.add("vehicles", "car-001", {"vehicle_id": "car-001"})
    repo.add("vehicles", "car-002", {"vehicle_id": "car-002"})
    return TestClient(create_app(repo, verify_token=dev_verifier)), repo


def test_nan_speed_and_coordinates_rejected():
    for field in ('speed', 'latitude', 'longitude'):
        point = body()
        point[field] = float('nan')
        ok, reason = validate_gps_point(point, now=NOW)
        assert not ok and 'nan' in reason.lower()


def test_inf_speed_rejected():
    point = body(speed=float('inf'))
    ok, reason = validate_gps_point(point, now=NOW)
    assert not ok and 'inf' in reason.lower()


def test_invalid_geozone_rejected_by_api():
    client, repo = client_with_cars()
    bad = {"geozone_id": "z1", "name": "Плохая", "type": "circle",
           "center": [100, 500], "radius_m": 1000}
    response = client.post("/geozones", json=bad, headers=ADMIN)
    assert response.status_code == 422
    assert repo.list("geozones") == []


def test_valid_geozone_saved_and_points_not_broken():
    client, repo = client_with_cars()
    good = {"geozone_id": "z1", "name": "Хорошая", "type": "circle",
            "center": [55.75, 37.61], "radius_m": 1000, "speed_limit_kmh": 60}
    assert client.post("/geozones", json=good, headers=ADMIN).status_code == 201
    assert client.post("/gps/points", json=body(), headers=OPERATOR).status_code == 201


def test_cannot_start_trip_for_unknown_vehicle():
    client, repo = client_with_cars()
    response = client.post("/trips/start", json={"vehicle_id": "no-such-car"}, headers=ADMIN)
    assert response.status_code == 422
    assert repo.list("trips") == []


def test_mileage_two_stationary_cars_is_zero():
    repo = InMemoryRepository()
    for vehicle in ('car-001', 'car-002'):
        for minute in range(3):
            repo.add("gps_points", "%s-%s" % (vehicle, minute), {
                "vehicle_id": vehicle, "latitude": 55.75, "longitude": 37.61,
                "speed_kmh": 0, "timestamp": (BASE + timedelta(minutes=minute)).isoformat(),
            })
    rows = reports.mileage_report(repo)
    assert len(rows) == 2
    assert all(row["mileage_km"] == 0 for row in rows)
    assert sum(row["mileage_km"] for row in rows) == 0


def test_mileage_does_not_mix_two_moving_cars():
    repo = InMemoryRepository()
    for vehicle, lon in (('car-001', 37.61), ('car-002', 38.61)):
        for minute, delta in ((0, 0), (1, 0.01)):
            repo.add("gps_points", "%s-%s" % (vehicle, minute), {
                "vehicle_id": vehicle, "latitude": 55.75, "longitude": lon + delta,
                "speed_kmh": 30, "timestamp": (BASE + timedelta(minutes=minute)).isoformat(),
            })
    rows = {row["vehicle_id"]: row["mileage_km"] for row in reports.mileage_report(repo)}
    assert rows['car-001'] == rows['car-002']
    assert rows['car-001'] < 1  # переход между машинами не учитывается


def test_idle_from_points_outside_trip():
    repo = InMemoryRepository()
    for minute in range(12):
        repo.add("gps_points", "p%s" % minute, {
            "vehicle_id": "car-001", "latitude": 55.75, "longitude": 37.61,
            "speed_kmh": 0, "timestamp": (BASE + timedelta(minutes=minute)).isoformat(),
        })
    rows = reports.idle_report(repo)
    assert len(rows) == 1 and rows[0]["duration_minutes"] == 11
    assert all("trip_id" not in row for row in rows)


def test_repository_query_filters_without_full_scan():
    repo = InMemoryRepository()
    repo.add("gps_points", "p1", {"vehicle_id": "car-001", "trip_id": "t1"})
    repo.add("gps_points", "p2", {"vehicle_id": "car-002", "trip_id": "t2"})
    assert [p["vehicle_id"] for p in repo.query("gps_points", "trip_id", "t1")] == ["car-001"]


def test_summary_mileage_matches_mileage_report():
    repo = InMemoryRepository()
    for vehicle, lon in (('car-001', 37.61), ('car-002', 38.61)):
        for minute in range(3):
            repo.add("gps_points", "%s-%s" % (vehicle, minute), {
                "vehicle_id": vehicle, "latitude": 55.75, "longitude": lon,
                "speed_kmh": 0, "timestamp": (BASE + timedelta(minutes=minute)).isoformat(),
            })
    summary = reports.fleet_summary(repo)[0]
    expected = round(sum(row["mileage_km"] for row in reports.mileage_report(repo)), 3)
    assert summary["mileage_km"] == expected == 0


def test_summary_idle_matches_idle_report():
    repo = InMemoryRepository()
    for minute in range(12):
        repo.add("gps_points", "p%s" % minute, {
            "vehicle_id": "car-001", "latitude": 55.75, "longitude": 37.61,
            "speed_kmh": 0, "timestamp": (BASE + timedelta(minutes=minute)).isoformat(),
        })
    summary = reports.fleet_summary(repo)[0]
    assert summary["idle_events"] == len(reports.idle_report(repo)) == 1


def test_geozone_with_text_speed_limit_rejected():
    client, repo = client_with_cars()
    bad = {"geozone_id": "z1", "name": "Плохой лимит", "type": "circle",
           "center": [55.75, 37.61], "radius_m": 1000, "speed_limit_kmh": "fast"}
    response = client.post("/geozones", json=bad, headers=ADMIN)
    assert response.status_code == 422
    assert "скорост" in response.json()["detail"].lower()
    assert repo.list("geozones") == []
