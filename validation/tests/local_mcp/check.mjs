import {readFile} from 'node:fs/promises';
import {setTimeout as sleep} from 'node:timers/promises';
export const inject = ['tools'];
export function apply(ctx) {
  ctx.on('agent/pre-step', async ({agent, signal}) => {
    const log = (id, details) => console.log('LOCAL_MCP', JSON.stringify({utc:new Date().toISOString(), id, ...details}));
    async function call(id, tool, args={}, sig=signal) {
      const name = `mcp__localfixture__${tool}`;
      const start = Date.now();
      try {
        const batch = await ctx.tools.execute({agent, signal:sig, calls:[{type:'tool-call',id,name,arguments:JSON.stringify(args)}]});
        const result = batch.results[0]?.result;
        log(id, {name, elapsedMs:Date.now()-start, result});
        return result;
      } catch (e) { log(id, {name,elapsedMs:Date.now()-start,thrown:e.message}); }
    }
    await call('MCP-01','integer',{value:'not-an-integer'});
    await call('MCP-02','fail');
    const controller = new AbortController();
    const pending = call('MCP-03','slow',{},controller.signal);
    for (let n=0;n<80;n++) {
      if ((await readFile(process.env.LOCAL_MCP_JOURNAL,'utf8')).includes('slow-start')) break;
      await sleep(50);
    }
    log('MCP-03-abort',{});
    controller.abort();
    await pending;
    await sleep(8500); // Give the server time to record natural completion if abort was local only.
    await call('MCP-04-before','instance');
    await call('MCP-04-exit','stop_fixture');
    for(let n=0;n<20;n++) {
      await sleep(500);
      if ((await call(`MCP-04-retry-${n+1}`,'instance'))?.isError===false) break;
    }
    return {kind:'reject'};
  });
}
