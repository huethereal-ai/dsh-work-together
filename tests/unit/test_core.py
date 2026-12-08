import tempfile, unittest
from pathlib import Path
from mapc import Database, Repository, Services, TaskState, InvalidTransition, IdempotencyConflict, transition

class CoreTests(unittest.TestCase):
    def setUp(self): self.db=Database(":memory:"); self.s=Services(Repository(self.db))
    def test_state_machine(self):
        self.assertEqual(transition(None,"createTask"),TaskState.CREATED)
        self.assertEqual(transition("CREATED","analyze_development_request"),TaskState.ANALYZING)
        with self.assertRaises(InvalidTransition): transition("COMPLETED","cancel")
    def test_entities_task_and_revision(self):
        self.s.register_device({"device_id":"dev-1","name":"Laptop"})
        self.s.create_project({"project_id":"p-1","name":"Demo","component":"core"})
        task=self.s.create_task({"task_id":"t-1","project_id":"p-1","device_id":"dev-1","requirement":"x"},idempotency_key="k")
        self.assertEqual(task["state"],"CREATED")
        task=self.s.transition_task("t-1","analyze_development_request",expected_revision=0)
        self.assertEqual((task["state"],task["revision"]),("ANALYZING",1))
    def test_idempotency_replay_and_conflict(self):
        self.s.register_device({"device_id":"dev-1","name":"Laptop"}); self.s.create_project({"project_id":"p-1","name":"Demo"})
        request={"task_id":"t-1","project_id":"p-1","device_id":"dev-1","requirement":"x"}
        first=self.s.create_task(request,idempotency_key="same")
        self.assertEqual(first,self.s.create_task(request,idempotency_key="same"))
        request["requirement"]="changed"
        with self.assertRaises(IdempotencyConflict): self.s.create_task(request,idempotency_key="same")

if __name__ == "__main__": unittest.main()
