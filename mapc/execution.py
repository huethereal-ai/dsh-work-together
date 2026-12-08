"""Phase 5 execution state and evidence primitives.

This module deliberately contains persistence and validation only.  It never
starts a process or executes a shell command.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import time
from typing import Any, Callable, Iterable
from uuid import uuid4


def _clock() -> float:
    return time.time()


def _connection(database: Any | None) -> sqlite3.Connection:
    if database is None:
        connection = sqlite3.connect(":memory:")
    elif isinstance(database, sqlite3.Connection):
        connection = database
    elif hasattr(database, "connection"):
        connection = database.connection
    else:
        connection = sqlite3.connect(str(database))
    connection.row_factory = sqlite3.Row
    return connection


@dataclass(frozen=True)
class Lease:
    project_id: str
    task_id: str
    workspace_id: str
    holder: str
    fencing_token: int
    expires_at: float
    lease_type: str = "task"

    @property
    def expired(self) -> bool:
        return self.expires_at <= _clock()


class LeaseManager:
    """SQLite-backed project/task leases with monotonically increasing tokens."""

    def __init__(self, database: Any | None = None, *, clock: Callable[[], float] = _clock):
        self.db = _connection(database)
        self.clock = clock
        self.db.execute("""CREATE TABLE IF NOT EXISTS execution_leases (
            lease_type TEXT NOT NULL, project_id TEXT NOT NULL, task_id TEXT NOT NULL,
            workspace_id TEXT NOT NULL, holder TEXT NOT NULL, fencing_token INTEGER NOT NULL,
            expires_at REAL NOT NULL, PRIMARY KEY (lease_type, project_id, task_id, workspace_id)
        )""")
        self.db.commit()

    def _row(self, lease_type: str, project_id: str, task_id: str, workspace_id: str) -> Lease | None:
        row = self.db.execute("SELECT * FROM execution_leases WHERE lease_type=? AND project_id=? AND task_id=? AND workspace_id=?", (lease_type, project_id, task_id, workspace_id)).fetchone()
        return None if row is None else Lease(**dict(row))

    def acquire(self, project_id: str, task_id: str, workspace_id: str, holder: str, *, ttl_seconds: float = 300, lease_type: str = "task", now: float | None = None) -> Lease:
        if ttl_seconds <= 0:
            raise ValueError("TTL_MUST_BE_POSITIVE")
        timestamp = self.clock() if now is None else now
        current = self._row(lease_type, project_id, task_id, workspace_id)
        if current is not None and current.expires_at > timestamp and current.holder != holder:
            raise ValueError("LEASE_HELD")
        token = (current.fencing_token if current else 0) + 1
        lease = Lease(project_id, task_id, workspace_id, holder, token, timestamp + ttl_seconds, lease_type)
        self.db.execute("INSERT OR REPLACE INTO execution_leases VALUES (?,?,?,?,?,?,?)", (lease.lease_type, lease.project_id, lease.task_id, lease.workspace_id, lease.holder, lease.fencing_token, lease.expires_at))
        self.db.commit()
        return lease

    def acquire_project_lease(self, project_id: str, workspace_id: str, holder: str, *, ttl_seconds: float = 300, task_id: str = "", now: float | None = None) -> Lease:
        return self.acquire(project_id, task_id, workspace_id, holder, ttl_seconds=ttl_seconds, lease_type="project", now=now)

    def acquire_task_lease(self, project_id: str, task_id: str, workspace_id: str, holder: str, *, ttl_seconds: float = 300, now: float | None = None) -> Lease:
        return self.acquire(project_id, task_id, workspace_id, holder, ttl_seconds=ttl_seconds, lease_type="task", now=now)

    def current(self, project_id: str, task_id: str, workspace_id: str, *, lease_type: str = "task", now: float | None = None) -> Lease | None:
        lease = self._row(lease_type, project_id, task_id, workspace_id)
        timestamp = self.clock() if now is None else now
        return None if lease is None or lease.expires_at <= timestamp else lease

    def renew(self, lease: Lease, *, ttl_seconds: float = 300, now: float | None = None) -> Lease:
        if ttl_seconds <= 0:
            raise ValueError("TTL_MUST_BE_POSITIVE")
        timestamp = self.clock() if now is None else now
        current = self._row(lease.lease_type, lease.project_id, lease.task_id, lease.workspace_id)
        if current is None or current.holder != lease.holder or current.fencing_token != lease.fencing_token:
            raise ValueError("STALE_FENCING_TOKEN")
        if current.expires_at <= timestamp:
            raise ValueError("LEASE_EXPIRED")
        renewed = Lease(current.project_id, current.task_id, current.workspace_id, current.holder, current.fencing_token, timestamp + ttl_seconds, current.lease_type)
        self.db.execute("UPDATE execution_leases SET expires_at=? WHERE lease_type=? AND project_id=? AND task_id=? AND workspace_id=?", (renewed.expires_at, renewed.lease_type, renewed.project_id, renewed.task_id, renewed.workspace_id))
        self.db.commit()
        return renewed

    def release(self, lease: Lease) -> bool:
        current = self._row(lease.lease_type, lease.project_id, lease.task_id, lease.workspace_id)
        if current is None or current.holder != lease.holder or current.fencing_token != lease.fencing_token:
            return False
        self.db.execute("DELETE FROM execution_leases WHERE lease_type=? AND project_id=? AND task_id=? AND workspace_id=?", (lease.lease_type, lease.project_id, lease.task_id, lease.workspace_id))
        self.db.commit()
        return True

    def assert_writable(self, lease: Lease, *, now: float | None = None) -> Lease:
        current = self.current(lease.project_id, lease.task_id, lease.workspace_id, lease_type=lease.lease_type, now=now)
        if current is None or current.holder != lease.holder or current.fencing_token != lease.fencing_token:
            raise ValueError("STALE_OR_EXPIRED_LEASE")
        return current


@dataclass(frozen=True)
class BaselineEntry:
    path: str
    size: int
    sha256: str


class WorkspaceBaseline:
    """Deterministic, regular-file-only fingerprint of a workspace."""

    def __init__(self, root: str | os.PathLike[str], entries: Iterable[BaselineEntry], fingerprint: str):
        self.root = str(Path(root).resolve(strict=True))
        self.entries = tuple(entries)
        self.fingerprint = fingerprint

    @classmethod
    def capture(cls, root: str | os.PathLike[str]) -> "WorkspaceBaseline":
        base = Path(root).resolve(strict=True)
        if not base.is_dir():
            raise ValueError("WORKSPACE_NOT_DIRECTORY")
        entries: list[BaselineEntry] = []
        for directory, dirs, files in os.walk(base, followlinks=False):
            dirs[:] = sorted(d for d in dirs if not (Path(directory) / d).is_symlink())
            for name in sorted(files):
                path = Path(directory) / name
                if path.is_symlink() or not path.is_file():
                    continue
                relative = path.relative_to(base).as_posix()
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                entries.append(BaselineEntry(relative, path.stat().st_size, digest))
        return cls(base, entries, cls._fingerprint(entries))

    @staticmethod
    def _fingerprint(entries: Iterable[BaselineEntry]) -> str:
        data = "\n".join(f"{item.path}\0{item.size}\0{item.sha256}" for item in sorted(entries, key=lambda x: x.path)).encode()
        return hashlib.sha256(data).hexdigest()

    def check(self) -> dict[str, Any]:
        current = self.capture(self.root)
        expected = {entry.path: entry for entry in self.entries}
        actual = {entry.path: entry for entry in current.entries}
        changed = sorted(set(expected) | set(actual))
        changed = [path for path in changed if expected.get(path) != actual.get(path)]
        return {"ok": not changed and current.fingerprint == self.fingerprint, "fingerprint": current.fingerprint, "changed": changed}

    def verify(self) -> bool:
        return bool(self.check()["ok"])


class OfflineReportQueue:
    """Durable local report queue with explicit pending/synced/error states."""

    def __init__(self, database: Any | None = None):
        self.db = _connection(database)
        self.db.execute("""CREATE TABLE IF NOT EXISTS offline_reports (
            idempotency_key TEXT PRIMARY KEY, report_id TEXT NOT NULL, payload TEXT NOT NULL,
            status TEXT NOT NULL, error TEXT, created_at REAL NOT NULL, synced_at REAL
        )""")
        self.db.commit()

    def enqueue(self, report: dict[str, Any], *, idempotency_key: str | None = None) -> dict[str, Any]:
        key = idempotency_key or report.get("report_id") or str(uuid4())
        payload = json.dumps(report, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        row = self.db.execute("SELECT * FROM offline_reports WHERE idempotency_key=?", (key,)).fetchone()
        if row:
            if row["payload"] != payload:
                raise ValueError("IDEMPOTENCY_CONFLICT")
            return dict(row)
        self.db.execute("INSERT INTO offline_reports VALUES (?,?,?,?,?,?,?)", (key, report.get("report_id", key), payload, "pending", None, _clock(), None))
        self.db.commit()
        return dict(self.db.execute("SELECT * FROM offline_reports WHERE idempotency_key=?", (key,)).fetchone())

    def get(self, key: str) -> dict[str, Any] | None:
        row = self.db.execute("SELECT * FROM offline_reports WHERE idempotency_key=?", (key,)).fetchone()
        return None if row is None else dict(row)

    def pending(self) -> list[dict[str, Any]]:
        return [dict(row) for row in self.db.execute("SELECT * FROM offline_reports WHERE status IN ('pending','error') ORDER BY created_at, idempotency_key")]

    def mark_synced(self, key: str) -> dict[str, Any]:
        self.db.execute("UPDATE offline_reports SET status='synced', error=NULL, synced_at=? WHERE idempotency_key=?", (_clock(), key))
        self.db.commit()
        result = self.get(key)
        if result is None:
            raise KeyError(key)
        return result

    def mark_error(self, key: str, error: str) -> dict[str, Any]:
        self.db.execute("UPDATE offline_reports SET status='error', error=? WHERE idempotency_key=?", (str(error), key))
        self.db.commit()
        result = self.get(key)
        if result is None:
            raise KeyError(key)
        return result

    def sync(self, submit: Callable[[dict[str, Any]], Any]) -> list[dict[str, Any]]:
        results = []
        for row in self.pending():
            if row["status"] == "synced":
                continue
            try:
                submit(json.loads(row["payload"]))
            except Exception as exc:
                results.append(self.mark_error(row["idempotency_key"], str(exc)))
            else:
                results.append(self.mark_synced(row["idempotency_key"]))
        return results


def check_report_submission(report: dict[str, Any], *, lease_manager: LeaseManager, lease: Lease, baseline: WorkspaceBaseline, required_evidence: Iterable[str] = ()) -> dict[str, Any]:
    """Validate all local evidence and fencing conditions before submission."""
    lease_manager.assert_writable(lease)
    if not baseline.verify():
        raise ValueError("BASELINE_DRIFT")
    evidence = report.get("evidence", [])
    evidence_ids = {item if isinstance(item, str) else item.get("id") for item in evidence}
    missing = [item for item in required_evidence if item not in evidence_ids]
    if missing:
        raise ValueError("MISSING_EVIDENCE:" + ",".join(missing))
    if not report.get("report_id") or not report.get("task_id") or report.get("fencing_token") != lease.fencing_token:
        raise ValueError("REPORT_LEASE_MISMATCH")
    return {"valid": True, "report_id": report["report_id"], "task_id": report["task_id"], "fencing_token": lease.fencing_token, "baseline_fingerprint": baseline.fingerprint, "evidence_count": len(evidence)}


ReportSubmissionGuard = check_report_submission
