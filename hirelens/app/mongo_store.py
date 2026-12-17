"""Document store for unstructured data (raw resume text, parsed JSON, audit events).

Uses MongoDB when MONGO_URI is set; otherwise writes JSON-lines files under instance/mongo_fallback so the
project runs on a laptop without a Mongo server.  The interface is identical either way.
"""
import json
import os
from datetime import datetime


class DocumentStore:
    def __init__(self):
        self._db = None
        self._dir = None

    def init_app(self, app):
        uri = app.config.get("MONGO_URI")
        if uri:
            try:
                from pymongo import MongoClient
                client = MongoClient(uri, serverSelectionTimeoutMS=1500)
                client.admin.command("ping")
                self._db = client.get_default_database(default="hirelens")
                app.logger.info("MongoDB connected")
                return
            except Exception as exc:  # pragma: no cover - depends on local Mongo
                app.logger.warning("MongoDB unavailable (%s); using JSON fallback", exc)
        self._dir = os.path.join(app.instance_path, "mongo_fallback")
        os.makedirs(self._dir, exist_ok=True)

    @property
    def backend(self):
        return "mongodb" if self._db is not None else "json-files"

    def insert(self, collection, doc):
        doc = {**doc, "ts": datetime.utcnow().isoformat(timespec="seconds")}
        if self._db is not None:
            self._db[collection].insert_one(dict(doc))
        elif self._dir:
            with open(os.path.join(self._dir, f"{collection}.jsonl"), "a", encoding="utf-8") as fh:
                fh.write(json.dumps(doc, default=str) + "\n")

    def recent(self, collection, limit=20):
        if self._db is not None:
            return list(self._db[collection].find({}, {"_id": 0}).sort("ts", -1).limit(limit))
        path = os.path.join(self._dir or "", f"{collection}.jsonl")
        if not os.path.exists(path):
            return []
        with open(path, encoding="utf-8") as fh:
            rows = [json.loads(line) for line in fh if line.strip()]
        return rows[-limit:][::-1]


store = DocumentStore()
