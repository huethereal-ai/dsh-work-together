"""Offline Phase 1 acceptance. Run with Python 3 and jsonschema >= 4.18."""
import json
import re
from pathlib import Path
from jsonschema import Draft202012Validator as Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[3]
CATALOG = {p.name: json.loads(p.read_text(encoding='utf8')) for p in (ROOT / 'contracts').glob('*.json')}
DOMAIN = CATALOG['domain.schema.json']
TOOLS = CATALOG['mcp-tools.json']['roles']
API = CATALOG['openapi.json']
EXPECTED = {
    'AGENT': 'get_device_status list_local_projects scan_project get_project_summary sync_project_knowledge submit_development_request get_task_status get_development_brief submit_execution_report request_task_review sync_knowledge_update',
    'CLOUD': 'list_devices get_device_details list_projects get_project_knowledge compare_project_versions analyze_development_request generate_development_brief dispatch_task get_task_status review_execution_report update_project_knowledge get_audit_history',
}
ROUTES = '''POST /devices/register
POST /devices/heartbeat
GET /devices/me
POST /projects/register
POST /projects/knowledge/sync
GET /projects/{id}/knowledge
POST /tasks
GET /tasks
GET /tasks/{id}
GET /tasks/{id}/brief
POST /tasks/{id}/ack
POST /tasks/{id}/report
POST /tasks/{id}/review
GET /projects/{id}/knowledge/versions
POST /projects/{id}/knowledge/updates
POST /tasks/{id}/context
POST /tasks/{id}/lease'''.splitlines()
EXPECTED_OPERATIONS = {
    'POST /devices/register': 'registerDevice', 'POST /devices/heartbeat': 'heartbeat',
    'GET /devices/me': 'getMe', 'POST /projects/register': 'registerProject',
    'POST /projects/knowledge/sync': 'syncKnowledge', 'GET /projects/{id}/knowledge': 'readKnowledge',
    'POST /tasks': 'createTask', 'GET /tasks': 'listAssigned', 'GET /tasks/{id}': 'readTask',
    'GET /tasks/{id}/brief': 'readBrief', 'POST /tasks/{id}/ack': 'acceptBrief',
    'POST /tasks/{id}/report': 'submitReport', 'POST /tasks/{id}/review': 'requestReview',
    'GET /projects/{id}/knowledge/versions': 'listVersions', 'POST /projects/{id}/knowledge/updates': 'updateKnowledge',
    'POST /tasks/{id}/context': 'provideContext', 'POST /tasks/{id}/lease': 'renewLease',
}
BASE_ERROR_CODES = {'INVALID_CREDENTIALS', 'FORBIDDEN', 'NOT_FOUND', 'VALIDATION_ERROR', 'RATE_LIMITED', 'SERVICE_UNAVAILABLE'}
WRITE_ERROR_CODES = BASE_ERROR_CODES | {'INVALID_JSON', 'PAYLOAD_TOO_LARGE', 'IDEMPOTENCY_CONFLICT'}
CONFLICT_CODES = {'STALE_REVISION', 'STALE_BASELINE', 'LEASE_LOST', 'INVALID_TRANSITION'}


def resolve_refs(value, file):
    if isinstance(value, list):
        return sum(resolve_refs(child, file) for child in value)
    if not isinstance(value, dict):
        return 0
    if '$ref' in value:
        filename, pointer = value['$ref'].split('#')
        target = CATALOG[filename or file]
        for key in pointer.lstrip('/').split('/'):
            target = target[key]
    return int('$ref' in value) + sum(resolve_refs(child, file) for child in value.values())


def validator(schema):
    local = json.loads(json.dumps(schema).replace('domain.schema.json#', '#'))
    local['$defs'] = DOMAIN['$defs']
    Validator.check_schema(local)
    return Validator(local, format_checker=FormatChecker())


