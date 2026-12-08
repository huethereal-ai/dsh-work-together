"""Phase 4-6 vertical workflow for briefs, reports, reviews, and knowledge updates."""
from __future__ import annotations
from enum import Enum
from datetime import datetime, timezone
import json
from uuid import uuid4
from typing import Any, Protocol
from .database import Repository
from .knowledge import KnowledgeRepository


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ReviewDecision(str, Enum):
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    NEEDS_REVISION = "NEEDS_REVISION"
    NEEDS_HUMAN_REVIEW = "NEEDS_HUMAN_REVIEW"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class ModelAdapter(Protocol):
    def generate(self, prompt: dict[str, Any]) -> dict[str, Any]: ...


class WorkflowService:
    """Coordinates persistence and validation. It never executes model or device work."""
    def __init__(self, repository: Repository, knowledge: KnowledgeRepository | None = None, model: ModelAdapter | None = None):
        self.repo = repository
        self.knowledge = knowledge or KnowledgeRepository(repository.db)
        self.model = model

    def generate_brief(self, task_id: str, *, facts: list[Any] | None = None, recommendations: list[Any] | None = None, unknowns: list[Any] | None = None, principal: str = "system") -> dict[str, Any]:
        task = self.repo.get_task(task_id)
        if task is None: raise KeyError(task_id)
        project = self.repo.get_project(task["project_id"])
        knowledge_version = int(project.get("knowledge_version", 0)) if project else int(task.get("base_knowledge_version", 0))
        brief_version = int(task.get("brief_version", 0)) + 1
        content = {"facts": facts or [], "recommendations": recommendations or [], "unknowns": unknowns or []}
        if self.model is not None:
            generated = self.model.generate({"task": task, "knowledge_version": knowledge_version, **content})
            if isinstance(generated, dict): content.update(generated)
        self.repo.db.execute("INSERT INTO task_briefs VALUES (?,?,?,?,?,?)", (task_id, brief_version, task["project_id"], knowledge_version, self.repo.db.json(content), _now()))
        task["brief_version"] = brief_version
        task["base_knowledge_version"] = knowledge_version
        task["payload"]["brief"] = content
        self.repo.save_task(task)
        self.repo.audit(principal_id=principal, project_id=task["project_id"], operation="generateDevelopmentBrief", target=task_id, decision="accepted", trace_id=None, created_at=_now())
        return {"task_id": task_id, "brief_version": brief_version, "knowledge_version": knowledge_version, **content}

    def validate_execution_report(self, report: dict[str, Any], *, expected_revision: int, fencing_token: int) -> dict[str, Any]:
        required = ("report_id", "task_id", "project_id", "device_id")
        missing = [key for key in required if not report.get(key)]
        if missing: raise ValueError("MISSING_REPORT_FIELDS:" + ",".join(missing))
        task = self.repo.get_task(report["task_id"])
        if task is None: raise KeyError(report["task_id"])
        if task["project_id"] != report["project_id"]: raise ValueError("PROJECT_MISMATCH")
        if task["device_id"] != report["device_id"]: raise ValueError("DEVICE_MISMATCH")
        if task["revision"] != expected_revision: raise ValueError("STALE_REVISION")
        if int(report.get("fencing_token", fencing_token)) != int(fencing_token): raise ValueError("STALE_FENCING_TOKEN")
        return {"report_id": report["report_id"], "task_id": report["task_id"], "project_id": report["project_id"], "device_id": report["device_id"], "task_revision": expected_revision, "fencing_token": fencing_token, "content": report}

    def submit_execution_report(self, report: dict[str, Any], *, expected_revision: int, fencing_token: int, principal: str = "system") -> dict[str, Any]:
        valid = self.validate_execution_report(report, expected_revision=expected_revision, fencing_token=fencing_token)
        self.repo.db.execute("INSERT OR REPLACE INTO execution_reports VALUES (?,?,?,?,?,?,?,?,?)", (valid["report_id"], valid["task_id"], valid["project_id"], valid["device_id"], valid["task_revision"], valid["fencing_token"], self.repo.db.json(valid["content"]), "VALID", _now()))
        self.repo.audit(principal_id=principal, project_id=valid["project_id"], operation="submitExecutionReport", target=valid["report_id"], decision="accepted", trace_id=None, created_at=_now())
        return {**valid, "validation_status": "VALID"}

    def review_report(self, report_id: str, decision: ReviewDecision | str, *, rationale: str = "", principal: str = "system") -> dict[str, Any]:
        decision = ReviewDecision(decision)
        row = self.repo.db.fetchone("SELECT * FROM execution_reports WHERE report_id=?", (report_id,))
        if row is None: raise KeyError(report_id)
        review = {"review_id": str(uuid4()), "report_id": report_id, "task_id": row["task_id"], "decision": decision.value, "rationale": rationale}
        self.repo.db.execute("INSERT INTO review_decisions VALUES (?,?,?,?,?,?)", (*review.values(), _now()))
        self.repo.audit(principal_id=principal, project_id=row["project_id"], operation="reviewExecutionReport", target=report_id, decision=decision.value, trace_id=None, created_at=_now())
        return review

    def update_knowledge_after_approval(self, report_id: str, documents: list[dict[str, Any]], *, base_version: int | None = None, principal: str = "system") -> dict[str, Any]:
        row = self.repo.db.fetchone("SELECT * FROM execution_reports WHERE report_id=?", (report_id,))
        if row is None: raise KeyError(report_id)
        approved = self.repo.db.fetchone("SELECT 1 FROM review_decisions WHERE report_id=? AND decision=? ORDER BY created_at DESC LIMIT 1", (report_id, ReviewDecision.APPROVED.value))
        if approved is None: raise ValueError("REPORT_NOT_APPROVED")
        result = self.knowledge.commit(row["project_id"], documents, base_version=base_version, source="approved_execution_report", metadata={"report_id": report_id})
        self.repo.db.execute("UPDATE projects SET knowledge_version=? WHERE project_id=?", (result["version"], row["project_id"]))
        self.repo.audit(principal_id=principal, project_id=row["project_id"], operation="updateKnowledge", target=report_id, decision="accepted", trace_id=None, created_at=_now())
        return result
