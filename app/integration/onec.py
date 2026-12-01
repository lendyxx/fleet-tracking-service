"""Импорт справочника из 1С и выгрузка сводки. Только файлы, без запросов в 1С."""
import csv
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.services import reports

DELIMITER = ";"
ENCODING = "utf-8-sig"
# Формат взят из методички 6 (Код;Наименование;...) как образец.
# До реальной выгрузки из 1С он считается демонстрационным, см. docs/decisions.md.
REQUIRED_COLUMNS = ("Код", "Наименование")


def _journal(repo, direction, file_name, stats, errors, started):
    repo.add("integration_logs", uuid4().hex, {
        "direction": direction,
        "file_name": file_name,
        "processed": stats["processed"],
        "created": stats["created"],
        "updated": stats["updated"],
        "errors": errors,
        "started_at": started.isoformat(),
        "finished_at": datetime.now(timezone.utc).isoformat(),
    })


def import_vehicles(repo, path):
    """Идемпотентная загрузка справочника автомобилей по колонке «Код»."""
    path = Path(path)
    started = datetime.now(timezone.utc)
    stats = {"processed": 0, "created": 0, "updated": 0}
    errors = []

    with path.open(newline="", encoding=ENCODING) as handle:
        reader = csv.DictReader(handle, delimiter=DELIMITER)
        missing = [c for c in REQUIRED_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            errors.append("Нет колонок: %s" % ", ".join(missing))
        else:
            for row in reader:
                stats["processed"] += 1
                code = (row.get("Код") or "").strip()
                if not code:
                    errors.append("Пустой код в строке %s" % stats["processed"])
                    continue
                exists = repo.get("vehicles", code) is not None
                repo.add("vehicles", code, {
                    "vehicle_id": code,
                    "code": code,
                    "name": (row.get("Наименование") or "").strip(),
                    "plate": (row.get("ГосНомер") or "").strip(),
                    "model": (row.get("Модель") or "").strip(),
                    "source": "1c",
                })
                stats["updated" if exists else "created"] += 1

    _journal(repo, "import", path.name, stats, errors, started)
    return {**stats, "errors": errors}


def export_summary(repo, path):
    """Выгрузка сводки в CSV для 1С. Сервис не изменяет базу 1С."""
    path = Path(path)
    started = datetime.now(timezone.utc)
    vehicles = {v["vehicle_id"]: v for v in repo.list("vehicles")}
    mileage = {r["vehicle_id"]: r["mileage_km"]
               for r in reports.mileage_report(repo)}
    violations = {}
    for row in reports.speed_violations_report(repo):
        violations[row["vehicle_id"]] = violations.get(row["vehicle_id"], 0) + 1
    idle = {}
    for row in reports.idle_report(repo):
        idle[row["vehicle_id"]] = idle.get(row["vehicle_id"], 0) + 1

    stats = {"processed": 0, "created": 0, "updated": 0}
    with path.open("w", newline="", encoding=ENCODING) as handle:
        writer = csv.writer(handle, delimiter=DELIMITER, lineterminator="\n")
        writer.writerow(["Код", "Наименование", "ПробегКм", "Нарушения", "Простои"])
        for code, vehicle in sorted(vehicles.items()):
            writer.writerow([
                code, vehicle.get("name", ""), mileage.get(code, 0),
                violations.get(code, 0), idle.get(code, 0),
            ])
            stats["processed"] += 1

    _journal(repo, "export", path.name, stats, [], started)
    return {"file": str(path), "rows": stats["processed"]}
