"""Репозиторий в памяти: тесты и запуск без Firebase."""
from copy import deepcopy


class InMemoryRepository:
    def __init__(self, seed=None):
        self.data = deepcopy(seed or {})

    def add(self, collection, doc_id, data):
        self.data.setdefault(collection, {})[doc_id] = deepcopy(dict(data))

    def get(self, collection, doc_id):
        item = self.data.get(collection, {}).get(doc_id)
        return deepcopy(item) if item is not None else None

    def list(self, collection):
        return deepcopy(list(self.data.get(collection, {}).values()))

    def update(self, collection, doc_id, changes):
        item = self.data.setdefault(collection, {}).get(doc_id)
        if item is None:
            raise KeyError("%s/%s" % (collection, doc_id))
        item.update(deepcopy(changes))

    def delete(self, collection, doc_id):
        self.data.get(collection, {}).pop(doc_id, None)

    def query(self, collection, field, value):
        return [deepcopy(item) for item in self.data.get(collection, {}).values()
                if item.get(field) == value]
