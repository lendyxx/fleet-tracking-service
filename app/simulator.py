"""Генератор тестовых GPS-точек и отправка их через тот же REST API."""
import argparse
from datetime import datetime, timedelta, timezone
import random

import httpx

SOURCE = "simulator"
VEHICLE_ID = "sim-001"
UNKNOWN_VEHICLE_ID = "sim-unknown"


def generate(count=50, seed=42, start=None, interval_seconds=2, vehicle_id=VEHICLE_ID):
    """Корректные точки + нарушение скорости + простой + 4 заведомо плохих."""
    rnd = random.Random(seed)
    now = start or datetime.now(timezone.utc)
    lat, lon = 55.7510, 37.6180
    points = []
    stop_index = max(2, count // 3)
    violation_index = max(3, count // 2)

    moment = now
    for i in range(count):
        moment += timedelta(minutes=12) if i == stop_index else timedelta(seconds=interval_seconds)
        speed = 2.0 if stop_index <= i < stop_index + 3 else 40 + rnd.uniform(-5, 5)
        if i == violation_index:
            speed = 85.0
        lat += 0.00015
        lon += 0.00025
        points.append({
            "vehicle_id": vehicle_id,
            "latitude": round(lat, 6),
            "longitude": round(lon, 6),
            "speed": round(speed, 2),
            "timestamp": moment.isoformat(),
            "source": SOURCE,
        })

    # Намеренно некорректные точки:should быть отклонены API с причиной.
    points[5]["latitude"] = 100.0
    points[10]["speed"] = -1
    points[15]["timestamp"] = (now + timedelta(days=1)).isoformat()
    points[20]["vehicle_id"] = UNKNOWN_VEHICLE_ID
    return points


def send(base_url, points, role="admin", client=None, timeout=5.0, token=None):
    """Отправляет точки через REST API. Возвращает статистику приёма."""
    owned = client or httpx.Client(base_url=base_url.rstrip("/"), timeout=timeout)
    headers = {"Authorization": "Bearer " + token} if token else {"X-Role": role}
    stats = {"sent": 0, "accepted": 0, "rejected": [], "errors": []}

    known_ids = {p["vehicle_id"] for p in points} - {UNKNOWN_VEHICLE_ID}
    for vehicle_id in sorted(known_ids):
        response = owned.post("/vehicles", json={"vehicle_id": vehicle_id}, headers=headers)
        if response.status_code >= 500:
            raise RuntimeError("API недоступен: %s" % response.status_code)

    for point in points:
        stats["sent"] += 1
        try:
            response = owned.post("/gps/points", json=point, headers=headers)
        except httpx.HTTPError as error:
            stats["errors"].append(str(error))
            continue
        if response.status_code == 201:
            stats["accepted"] += 1
        elif response.status_code == 422:
            stats["rejected"].append({"point": point, "reason": response.json().get("detail")})
        elif response.status_code >= 500:
            raise RuntimeError("API недоступен: %s" % response.status_code)
        else:
            stats["errors"].append("HTTP %s" % response.status_code)

    if client is None:
        owned.close()
    return stats


def main():
    parser = argparse.ArgumentParser(description="GPS-симулятор автопарка")
    parser.add_argument("--api", default="http://localhost:8000")
    parser.add_argument("--count", type=int, default=50)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--role", default="admin", choices=("admin", "operator"))
    parser.add_argument("--email")
    parser.add_argument("--password")
    args = parser.parse_args()

    token = None
    if args.email and args.password:
        with httpx.Client(base_url=args.api, timeout=5.0) as auth_client:
            response = auth_client.post("/auth/login", json={
                "email": args.email, "password": args.password})
            response.raise_for_status()
            token = response.json()["id_token"]

    start = datetime.now(timezone.utc) - timedelta(minutes=30)
    points = generate(count=args.count, seed=args.seed, start=start)
    result = send(args.api, points, role=args.role, token=token)
    print("отправлено: %(sent)d, принято: %(accepted)d, отклонено: %(rejected)d"
          % {"sent": result["sent"], "accepted": result["accepted"],
             "rejected": len(result["rejected"])})
    for item in result["rejected"]:
        print("  отказ:", item["reason"])


if __name__ == "__main__":
    main()
