from fastapi.testclient import TestClient

from app.api.app import create_app
from app.api.deps import dev_verifier
from app.integration import onec
from app.repositories.in_memory import InMemoryRepository


def csv_file(tmp_path, text):
    path = tmp_path / "spravochnik.csv"
    path.write_text(text, encoding="utf-8-sig")
    return path


def test_import_creates_vehicles_and_journal(tmp_path):
    repo = InMemoryRepository()
    path = csv_file(tmp_path, "Код;Наименование;ГосНомер;Модель\ncar-001;ГАЗель;К123АА;ГАЗель\n")
    result = onec.import_vehicles(repo, path)
    assert result["created"] == 1 and result["updated"] == 0
    assert repo.get("vehicles", "car-001")["source"] == "1c"
    assert len(repo.list("integration_logs")) == 1


def test_reimport_updates_without_duplicates(tmp_path):
    repo = InMemoryRepository()
    path = csv_file(tmp_path, "Код;Наименование\ncar-001;ГАЗель\n")
    onec.import_vehicles(repo, path)
    path.write_text("Код;Наименование\ncar-001;ГАЗель обновлённая\n", encoding="utf-8-sig")
    result = onec.import_vehicles(repo, path)
    assert result["updated"] == 1 and result["created"] == 0
    assert len(repo.list("vehicles")) == 1


def test_import_reports_missing_columns(tmp_path):
    repo = InMemoryRepository()
    result = onec.import_vehicles(repo, csv_file(tmp_path, "Code;Name\ncar-001;ГАЗель\n"))
    assert result["errors"] and result["processed"] == 0


def test_export_summary_writes_csv_with_bom(tmp_path):
    repo = InMemoryRepository()
    repo.add("vehicles", "car-001", {"vehicle_id": "car-001", "name": "ГАЗель"})
    path = tmp_path / "svodka.csv"
    result = onec.export_summary(repo, path)
    text = path.read_text(encoding="utf-8-sig")
    assert result["rows"] == 1 and "ПробегКм" in text and "ГАЗель" in text
    assert repo.list("integration_logs")[0]["direction"] == "export"


def test_import_endpoint_uses_example_file():
    client = TestClient(create_app(InMemoryRepository(), verify_token=dev_verifier))
    response = client.post("/integration/import1c", json={}, headers={"X-Role": "admin"})
    assert response.status_code == 200 and response.json()["created"] == 2


def test_import_drivers_endpoint():
    client = TestClient(create_app(InMemoryRepository(), verify_token=dev_verifier))
    response = client.post("/integration/import1c", json={"kind": "drivers"},
                           headers={"X-Role": "admin"})
    assert response.status_code == 200 and response.json()["created"] == 2
