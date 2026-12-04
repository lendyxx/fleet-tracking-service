"""Управление пользователями: тонкий слой над Firebase Auth."""
from typing import Protocol


class UserAdmin(Protocol):
    def list(self) -> list[dict]: ...
    def create(self, email: str, password: str, role: str) -> dict: ...
    def set_role(self, uid: str, role: str) -> dict: ...
    def delete(self, uid: str) -> None: ...


class InMemoryUserAdmin:
    def __init__(self, seed=None):
        self.users = {u["uid"]: dict(u) for u in (seed or [])}

    def list(self):
        return list(self.users.values())

    def create(self, email, password, role):
        from uuid import uuid4
        uid = uuid4().hex
        self.users[uid] = {"uid": uid, "email": email, "role": role}
        return self.users[uid]

    def set_role(self, uid, role):
        if uid not in self.users:
            raise KeyError(uid)
        self.users[uid]["role"] = role
        return self.users[uid]

    def delete(self, uid):
        self.users.pop(uid, None)


class FirebaseUserAdmin:
    def _auth(self):
        from firebase_admin import auth
        return auth

    def list(self):
        auth = self._auth()
        return [{
            "uid": u.uid,
            "email": u.email,
            "role": (u.custom_claims or {}).get("role", "operator"),
        } for u in auth.list_users().iterate_all()]

    def create(self, email, password, role):
        auth = self._auth()
        user = auth.create_user(email=email, password=password)
        auth.set_custom_user_claims(user.uid, {"role": role})
        return {"uid": user.uid, "email": email, "role": role}

    def set_role(self, uid, role):
        auth = self._auth()
        auth.set_custom_user_claims(uid, {"role": role})
        user = auth.get_user(uid)
        return {"uid": uid, "email": user.email, "role": role}

    def delete(self, uid):
        self._auth().delete_user(uid)
