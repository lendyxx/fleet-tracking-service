from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.api.app import create_app
from app.api.deps import dev_verifier
from app.repositories.in_memory import InMemoryRepository
from app.services import reports

BASE = datetime(2026, 11, 30, 10, 0, tzinfo=timezone.utc)


def repo_with_data():
    repo = InMemoryRepository()
    repo.add("vehicles", "car-001", {"vehicle_id": "car-001"})
    repo.add("vehicles", "car-002", {"vehicle_id": "car-002"})
    for key, vehicle, minute, lon in (
        ("p1", "car-001", 0, 37.61), ("p2", "car-001", 2, 37.62),
        ("p3", "car-002", 0, 37.61),
    ):
        repo.add("gps_points", key, {
            "vehicle_id": vehicle, "latitude": 55.75, "longitude": lon,
            "speed_kmh": 40, "timestamp": (BASE + timedelta(minutes=minute)).isoformat(),
            "source": "device",
        })
    repo.add("speed_violations", "v1", {
        "vehicle_id": "car-001", "actual_kmh": 80, "allowed_kmh": 60,
        "timestamp": BASE.isoformat(), "geozone_id": "z1",
    })
    repo.add("idle_events", "i1", {
        "vehicle_id": "car-001", "start_time": BASE.isoformat(),
        "duration_minutes": 12, "latitude": 55.75, "longitude": 37.61,
    })
    repo.add("geozone_events", "g1", {
        "vehicle_id": "car-001", "geozone_id": "z1", "event": "enter",
        "timestamp": BASE.isoformat(), "duration_minutes": 0,
    })
    repo.add("trips", "t1", {
        "vehicle_id": "car-001", "start_time": BASE.isoformat(),
        "paid_waiting_minutes": 13, "paid_waiting_cost_rub": 130,
    })
    repo.add("rejected_gps_points", "r1", {"reason": "Широта"})
    return repo


def test_mileage_report_groups_by_vehicle():
    rows = reports.mileage_report(repo_with_data())
    assert [row["vehicle_id"] for row in rows] == ["car-001", "car-002"]
    assert rows[0]["mileage_km"] > 0
    assert rows[1]["mileage_km"] == 0


def test_violations_filter_by_geozone_and_vehicle():
    repo = repo_with_data()
    assert len(reports.speed_violations_report(repo, geozone_id="z1")) == 1
    assert reports.speed_violations_report(repo, vehicle_id="car-002") == []


def test_period_filter_excludes_later_points():
    repo = repo_with_data()
    rows = reports.idle_report(repo, start=BASE + timedelta(minutes=5))
    assert rows == []


def test_fleet_summary_counts_all_collections():
    summary = reports.fleet_summary(repo_with_data())[0]
    assert summary["vehicles"] == 2
    assert summary["gps_points"] == 3
    assert summary["speed_violations"] == 1
    assert summary["rejected_points"] == 1


def test_paid_waiting_report():
    rows = reports.paid_waiting_report(repo_with_data())
    assert len(rows) == 1 and rows[0]["paid_waiting_cost_rub"] == 130


def test_csv_export_endpoint():
    client = TestClient(create_app(repo_with_data(), verify_token=dev_verifier))
    response = client.get("/reports/export?report=speed-violations", headers={"X-Role": "operator"})
    assert response.status_code == 200
    assert "actual_kmh" in response.text and ";80;" in response.text
    assert response.headers["content-type"].startswith("text/csv")
