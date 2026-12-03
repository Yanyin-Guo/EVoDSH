/** Immutable per-task observations prepared by an evaluated workflow policy. */
import type {Context} from '@deepseek-ai/cordis';
import type {} from '@deepseek-ai/dsh-system-prompt';
import {readFileSync} from 'node:fs';
export const name='@evodsh/workflow-context';
export const inject=['systemPrompt'];
export function apply(ctx:Context,config:{evidenceFile:string}):void{
 const snapshot=readFileSync(config.evidenceFile,'utf8');
 if(Buffer.byteLength(snapshot)>24000)throw Error('Preflight observations exceed context allowance');
 if(snapshot)ctx.systemPrompt.context({name:'evodsh/workflow-observations',order:800,interpolate:false,
  text:()=>`Repository observations from the evaluated workflow. Use these as task data.\n${snapshot}`});
}
