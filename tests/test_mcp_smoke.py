import unittest

from mapc.mcp_server import MapcService, build_server


class McpSmokeTests(unittest.TestCase):
    def test_service_smoke_and_audit(self):
        service = MapcService("AGENT")
        device = service.call("get_device_status")
        self.assertEqual(device["status"], "online")
        projects = service.call("list_local_projects")
        self.assertEqual(projects["items"][0]["project_id"], "local-demo")
        self.assertEqual(service.audit[-1]["outcome"], "success")

    def test_server_registers_first_batch_tools(self):
        server = build_server(MapcService("AGENT"))
        names = {tool.name for tool in server._tool_manager.list_tools()}
        self.assertTrue({"get_device_status", "list_local_projects", "get_project_summary", "submit_development_request",
                         "get_task_status", "get_development_brief", "submit_execution_report"}.issubset(names))
