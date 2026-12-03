import { readFileSync } from 'node:fs';
import { resolve, join } from 'node:path';
import { randomUUID } from 'node:crypto';
import { runTask } from './index.js';

// Request config arrives on stdin, so neither prompts nor credentials enter argv logs.
const input = JSON.parse(readFileSync(0,'utf8')) as {
  prompt:string; profile:'baseline'|'enhanced'; project:string; stateDir:string;
  provider:string; model:string; patches:string[]; maxTokens:number; timeoutMs:number;
};
const session = randomUUID();
const result = await runTask({prompt:input.prompt,cwd:resolve(input.project),
  dshHome:join(resolve(input.stateDir),'sessions',session,'dsh-home'),
  inbox:join(resolve(input.stateDir),'inbox',session),runId:session,taskId:'interactive',
  harnessVersion:`dsh-841f76d3+${input.profile}`,provider:input.provider,model:input.model,
  maxTokens:input.maxTokens,timeoutMs:input.timeoutMs,patches:input.patches,env:process.env});
process.stdout.write(JSON.stringify(result)+'\n');
