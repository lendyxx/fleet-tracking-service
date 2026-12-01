"""Интеграционный тест с Firestore-эмулятором. По умолчанию пропускается."""
import os
from uuid import uuid4

import pytest

from app.repositories.firebase_repository import FirebaseRepository

pytestmark = pytest.mark.skipif(
    not os.getenv("RUN_FIRESTORE_TESTS"),
    reason="нужен Firestore-эмулятор: RUN_FIRESTORE_TESTS=1",
)


def test_firestore_repository_crud():
    repo = FirebaseRepository(project_id=os.getenv("FIREBASE_PROJECT_ID", "fleet-tracking"))
    collection = "test_%s" % uuid4().hex[:8]
    doc_id = "item-1"

    repo.add(collection, doc_id, {"vehicle_id": "car-001", "speed_kmh": 40})
    assert repo.get(collection, doc_id)["speed_kmh"] == 40

    repo.update(collection, doc_id, {"speed_kmh": 55})
    assert repo.get(collection, doc_id)["speed_kmh"] == 55
    assert len(repo.list(collection)) == 1

    repo.db.collection(collection).document(doc_id).delete()
    assert repo.get(collection, doc_id) is None
