"""Проверка GPS-точки. Чистая функция: вход — данные, выход — причина отказа."""
from datetime import datetime, timedelta, timezone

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

    if lat is not None and not -90 <= lat <= 90:
        errors.append("Широта должна быть в диапазоне от -90 до 90")
    if lon is not None and not -180 <= lon <= 180:
        errors.append("Долгота должна быть в диапазоне от -180 до 180")
    if speed is not None:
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
