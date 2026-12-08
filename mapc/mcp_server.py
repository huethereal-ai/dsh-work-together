"""Minimal MCP product entry points backed by a small service layer.

The in-memory service is deliberately a verifiable foundation. Persistence,
remote adapters, and full domain workflows remain outside this first slice.
"""

from __future__ import annotations

import hashlib
import json
import platform
import uuid
from datetime import datetime, timezone
from typing import Any, Callable

from jsonschema import Draft202012Validator, RefResolver
try:
    from mcp.server.mcpserver import MCPServer
except ImportError:  # compatibility with the pre-2.3 SDK layout
    from mcp.server.fastmcp import FastMCP as MCPServer


ROOT = __import__("pathlib").Path(__file__).resolve().parents[1]
CONTRACTS = ROOT / "contracts"
TOOLS = json.loads((CONTRACTS / "mcp-tools.json").read_text(encoding="utf-8"))
DOMAIN = json.loads((CONTRACTS / "domain.schema.json").read_text(encoding="utf-8"))


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ServiceError(Exception):
    def __init__(self, code: str, message: str, *, retryable: bool = False) -> None:
        self.code = code
        self.message = message
        self.retryable = retryable
        super().__init__(message)


class MapcService:
    """Service boundary for validation, authorization, state, and audit."""

    def __init__(self, role: str = "AGENT") -> None:
        self.role = role.upper()
        if self.role not in {"AGENT", "CLOUD"}:
            raise ValueError("role must be AGENT or CLOUD")
        self.audit: list[dict[str, Any]] = []
        self.projects = [{"project_id": "local-demo", "name": "Local Demo", "component": "mapc", "knowledge_version": 0}]
        self.tasks: dict[str, dict[str, Any]] = {}
        self.reports: dict[str, dict[str, Any]] = {}

    def _tool_contract(self, name: str) -> dict[str, Any]:
        for tool in TOOLS["roles"].get(self.role, []) + TOOLS["roles"].get("CLOUD", []):
            if tool["name"] == name and (self.role == "CLOUD" or name in {
                "get_device_status", "list_local_projects", "get_project_summary", "submit_development_request",
                "get_task_status", "get_development_brief", "submit_execution_report", "review_execution_report",
            }):
                return tool
        raise ServiceError("FORBIDDEN", f"tool {name!r} is not available for role {self.role}")

    def _validate(self, name: str, arguments: dict[str, Any]) -> None:
        contract = self._tool_contract(name)
        schema = dict(contract["inputSchema"])
        schema.pop("$ref", None)
        resolver = RefResolver.from_schema(DOMAIN)
        Draft202012Validator(schema, resolver=resolver).validate(arguments)

    def _record(self, action: str, outcome: str, **ids: Any) -> None:
        self.audit.append({"event_id": str(uuid.uuid4()), "actor_id": self.role.lower(), "action": action,
                           "project_id": ids.get("project_id"), "task_id": ids.get("task_id"),
                           "timestamp": _now(), "outcome": outcome})

    def call(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        arguments = arguments or {}
        try:
            self._validate(name, arguments)
            handler = getattr(self, f"_{name}", None)
            if handler is None:
                raise ServiceError("SERVICE_UNAVAILABLE", f"{name} is registered but not implemented in this slice")
            result = handler(**arguments)
            self._record(name, "success", project_id=arguments.get("project_id"), task_id=arguments.get("task_id"))
            return result
        except ServiceError as exc:
            self._record(name, exc.code, project_id=arguments.get("project_id"), task_id=arguments.get("task_id"))
            raise
        except Exception as exc:
            self._record(name, "VALIDATION_ERROR", project_id=arguments.get("project_id"), task_id=arguments.get("task_id"))
            raise ServiceError("VALIDATION_ERROR", str(exc)) from exc

    def _get_device_status(self) -> dict[str, Any]:
        return {"device_id": "local-device", "name": platform.node() or "local", "status": "online",
                "last_seen": _now(), "capabilities": ["mcp", "python"]}

    def _list_local_projects(self, cursor: str | None = None, limit: int = 25) -> dict[str, Any]:
        start = next((i + 1 for i, p in enumerate(self.projects) if p["project_id"] == cursor), 0) if cursor else 0
        items = self.projects[start:start + limit]
        return {"items": items, "next_cursor": items[-1]["project_id"] if start + limit < len(self.projects) else None}

    def _get_project_summary(self, project_id: str) -> dict[str, Any]:
        for project in self.projects:
            if project["project_id"] == project_id:
                return project
        raise ServiceError("NOT_FOUND", f"project {project_id!r} was not found")

    def _submit_development_request(self, request: dict[str, Any], idempotency_key: str) -> dict[str, Any]:
        task_id = f"task-{request['request_id']}"
        task = self.tasks.setdefault(task_id, {"task_id": task_id, "project_id": request["project_id"],
            "device_id": request["device_id"], "state": "CREATED", "revision": 0, "brief_version": 0,
            "base_knowledge_version": request["base_knowledge_version"], "questions": [], "context_requests": []})
        return task

    def _get_task_status(self, task_id: str) -> dict[str, Any]:
        if task_id not in self.tasks:
            raise ServiceError("NOT_FOUND", f"task {task_id!r} was not found")
        return self.tasks[task_id]

    def _get_development_brief(self, task_id: str) -> dict[str, Any]:
        task = self._get_task_status(task_id)
        return {"task_id": task_id, "project_id": task["project_id"], "device_id": task["device_id"],
                "brief_version": task["brief_version"], "base_knowledge_version": task["base_knowledge_version"],
                "baseline": {"workspace_id": task["project_id"], "fingerprint": hashlib.sha256(task_id.encode()).hexdigest(), "dirty": False},
                "background": "Initial product MCP slice", "original_requirement": "Pending service-backed planning",
                "current_state": [], "goals": ["Implement requested change"], "non_goals": [], "modules": [], "files": [],
                "approach": "Service-layer verification", "steps": ["Validate and execute through MCP"], "technical_constraints": [],
                "compatibility": [], "prohibited_changes": [], "risks": [], "exceptions": [], "tests": [],
                "acceptance": ["MCP call succeeds"], "deliverables": [], "assumptions": [], "unknowns": []}

    def _submit_execution_report(self, report: dict[str, Any], expected_revision: int, fencing_token: int, idempotency_key: str) -> dict[str, Any]:
        self.reports[report["report_id"]] = report
        return {"resource_id": report["report_id"], "revision": expected_revision, "sync_status": "pending_sync"}

    def _review_execution_report(self, report_id: str, task_id: str, expected_revision: int, idempotency_key: str) -> dict[str, Any]:
        if report_id not in self.reports:
            raise ServiceError("NOT_FOUND", f"report {report_id!r} was not found")
        return {"review_id": f"review-{report_id}", "report_id": report_id, "decision": "NEEDS_HUMAN_REVIEW",
                "rationale": "Initial service slice records the review boundary for human follow-up.", "evidence_ids": [], "required_changes": []}


def build_server(service: MapcService | None = None) -> MCPServer:
    service = service or MapcService()
    server = MCPServer("mapc")
    contracts = {tool["name"]: tool for tool in TOOLS["roles"][service.role] + TOOLS["roles"].get("CLOUD", [])}

    def register(name: str, fn: Callable[..., Any]) -> None:
        contract = contracts[name]
        async def tool_handler(**kwargs: Any) -> dict[str, Any]:
            return service.call(name, kwargs)
        tool_handler.__name__ = name
        tool_handler.__doc__ = contract["description"]
        server.tool(name=name, description=contract["description"])(tool_handler)

    for name in ("get_device_status", "list_local_projects", "get_project_summary", "submit_development_request",
                 "get_task_status", "get_development_brief", "submit_execution_report", "review_execution_report"):
        if name in contracts:
            register(name, getattr(service, f"_{name}"))
    return server
