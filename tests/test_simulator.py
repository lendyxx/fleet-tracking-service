from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.api.app import create_app
from app.api.deps import dev_verifier
from app.repositories.in_memory import InMemoryRepository
from app.simulator import generate, send

START = datetime.now(timezone.utc) - timedelta(hours=1)


def test_generate_is_deterministic_with_seed():
    a = generate(count=30, seed=42, start=START)
    b = generate(count=30, seed=42, start=START)
    assert a == b
    assert len(a) == 30


def test_generate_contains_bad_points_and_idle_gap():
    points = generate(count=30, seed=42, start=START, interval_seconds=2)
    assert points[5]["latitude"] == 100.0
    assert points[10]["speed"] == -1
    assert points[20]["vehicle_id"] == "sim-unknown"
    assert all(p["source"] == "simulator" for p in points)
    stamps = [datetime.fromisoformat(p["timestamp"]) for p in points]
    assert (stamps[10] - stamps[9]).total_seconds() > 700


def test_send_uses_rest_api_and_reports_rejections():
    repo = InMemoryRepository()
    client = TestClient(create_app(repo, verify_token=dev_verifier))
    points = generate(count=30, seed=42, start=START)

    result = send("http://testserver", points, client=client)

    assert result["sent"] == 30
    assert result["accepted"] == 26
    assert len(result["rejected"]) == 4
    reasons = " ".join(item["reason"] for item in result["rejected"])
    assert "Широта" in reasons and "отрицательной" in reasons
    assert "будущего" in reasons and "Неизвестное" in reasons
    assert len(repo.list("gps_points")) == 26
    assert repo.list("gps_points")[0]["source"] == "simulator"
