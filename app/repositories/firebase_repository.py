"""Единственное место, где импортируется Firebase Admin SDK."""
import os


class FirebaseRepository:
    def __init__(self, project_id=None, credentials_path=None, client=None):
        if client is None:
            from firebase_admin import credentials, firestore, initialize_app, _apps

            path = credentials_path or os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
            if not _apps:
                if os.getenv("FIRESTORE_EMULATOR_HOST") and not path:
                    from google.auth.credentials import AnonymousCredentials
                    cred = AnonymousCredentials()
                else:
                    cred = (credentials.Certificate(path) if path
                            else credentials.ApplicationDefault())
                options = {"projectId": project_id or os.getenv("FIREBASE_PROJECT_ID")}
                initialize_app(cred, options)
            client = firestore.client()
        self.db = client

    def add(self, collection, doc_id, data):
        self.db.collection(collection).document(doc_id).set(dict(data))

    def get(self, collection, doc_id):
        snap = self.db.collection(collection).document(doc_id).get()
        return snap.to_dict() if snap.exists else None

    def list(self, collection):
        return [doc.to_dict() for doc in self.db.collection(collection).stream()]

    def update(self, collection, doc_id, changes):
        self.db.collection(collection).document(doc_id).update(dict(changes))

    def delete(self, collection, doc_id):
        self.db.collection(collection).document(doc_id).delete()

    def query(self, collection, field, value):
        return [doc.to_dict() for doc in
                self.db.collection(collection).where(field, "==", value).stream()]
