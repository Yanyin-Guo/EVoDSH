import type { Context } from '@deepseek-ai/cordis';
import type {} from '@deepseek-ai/dsh-session';
import { EvidenceArchive } from './archive.js';

export const name = '@evodsh/trace-recorder';
export const inject = ['sessions'];
export interface Config { inbox: string; runId: string; taskId: string; harnessVersion: string }

export function apply(ctx: Context, config: Config): void {
  const archive = new EvidenceArchive(config.inbox,config.runId,config.taskId,config.harnessVersion);
  // Persist committed events only; transient agent streams would duplicate these.
  ctx.on('session/event',(session,event)=> { archive.record(String(session.id),event); });
}
