"""Проверка GPS-точки и геозон. Чистые функции без обращения к БД."""
from datetime import datetime, timedelta, timezone
import math

from app.settings import Settings

REQUIRED = ("vehicle_id", "latitude", "longitude", "speed", "timestamp")


def parse_timestamp(value):
    """Приводит строку или datetime к UTC с поясом."""
    if isinstance(value, datetime):
        ts = value
    elif isinstance(value, str) and value.strip():
        try:
            ts = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    else:
        return None
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc)


def validate_gps_point(point, settings=None, now=None, vehicle_ids=None):
    """Возвращает (True, None) или (False, 'причина отказа')."""
    settings = settings or Settings()
    errors = []

    missing = [key for key in REQUIRED if point.get(key) in (None, "")]
    if missing:
        errors.append("Не хватает полей: %s" % ", ".join(missing))

    try:
        lat = float(point["latitude"])
        lon = float(point["longitude"])
        speed = float(point["speed"])
    except (KeyError, TypeError, ValueError):
        errors.append("Координаты и скорость должны быть числами")
        lat = lon = speed = None

    for value, name in ((lat, "Координаты"), (lon, "Координаты"), (speed, "Скорость")):
        if value is not None and not math.isfinite(value):
            errors.append("%s должны быть конечными числами (не nan/inf)" % name)

    if lat is not None and math.isfinite(lat) and not -90 <= lat <= 90:
        errors.append("Широта должна быть в диапазоне от -90 до 90")
    if lon is not None and math.isfinite(lon) and not -180 <= lon <= 180:
        errors.append("Долгота должна быть в диапазоне от -180 до 180")
    if speed is not None and math.isfinite(speed):
        if speed < 0:
            errors.append("Скорость не может быть отрицательной")
        if speed > settings.max_plausible_speed_kmh:
            errors.append("Скорость выше допустимой: %s км/ч" % speed)

    ts = parse_timestamp(point.get("timestamp"))
    if ts is None:
        errors.append("Некорректная временная метка")
    else:
        now = now or datetime.now(timezone.utc)
        if now.tzinfo is None:
            now = now.replace(tzinfo=timezone.utc)
        if ts > now + timedelta(minutes=settings.max_future_timestamp_minutes):
            errors.append("Временная метка из будущего")

    if vehicle_ids is not None and point.get("vehicle_id") not in vehicle_ids:
        errors.append("Неизвестное транспортное средство: %s" % point.get("vehicle_id"))

    if errors:
        return False, "; ".join(errors)
    return True, None


def _valid_pair(value):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        return False
    try:
        lat, lon = float(value[0]), float(value[1])
    except (TypeError, ValueError):
        return False
    return math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180


def validate_geozone(body):
    """Проверка геозоны до сохранения. Возвращает (True, None) или (False, причина)."""
    errors = []
    if body.get("type") not in ("circle", "polygon"):
        errors.append("Тип геозоны должен быть circle или polygon")
    if body.get("type") == "circle":
        if not _valid_pair(body.get("center")):
            errors.append("Некорректный центр круга: нужны широта и долгота")
        try:
            radius = float(body.get("radius_m", 0))
            if not math.isfinite(radius) or radius <= 0:
                errors.append("Радиус должен быть положительным числом")
        except (TypeError, ValueError):
            errors.append("Радиус должен быть числом")
    if body.get("type") == "polygon":
        vertices = body.get("vertices")
        if not isinstance(vertices, (list, tuple)) or len(vertices) < 3:
            errors.append("Полигон должен содержать не менее трёх вершин")
        elif not all(_valid_pair(v) for v in vertices):
            errors.append("Некорректные координаты вершин полигона")
    limit = body.get("speed_limit_kmh")
    if limit not in (None, ""):
        try:
            if not math.isfinite(float(limit)) or float(limit) <= 0:
                errors.append("Лимит скорости должен быть положительным числом")
        except (TypeError, ValueError):
            errors.append("Лимит скорости должен быть числом")
    if errors:
        return False, "; ".join(errors)
    return True, None
