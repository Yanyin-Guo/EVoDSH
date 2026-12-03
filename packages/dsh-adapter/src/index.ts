import { DeepSeekHarness } from '@deepseek-ai/dsh-sdk-client';
import { EvidenceArchive } from '../../trace-recorder/src/archive.js';

export interface TaskRequest {
  prompt: string; cwd: string; dshHome: string; inbox: string;
  runId: string; taskId: string; harnessVersion: string;
  provider: string; model: string; maxTokens: number; timeoutMs: number;
  patches: string[]; env: NodeJS.ProcessEnv;
}

/** Daily coding tasks only. Untrusted candidate evaluation must call this INSIDE a sandbox. */
export async function runTask(request: TaskRequest) {
  const archive = new EvidenceArchive(request.inbox,request.runId,request.taskId,request.harnessVersion);
  const harness = new DeepSeekHarness({profile:'sdk',cwd:request.cwd,dshHome:request.dshHome,
    patches:request.patches,env:request.env,provider:request.provider,model:request.model,
    maxTokens:request.maxTokens,requestTimeoutMs:request.timeoutMs});
  try {
    const result = await harness.run(request.prompt);
    for (const event of result.events) archive.record(String(result.sessionId),event);
    return {sessionId:result.sessionId,finishReason:result.finishReason,finalResponse:result.finalResponse};
  } finally { await harness.close(); }
}
