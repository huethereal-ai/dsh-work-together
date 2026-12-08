"""Application services with idempotency and append-only audit records."""
from __future__ import annotations
import hashlib, json
from datetime import datetime, timezone
from uuid import uuid4
from .database import Repository
from .state import TaskState, transition, InvalidTransition

class IdempotencyConflict(ValueError): pass

def now(): return datetime.now(timezone.utc).isoformat()
def _hash(value): return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

class Services:
    def __init__(self, repository: Repository): self.repo=repository
    def _idem(self, principal, operation, resource, key, request, handler):
        digest=_hash(request); row=self.repo.db.fetchone("SELECT * FROM idempotency WHERE principal_id=? AND operation=? AND resource=? AND key=?",(principal,operation,resource,key))
        if row:
            if row["request_hash"] != digest: raise IdempotencyConflict(key)
            return json.loads(row["response"])
        response=handler(); self.repo.db.execute("INSERT INTO idempotency VALUES (?,?,?,?,?,?,?,?)",(principal,operation,resource,key,digest,200,json.dumps(response),now())); return response
    def register_device(self, device, *, principal="system", idempotency_key=None):
        device=dict(device); device.setdefault("status","offline"); device.setdefault("capabilities",[]); device.setdefault("last_seen",now())
        def save(): return self.repo.save_device(device)
        result=self._idem(principal,"registerDevice",device["device_id"],idempotency_key,device,save) if idempotency_key else save()
        self.repo.audit(principal_id=principal,project_id=None,operation="registerDevice",target=device["device_id"],decision="accepted",trace_id=None,created_at=now()); return result
    def create_project(self, project, *, principal="system"):
        result=self.repo.save_project(project); self.repo.audit(principal_id=principal,project_id=project["project_id"],operation="registerProject",target=project["project_id"],decision="accepted",trace_id=None,created_at=now()); return result
    def create_task(self, request, *, principal="system", idempotency_key=None):
        task={"task_id":request.get("task_id",str(uuid4())),"project_id":request["project_id"],"device_id":request["device_id"],"state":TaskState.CREATED.value,"revision":0,"brief_version":0,"base_knowledge_version":request.get("base_knowledge_version",0),"payload":request}
        result=self._idem(principal,"createTask",task["task_id"],idempotency_key,request,lambda:self.repo.save_task(task)) if idempotency_key else self.repo.save_task(task)
        self.repo.audit(principal_id=principal,project_id=task["project_id"],operation="createTask",target=task["task_id"],decision="accepted",trace_id=None,created_at=now()); return result
    def transition_task(self, task_id, action, *, guard=None, principal="system", expected_revision=None):
        task=self.repo.get_task(task_id)
        if task is None: raise KeyError(task_id)
        if expected_revision is not None and task["revision"] != expected_revision: raise ValueError("STALE_REVISION")
        task["state"]=transition(task["state"],action,guard=guard).value; task["revision"] += 1
        result=self.repo.save_task(task); self.repo.audit(principal_id=principal,project_id=task["project_id"],operation=action,target=task_id,decision="accepted",trace_id=None,created_at=now()); return result
