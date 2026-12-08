"""Versioned, source-aware knowledge persistence for MAPC."""
from __future__ import annotations
import json
from datetime import datetime, timezone
from typing import Any
from .database import Database

class KnowledgeConflict(ValueError):
    pass

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()

class KnowledgeRepository:
    def __init__(self, db: Database):
        self.db = db
        self.db.execute("""CREATE TABLE IF NOT EXISTS knowledge_versions (
            project_id TEXT NOT NULL, version INTEGER NOT NULL, parent_version INTEGER,
            source TEXT NOT NULL, created_at TEXT NOT NULL, metadata TEXT NOT NULL,
            PRIMARY KEY(project_id, version))""")
        self.db.execute("""CREATE TABLE IF NOT EXISTS knowledge_documents (
            project_id TEXT NOT NULL, version INTEGER NOT NULL, document_id TEXT NOT NULL,
            content TEXT NOT NULL, content_hash TEXT, source TEXT NOT NULL,
            PRIMARY KEY(project_id, version, document_id),
            FOREIGN KEY(project_id, version) REFERENCES knowledge_versions(project_id, version))""")

    def latest_version(self, project_id: str) -> int:
        row = self.db.fetchone("SELECT COALESCE(MAX(version),0) AS v FROM knowledge_versions WHERE project_id=?", (project_id,))
        return int(row["v"])

    def commit(self, project_id: str, documents: list[dict[str, Any]], *, base_version: int | None = None, source: str = "unknown", metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        current = self.latest_version(project_id)
        if base_version is not None and base_version != current:
            raise KnowledgeConflict(f"knowledge version conflict: expected {base_version}, current {current}")
        version = current + 1
        self.db.connection.execute("INSERT INTO knowledge_versions VALUES (?,?,?,?,?,?)", (project_id, version, current or None, source, _now(), self.db.json(metadata or {})))
        for index, document in enumerate(documents):
            doc_id = str(document.get("document_id", document.get("id", index)))
            content = document.get("content", document.get("summary", ""))
            self.db.connection.execute("INSERT INTO knowledge_documents VALUES (?,?,?,?,?,?)", (project_id, version, doc_id, self.db.json(content) if not isinstance(content, str) else content, document.get("content_hash"), document.get("source", source)))
        self.db.connection.commit()
        return self.get_version(project_id, version)

    def get_version(self, project_id: str, version: int | None = None) -> dict[str, Any] | None:
        version = self.latest_version(project_id) if version is None else version
        row = self.db.fetchone("SELECT * FROM knowledge_versions WHERE project_id=? AND version=?", (project_id, version))
        if row is None: return None
        result = dict(row)
        result["metadata"] = json.loads(result["metadata"])
        result["documents"] = [dict(r) for r in self.db.fetchall("SELECT * FROM knowledge_documents WHERE project_id=? AND version=? ORDER BY document_id", (project_id, version))]
        return result

    def rollback(self, project_id: str, target_version: int, *, base_version: int | None = None, source: str = "rollback") -> dict[str, Any]:
        target = self.get_version(project_id, target_version)
        if target is None: raise KeyError(target_version)
        docs = [{"document_id": d["document_id"], "content": d["content"], "content_hash": d["content_hash"], "source": d["source"]} for d in target["documents"]]
        return self.commit(project_id, docs, base_version=base_version, source=source, metadata={"rollback_of": target_version})

    def list_versions(self, project_id: str) -> list[dict[str, Any]]:
        return [dict(r) for r in self.db.fetchall("SELECT * FROM knowledge_versions WHERE project_id=? ORDER BY version", (project_id,))]
