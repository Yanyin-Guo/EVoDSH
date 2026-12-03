// Bake into /opt/evodsh/worker.mjs; run within the Harbor task environment.
import { readFileSync, mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { runTask } from './dist/packages/dsh-adapter/src/index.js';

const [requestFile]=process.argv.slice(2);
if (!/^\/tmp\/evodsh-request-[a-f0-9]{32}\.json$/.test(requestFile || '')) throw new Error('invalid request path');
const {instruction,requestId}=JSON.parse(readFileSync(requestFile,'utf8'));
if (typeof instruction!=='string' || !/^[a-f0-9]{32}$/.test(requestId)) throw new Error('invalid request');
const config=JSON.parse(readFileSync('/opt/evodsh/experiment.json','utf8'));
const directory=join('/tmp/evodsh',requestId);mkdirSync(directory,{recursive:true});
await runTask({...config,prompt:instruction,runId:requestId,taskId:requestId,
  cwd:config.workspace,dshHome:join(directory,'dsh-home'),inbox:join(directory,'inbox'),
  // Candidate receives gateway routing ONLY; no provider API keys.
  env:{PATH:process.env.PATH,HOME:directory,...config.gatewayEnvironment}});
