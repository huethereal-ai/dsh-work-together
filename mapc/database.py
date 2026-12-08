"""Small SQLite persistence layer used by MAPC services."""
from __future__ import annotations
import json, sqlite3
from pathlib import Path
from typing import Any

SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS devices (device_id TEXT PRIMARY KEY, name TEXT NOT NULL, status TEXT NOT NULL, capabilities TEXT NOT NULL, last_seen TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS projects (project_id TEXT PRIMARY KEY, name TEXT NOT NULL, component TEXT NOT NULL, knowledge_version INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS tasks (task_id TEXT PRIMARY KEY, project_id TEXT NOT NULL, device_id TEXT NOT NULL, state TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 0, brief_version INTEGER NOT NULL DEFAULT 0, base_knowledge_version INTEGER NOT NULL DEFAULT 0, payload TEXT NOT NULL, FOREIGN KEY(project_id) REFERENCES projects(project_id), FOREIGN KEY(device_id) REFERENCES devices(device_id));
CREATE TABLE IF NOT EXISTS idempotency (principal_id TEXT NOT NULL, operation TEXT NOT NULL, resource TEXT NOT NULL, key TEXT NOT NULL, request_hash TEXT NOT NULL, status_code INTEGER NOT NULL, response TEXT NOT NULL, created_at TEXT NOT NULL, PRIMARY KEY(principal_id, operation, resource, key));
CREATE TABLE IF NOT EXISTS audit_logs (id INTEGER PRIMARY KEY AUTOINCREMENT, principal_id TEXT NOT NULL, project_id TEXT, operation TEXT NOT NULL, target TEXT, decision TEXT NOT NULL, trace_id TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS task_briefs (task_id TEXT NOT NULL, version INTEGER NOT NULL, project_id TEXT NOT NULL, knowledge_version INTEGER NOT NULL, content TEXT NOT NULL, created_at TEXT NOT NULL, PRIMARY KEY(task_id, version));
CREATE TABLE IF NOT EXISTS execution_reports (report_id TEXT PRIMARY KEY, task_id TEXT NOT NULL, project_id TEXT NOT NULL, device_id TEXT NOT NULL, task_revision INTEGER NOT NULL, fencing_token INTEGER NOT NULL, content TEXT NOT NULL, validation_status TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS review_decisions (review_id TEXT PRIMARY KEY, report_id TEXT NOT NULL, task_id TEXT NOT NULL, decision TEXT NOT NULL, rationale TEXT NOT NULL, created_at TEXT NOT NULL);
"""

class Database:
    def __init__(self, path: str | Path = ":memory:"):
        self.path = str(path)
        self.connection = sqlite3.connect(self.path)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys=ON")
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.execute("PRAGMA busy_timeout=5000")
        self.connection.executescript(SCHEMA)
        self.connection.commit()
    def close(self): self.connection.close()
    def execute(self, sql: str, params: tuple[Any,...] = ()):
        cur = self.connection.execute(sql, params); self.connection.commit(); return cur
    def fetchone(self, sql: str, params: tuple[Any,...] = ()): return self.connection.execute(sql, params).fetchone()
    def fetchall(self, sql: str, params: tuple[Any,...] = ()): return self.connection.execute(sql, params).fetchall()
    @staticmethod
    def json(value: Any) -> str: return json.dumps(value, ensure_ascii=False, sort_keys=True)
    @staticmethod
    def row(row):
        return None if row is None else dict(row)

class Repository:
    def __init__(self, db: Database): self.db = db
    def save_device(self, device: dict):
        self.db.execute("INSERT OR REPLACE INTO devices VALUES (?,?,?,?,?)", (device["device_id"],device["name"],device["status"],self.db.json(device.get("capabilities", [])),device["last_seen"]))
        return self.get_device(device["device_id"])
    def get_device(self, device_id):
        row=self.db.fetchone("SELECT * FROM devices WHERE device_id=?",(device_id,)); d=self.db.row(row)
        if d: d["capabilities"]=json.loads(d["capabilities"])
        return d
    def save_project(self, project: dict):
        self.db.execute("INSERT OR REPLACE INTO projects VALUES (?,?,?,?)",(project["project_id"],project["name"],project.get("component", ""),project.get("knowledge_version",0))); return self.get_project(project["project_id"])
    def get_project(self, project_id): return self.db.row(self.db.fetchone("SELECT * FROM projects WHERE project_id=?",(project_id,)))
    def save_task(self, task: dict):
        self.db.execute("INSERT OR REPLACE INTO tasks VALUES (?,?,?,?,?,?,?,?)",(task["task_id"],task["project_id"],task["device_id"],task["state"],task.get("revision",0),task.get("brief_version",0),task.get("base_knowledge_version",0),self.db.json(task.get("payload",{})))); return self.get_task(task["task_id"])
    def get_task(self, task_id):
        d=self.db.row(self.db.fetchone("SELECT * FROM tasks WHERE task_id=?",(task_id,)))
        if d: d["payload"]=json.loads(d["payload"])
        return d
    def audit(self, **entry):
        self.db.execute("INSERT INTO audit_logs(principal_id,project_id,operation,target,decision,trace_id,created_at) VALUES (?,?,?,?,?,?,?)",tuple(entry.get(k) for k in ("principal_id","project_id","operation","target","decision","trace_id","created_at")))
