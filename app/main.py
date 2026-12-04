"""Точка сборки: соединения создаются здесь и передаются в фабрику."""
import logging
import os

from dotenv import load_dotenv

from app.api.app import create_app
from app.api.deps import dev_verifier, firebase_verifier
from app.repositories.in_memory import InMemoryRepository
from app.settings import Settings

log = logging.getLogger(__name__)
load_dotenv()


def build_repository():
    if os.getenv("FIRESTORE_EMULATOR_HOST") or os.getenv("GOOGLE_APPLICATION_CREDENTIALS"):
        from app.repositories.firebase_repository import FirebaseRepository
        return FirebaseRepository(project_id=os.getenv("FIREBASE_PROJECT_ID"))
    log.warning("Firebase не настроен — используется репозиторий в памяти")
    return InMemoryRepository()


def build_verifier():
    if os.getenv("GOOGLE_APPLICATION_CREDENTIALS"):
        return firebase_verifier
    log.warning("Firebase Auth недоступен — включена локальная авторизация через X-Role")
    return dev_verifier


def build_user_admin():
    if os.getenv("GOOGLE_APPLICATION_CREDENTIALS"):
        from app.services.admin import FirebaseUserAdmin
        return FirebaseUserAdmin()
    return None


app = create_app(build_repository(), Settings.from_env(), build_verifier(), build_user_admin())
