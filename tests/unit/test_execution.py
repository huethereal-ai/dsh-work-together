import tempfile
import unittest
from pathlib import Path

from mapc.execution import (
    LeaseManager,
    OfflineReportQueue,
    WorkspaceBaseline,
    check_report_submission,
)


class ExecutionTests(unittest.TestCase):
    def test_lease_fencing_expiry_renew_release(self):
        now = [100.0]
        manager = LeaseManager(clock=lambda: now[0])
        first = manager.acquire_task_lease("p", "t", "w", "a", ttl_seconds=10)
        with self.assertRaisesRegex(ValueError, "LEASE_HELD"):
            manager.acquire_task_lease("p", "t", "w", "b", ttl_seconds=10)
        renewed = manager.renew(first, ttl_seconds=10)
        self.assertEqual(renewed.fencing_token, 1)
        now[0] = 121.0
        with self.assertRaisesRegex(ValueError, "STALE_OR_EXPIRED_LEASE"):
            manager.assert_writable(renewed)
        second = manager.acquire_task_lease("p", "t", "w", "b", ttl_seconds=10)
        self.assertEqual(second.fencing_token, 2)
        self.assertFalse(manager.release(first))
        self.assertTrue(manager.release(second))

    def test_project_lease_has_independent_scope(self):
        manager = LeaseManager()
        lease = manager.acquire_project_lease("p", "w", "operator")
        self.assertEqual(lease.lease_type, "project")
        self.assertEqual(manager.current("p", "", "w", lease_type="project").holder, lease.holder)

    def test_workspace_baseline_detects_drift(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "src").mkdir()
            (root / "src" / "main.py").write_text("one", encoding="utf-8")
            baseline = WorkspaceBaseline.capture(root)
            self.assertTrue(baseline.verify())
            (root / "src" / "main.py").write_text("two", encoding="utf-8")
            result = baseline.check()
            self.assertFalse(result["ok"])
            self.assertEqual(result["changed"], ["src/main.py"])

    def test_offline_queue_is_idempotent_and_syncs_once(self):
        queue = OfflineReportQueue()
        report = {"report_id": "r1", "task_id": "t1", "output": "ok"}
        first = queue.enqueue(report, idempotency_key="same")
        replay = queue.enqueue(report, idempotency_key="same")
        self.assertEqual(first["idempotency_key"], replay["idempotency_key"])
        with self.assertRaisesRegex(ValueError, "IDEMPOTENCY_CONFLICT"):
            queue.enqueue({"report_id": "r1", "output": "changed"}, idempotency_key="same")
        submitted = []
        queue.sync(lambda item: submitted.append(item))
        queue.sync(lambda item: submitted.append(item))
        self.assertEqual(submitted, [report])
        self.assertEqual(queue.get("same")["status"], "synced")

    def test_queue_error_can_be_retried(self):
        queue = OfflineReportQueue()
        queue.enqueue({"report_id": "r1"}, idempotency_key="r1")
        queue.sync(lambda _: (_ for _ in ()).throw(RuntimeError("offline")))
        self.assertEqual(queue.get("r1")["status"], "error")
        queue.sync(lambda _: None)
        self.assertEqual(queue.get("r1")["status"], "synced")

    def test_report_submission_check_binds_lease_baseline_and_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "README.md").write_text("baseline", encoding="utf-8")
            baseline = WorkspaceBaseline.capture(directory)
            manager = LeaseManager()
            lease = manager.acquire_task_lease("p", "t", "w", "device")
            result = check_report_submission(
                {"report_id": "r", "task_id": "t", "fencing_token": lease.fencing_token, "evidence": ["log"]},
                lease_manager=manager,
                lease=lease,
                baseline=baseline,
                required_evidence=["log"],
            )
            self.assertTrue(result["valid"])
            with self.assertRaisesRegex(ValueError, "MISSING_EVIDENCE"):
                check_report_submission(
                    {"report_id": "r2", "task_id": "t", "fencing_token": lease.fencing_token},
                    lease_manager=manager,
                    lease=lease,
                    baseline=baseline,
                    required_evidence=["log"],
                )


if __name__ == "__main__":
    unittest.main()
