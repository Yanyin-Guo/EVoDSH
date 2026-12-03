// Independent implementation of the real Cordis Loader lifecycle.
// Execute in a digest-pinned admission image with the pinned DSH packages installed.
import { Context } from '@deepseek-ai/cordis';
import Loader from '@deepseek-ai/cordis-plugin-loader';
import SystemPrompt from '@deepseek-ai/dsh-system-prompt';
import SessionProjections from '@deepseek-ai/dsh-session-projection';
import { pathToFileURL } from 'node:url';

const [entry] = process.argv.slice(2);
if (!entry?.startsWith('/candidate/plugins/evolvable/') || entry.includes('..')) throw new Error('invalid candidate entry');
const ctx = new Context();
let loaded = false;
try {
  await ctx.plugin(SessionProjections);
  await ctx.plugin(SystemPrompt);
  await ctx.plugin(Loader);
  ctx.loader.internal = {version:'v2',import:async specifier => {
    if (specifier !== '@evodsh/admission-candidate') throw new Error('unexpected Loader import');
    return import(pathToFileURL(entry).href);
  }};
  await ctx.loader.create({id:'evodsh-admission',name:'@evodsh/admission-candidate',config:{}});
  await ctx.loader.await();
  loaded = [...ctx.loader.entries()].some(row=>row.options.id==='evodsh-admission');
  await ctx.systemPrompt.assemble();
  if (!loaded) throw new Error('candidate did not activate');
} finally { await ctx.fiber.dispose(); }
process.stdout.write(`EVODSH_LOADER=${JSON.stringify({schemaVersion:1,loaded,disposed:true})}\n`);
