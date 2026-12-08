import unittest
from mapc import Database, Repository, Services
from mapc.knowledge import KnowledgeRepository
from mapc.workflow import WorkflowService, ReviewDecision


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.db = Database(":memory:")
        self.services = Services(Repository(self.db))
        self.services.register_device({"device_id": "d1", "name": "Laptop"})
        self.services.create_project({"project_id": "p1", "name": "Demo"})
        self.services.create_task({"task_id": "t1", "project_id": "p1", "device_id": "d1", "requirement": "build"})
        self.workflow = WorkflowService(Repository(self.db), KnowledgeRepository(self.db))

    def test_brief_partitions_and_version(self):
        brief = self.workflow.generate_brief("t1", facts=["f"], recommendations=["r"], unknowns=["u"])
        self.assertEqual(brief["knowledge_version"], 0)
        self.assertEqual(set(("facts", "recommendations", "unknowns")), set(brief) & {"facts", "recommendations", "unknowns"})

    def test_report_guards_and_approval_update(self):
        report = self.workflow.submit_execution_report({"report_id": "r1", "task_id": "t1", "project_id": "p1", "device_id": "d1", "fencing_token": 3, "output": "ok"}, expected_revision=0, fencing_token=3)
        self.assertEqual(report["validation_status"], "VALID")
        with self.assertRaises(ValueError):
            self.workflow.validate_execution_report({"report_id": "r2", "task_id": "t1", "project_id": "p1", "device_id": "d1", "fencing_token": 3}, expected_revision=1, fencing_token=3)
        self.workflow.review_report("r1", ReviewDecision.APPROVED)
        version = self.workflow.update_knowledge_after_approval("r1", [{"document_id": "d", "content": "learned"}])
        self.assertEqual(version["version"], 1)

    def test_approval_required(self):
        self.workflow.submit_execution_report({"report_id": "r1", "task_id": "t1", "project_id": "p1", "device_id": "d1", "fencing_token": 1}, expected_revision=0, fencing_token=1)
        with self.assertRaises(ValueError): self.workflow.update_knowledge_after_approval("r1", [])


if __name__ == "__main__":
    unittest.main()
