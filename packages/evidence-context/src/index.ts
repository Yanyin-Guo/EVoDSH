import type { Context } from '@deepseek-ai/cordis';
import type {} from '@deepseek-ai/dsh-system-prompt';
import { compose, type ApprovedSkill } from './compose.js';

export const name = '@evodsh/evidence-context';
export const inject = ['systemPrompt'];
export interface Config { project: string; contextBudget: number; skills: ApprovedSkill[] }

export function apply(ctx: Context, config: Config): void {
  // Capture a validated, approved snapshot at session/profile creation; no online mutation.
  const snapshot = structuredClone(config.skills);
  ctx.systemPrompt.context({ name:'evodsh/approved-evidence',order:800,interpolate:false,
    text:()=>compose(snapshot,config.project,config.contextBudget) });
  // context() contributes user-role data; it does not replace native system instructions.
}
