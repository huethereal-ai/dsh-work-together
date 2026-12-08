// Test-only overlay plugin. Dispatch through the same executor used by headless.
export const inject = ['tools'];
export function apply(ctx) {
  ctx.on('agent/pre-step', async ({agent, signal}) => {
    for (const ns of ['phase1stdio', 'phase1http']) {
      const name = `mcp__${ns}__ping`;
      const discovered = ctx.tools.schemas(agent).some(schema => schema.name === name);
      const {results} = await ctx.tools.execute({agent, signal, calls: [
        {type: 'tool-call', name, id: `test-${ns}`, arguments: '{}'}
      ]});
      console.log('PHASE1', JSON.stringify({name, discovered, results}));
    }
    // End this synthetic turn before the model provider is contacted.
    return {kind: 'reject'};
  });
}
