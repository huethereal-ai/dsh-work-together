import { access, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';
export const inject = ['tools'];
export function apply(ctx) {
  ctx.on('agent/pre-step', async ({agent, signal}) => {
    const client = process.env.P1_CLIENT;
    const marker = c => join(process.env.P1_BARRIER, `${c}.ready`);
    const name = 'mcp__cloudloop__ping';
    const discovered = ctx.tools.schemas(agent).some(s => s.name === name);
    if (!discovered) throw Error('Tool missing');
    await writeFile(marker(client), '', {flag:'wx'});
    const deadline = Date.now() + 30000;
    while (!(await access(marker(client === 'A' ? 'B' : 'A')).then(() => true, () => false))) {
      if (Date.now() > deadline) throw Error('Peer discovery timed out');
      await delay(50);
    }
    const call = {type:'tool-call', id:`p1-multi-${client}`, name, arguments:'{}'};
    const {results} = await ctx.tools.execute({agent, signal, calls:[call]});
    console.log('MULTI_EVIDENCE', JSON.stringify({client, pid:process.pid, utc:new Date().toISOString(), discovered, peerReady:true, call, results}));
    return {kind:'reject'};
  });
}