def main():
    refs = sum(resolve_refs(value, name) for name, value in CATALOG.items())
    assert not __debug__ is False, 'Run without -O'
    assert set(TOOLS) == set(EXPECTED)
    for role, tools in TOOLS.items():
        assert sorted(t['name'] for t in tools) == sorted(EXPECTED[role].split())
        for tool in tools:
            assert tool['description'].strip() and tool['scope'].strip()
            assert tool['errorCodes'] == sorted(tool['errorCodes'])
            assert set(tool['errorCodes']) >= BASE_ERROR_CODES
            if tool['annotations']['readOnlyHint']:
                assert set(tool['errorCodes']) == BASE_ERROR_CODES
            else:
                assert WRITE_ERROR_CODES <= set(tool['errorCodes'])
            assert tool['inputSchema']['additionalProperties'] is False
            validator(tool['inputSchema'])
            validator(tool['outputSchema'])
            print(role, tool['name'], tool['scope'], '->', tool['outputSchema']['$ref'].split('/')[-1])
    message_types = []
    operations = set()
    operation_ids = set()
    for path, verbs in API['paths'].items():
        for verb, op in verbs.items():
            route = verb.upper() + ' ' + path
            operations.add(route)
            operation_ids.add(op['operationId'])
            assert EXPECTED_OPERATIONS[route] == op['operationId']
            assert op.get('security', API['security']) and op['x-scope']
            assert op['x-error-codes']
            declared_codes = set(op['x-error-codes'])
            response_codes = set()
            for status, response in op['responses'].items():
                if status.isdigit() and status.startswith(('4', '5')):
                    schema = response['content']['application/json']['schema']
                    response_codes.update(code for item in schema.get('allOf', []) for code in item.get('properties', {}).get('code', {}).get('enum', []))
            assert declared_codes == response_codes
            assert BASE_ERROR_CODES <= declared_codes
            if verb == 'get':
                assert declared_codes == BASE_ERROR_CODES
            else:
                assert WRITE_ERROR_CODES <= declared_codes
            if op['operationId'] in {'acceptBrief', 'submitReport', 'requestReview', 'updateKnowledge', 'provideContext', 'renewLease'}:
                assert CONFLICT_CODES & declared_codes
            headers = [API['components']['parameters'][x['$ref'].split('/')[-1]] for x in op['parameters'] if '$ref' in x]
            assert {x['name'] for x in headers if x['required']} == {'X-MAPC-Key-Id', 'X-MAPC-Timestamp', 'X-MAPC-Nonce', 'X-MAPC-Signature'}
            assert any(key.startswith('2') for key in op['responses'])
            assert op['responses']['default']['content']['application/json']['schema']['$ref'].endswith('/Error')
            if verb == 'post':
                schema = op['requestBody']['content']['application/json']['schema']
                assert schema['properties']['message_type']['const'] == op['operationId']
                message_types.append(schema)
    assert set(ROUTES) == operations
    assert operation_ids == set(EXPECTED_OPERATIONS.values())
    api_doc = (ROOT / 'API_SPEC.md').read_text(encoding='utf8')
    for route, operation_id in EXPECTED_OPERATIONS.items():
        method, path = route.split(' ', 1)
        assert f'|{method}|`{path}`|{operation_id}|' in api_doc
    mcp_doc = (ROOT / 'MCP_INTERFACE.md').read_text(encoding='utf8')
    for role, tools in TOOLS.items():
        for tool in tools:
            assert f'|{role}|`{tool["name"]}`|' in mcp_doc
    assert message_types == CATALOG['message.schema.json']['oneOf']
    sample = json.loads(re.search(r'```json\n(.*?)\n```', (ROOT / 'API_SPEC.md').read_text(encoding='utf8'), re.S)[1])
    message = validator(CATALOG['message.schema.json'])
    assert message.is_valid(sample)
    for override in [dict(message_id='msg-001'), dict(extra='x'), dict(payload={'status':'invalid'})]:
        assert not message.is_valid(dict(sample, **override))
    for name, case in [('Test',dict(name='unit', result='not_run', evidence_ids=[])), ('Path','../outside'), ('Fact',dict(key='x',component='x',statement='x',confidence='confirmed',evidence=[]))]:
        assert not validator({'$ref':'#/$defs/'+name}).is_valid(case)
    lifecycle = CATALOG['task-lifecycle.json']
    reached = {lifecycle['initial']}
    for _ in DOMAIN['$defs']['State']['enum']:
        reached.update(r['target'] for r in lifecycle['transitions'] if r['source'] in reached)
    assert reached == set(DOMAIN['$defs']['State']['enum'])
    assert not any(r['source'] in lifecycle['terminal'] for r in lifecycle['transitions'])
    print(f'PASS: {refs} references; 23 tools; {len(operations)} routes; {len(message_types)} POST; {len(reached)} reachable states')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run without -O so assertions execute')
    main()
