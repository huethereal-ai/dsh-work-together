import asyncio, hashlib, json, uuid
from datetime import datetime, timezone
from pathlib import Path
from contextlib import asynccontextmanager
from mcp import ClientSession
from mcp.client.streamable_http import create_mcp_http_client, streamable_http_client

folder = Path(__file__).resolve().parent
request = json.loads((folder/'a-request.json').read_text())
url = 'https://8.137.163.206/mcp'

def utc(): return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

@asynccontextmanager
async def connect():
    cfg = {}
    for line in (Path.home()/'Downloads/credentials.env').read_text(encoding='utf-8-sig').splitlines():
        if '=' in line and not line.startswith('#'):
            k,v=line.split('=',1); cfg[k.strip().removeprefix('export ')]=v.strip().strip('\"\'')
    assert cfg['MCP_URL']==url and cfg['MCP_IDENTITY_ALIAS']=='A'
    async with create_mcp_http_client(headers={'Authorization':cfg['MCP_AUTHORIZATION']}) as http:
        async with streamable_http_client(url,http_client=http) as streams:
            async with ClientSession(streams[0],streams[1]) as s:
                await s.initialize(); yield s

async def call(s,name,args):
    r=await s.call_tool(name,args)
    body=r.structured_content or json.loads(r.content[0].text)
    with (folder/'a-events.jsonl').open('a',encoding='utf8') as f:
        f.write(json.dumps(dict(utc=utc(),name=name,isError=r.is_error,body=body))+'\n')
    if r.is_error: raise RuntimeError(str(body)[:500])
    print(name, list(body),flush=True);return body

async def main():
    args=dict(project_id=request['project_id'],base_knowledge_version=1,client_request_id=request['request_id'],idempotency_key=request['idempotency_key'],requirement=request['requirement'])
    async with connect() as s:
        a=await call(s,'task_submit_requirement',args); tid=a['task_id']; only={'task_id':tid}
        repeat=await call(s,'task_submit_requirement',args); assert repeat['task_id']==tid
        before=await call(s,'task_get_brief',only); ack=await call(s,'task_acknowledge',only)
    async with connect() as s:
        after=await call(s,'task_get_brief',only); status=await call(s,'task_get_status',only)
        assert before.get('brief',before.get('brief_id'))==after.get('brief',after.get('brief_id'))
        baseline=json.loads((folder.parent/'overseas-website-baseline-v1.json').read_text()); rows=[]
        for item in baseline['files']:
            name=item['file']; assert name in ('README.md','requirements.txt'); p=Path(r'D:\Overseas_Website')/name; assert not p.stat(follow_symlinks=False).st_file_attributes & 1024
            with p.open('rb') as f: actual=hashlib.file_digest(f,'sha256').hexdigest()
            rows.append(dict(file=name,actual_sha256=actual,expected_sha256=item['sha256'],match=actual==item['sha256']))
        differences=[r['file'] for r in rows if not r['match']]; reportfile=folder/'report-outbox.json'
        if not reportfile.exists():
            with reportfile.open('x') as f: json.dump(dict(task_id=tid,report_idempotency_key=str(uuid.uuid4()),report=dict(generated_at_utc=utc(),files=rows,differences=differences,conclusion='Both workspace fingerprints match knowledge v1.' if not differences else 'Fingerprint differences detected.')),f,indent=2)
        payload=json.loads(reportfile.read_text()); assert payload['task_id']==tid
        await call(s,'task_submit_report',payload)
    async with connect() as s:
        await call(s,'task_submit_report',payload); final=await call(s,'task_get_status',only); print(json.dumps(final)[:4500]);

if __name__=='__main__': asyncio.run(main())
