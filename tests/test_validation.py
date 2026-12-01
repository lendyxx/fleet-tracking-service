from app.validation import validate_gps_point


def valid_point():
    return {
        "vehicle_id": "car-001",
        "latitude": 55.75,
        "longitude": 37.61,
        "speed": 40,
        "timestamp": "2026-10-24T10:00:00Z",
    }


def test_valid_point():
    assert validate_gps_point(valid_point()) == (True, None)


def test_reject_invalid_latitude():
    point = valid_point()
    point["latitude"] = 100
    ok, reason = validate_gps_point(point)
    assert not ok
    assert "Широта" in reason


def test_reject_negative_speed():
    point = valid_point()
    point["speed"] = -1
    ok, reason = validate_gps_point(point)
    assert not ok
    assert "отрицательной" in reason
