"""Mongo-shaped database abstraction.

Two backends implement the same tiny slice of the pymongo Collection API
(find_one, find, insert_one, insert_many, update_one, delete_many,
count_documents):

- LocalCollection: backed by TinyDB, stored in data/local_db.json. Zero
  setup, runs entirely on this machine, nothing to install or configure.
  This is the default.
- MongoCollectionWrapper: a thin pass-through to a real pymongo Collection,
  used automatically once MONGODB_URI is set in .env.

Nothing above this layer (tools, agent, evaluators, benchmark runner) needs
to know or care which backend is active. Swapping to Atlas later is a
one-line .env change, not a code change.
"""
from __future__ import annotations

from typing import Any, Optional

from app.config import settings

COLLECTION_NAMES = [
    "customers",
    "transactions",
    "policies",
    "benchmark_cases",
    "benchmark_runs",
    "agent_executions",
    "tool_calls",
    "evaluations",
]


def _matches(doc: dict, query: dict) -> bool:
    """Minimal equality-based query matcher — sufficient for the exact-id
    lookups this app performs (get_transaction, get_customer, etc.)."""
    for key, expected in (query or {}).items():
        actual = doc.get(key)
        if isinstance(expected, dict) and "$in" in expected:
            if actual not in expected["$in"]:
                return False
        elif actual != expected:
            return False
    return True


class LocalCollection:
    """TinyDB-backed collection with a pymongo-like interface."""

    def __init__(self, table):
        self._table = table

    def find_one(self, query: Optional[dict] = None) -> Optional[dict]:
        query = query or {}
        for doc in self._table.all():
            if _matches(doc, query):
                return dict(doc)
        return None

    def find(self, query: Optional[dict] = None) -> list[dict]:
        query = query or {}
        return [dict(doc) for doc in self._table.all() if _matches(doc, query)]

    def insert_one(self, doc: dict) -> None:
        self._table.insert(dict(doc))

    def insert_many(self, docs: list[dict]) -> None:
        self._table.insert_multiple([dict(d) for d in docs])

    def update_one(self, query: dict, update: dict) -> None:
        from tinydb import Query as _Q  # local import keeps tinydb optional at module load

        fields = update.get("$set", update)
        matched = self.find_one(query)
        if matched is None:
            return
        cond = None
        for k, v in query.items():
            c = _Q()[k] == v
            cond = c if cond is None else (cond & c)
        self._table.update(fields, cond)

    def delete_many(self, query: Optional[dict] = None) -> None:
        query = query or {}
        if not query:
            self._table.truncate()
            return
        to_remove = [doc.doc_id for doc in self._table.all() if _matches(doc, query)]
        if to_remove:
            self._table.remove(doc_ids=to_remove)

    def count_documents(self, query: Optional[dict] = None) -> int:
        return len(self.find(query))


class MongoCollectionWrapper:
    """Pass-through wrapper so the call signature matches LocalCollection
    exactly (pymongo already implements all of these natively)."""

    def __init__(self, collection):
        self._c = collection

    def find_one(self, query: Optional[dict] = None) -> Optional[dict]:
        doc = self._c.find_one(query or {})
        if doc is not None:
            doc.pop("_id", None)
        return doc

    def find(self, query: Optional[dict] = None) -> list[dict]:
        docs = list(self._c.find(query or {}))
        for d in docs:
            d.pop("_id", None)
        return docs

    def insert_one(self, doc: dict) -> None:
        self._c.insert_one(dict(doc))

    def insert_many(self, docs: list[dict]) -> None:
        if docs:
            self._c.insert_many([dict(d) for d in docs])

    def update_one(self, query: dict, update: dict) -> None:
        payload = update if "$set" in update else {"$set": update}
        self._c.update_one(query, payload)

    def delete_many(self, query: Optional[dict] = None) -> None:
        self._c.delete_many(query or {})

    def count_documents(self, query: Optional[dict] = None) -> int:
        return self._c.count_documents(query or {})


class Database:
    def __init__(self):
        self._backend = "mongo" if settings.using_cloud_db() else "local"
        if self._backend == "mongo":
            from pymongo import MongoClient

            client = MongoClient(settings.MONGODB_URI)
            self._db = client[settings.DATABASE_NAME]
            for name in COLLECTION_NAMES:
                setattr(self, name, MongoCollectionWrapper(self._db[name]))
        else:
            from tinydb import TinyDB

            settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
            self._db = TinyDB(settings.LOCAL_DB_PATH)
            for name in COLLECTION_NAMES:
                setattr(self, name, LocalCollection(self._db.table(name)))

    @property
    def backend(self) -> str:
        return self._backend


_db_singleton: Optional[Database] = None


def get_db() -> Database:
    global _db_singleton
    if _db_singleton is None:
        _db_singleton = Database()
    return _db_singleton
