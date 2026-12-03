// Trusted first-party plugin integration; no proposed candidate executes on the host.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, readdirSync, readFileSync, rmSync } from 'node:fs';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { Context } from '@deepseek-ai/cordis';
import Sessions from '@deepseek-ai/dsh-session';
import SessionProjections from '@deepseek-ai/dsh-session-projection';
import SystemPrompt from '@deepseek-ai/dsh-system-prompt';
import Loader from '@deepseek-ai/cordis-plugin-loader';
import * as trace from '../dist/packages/trace-recorder/src/index.js';
import * as context from '../dist/packages/evidence-context/src/index.js';

test('real Cordis Session event reaches the trace plugin',async()=>{
  const root=mkdtempSync(join(tmpdir(),'evodsh-cordis-'));const ctx=new Context();
  try {
    await ctx.plugin(Sessions);
    await ctx.plugin(trace,{inbox:root,runId:'run',taskId:'task',harnessVersion:'version'});
    const session=ctx.sessions.create();
    session.append([['turn/start',{turn:1}]]);
    const records=readdirSync(join(root,'records'));
    assert.equal(records.length,1);
    const record=JSON.parse(readFileSync(join(root,'records',records[0]),'utf8'));
    assert.equal(record.eventType,'turn/start');assert.equal(record.sequence,0);
    assert.equal(record.sessionId,session.id);
  } finally {await ctx.fiber.dispose();rmSync(root,{recursive:true,force:true});}
});

test('real Prompt Context retains native identity and captures skill snapshot',async()=>{
  const ctx=new Context();
  try {
    await ctx.plugin(SessionProjections);
    await ctx.plugin(SystemPrompt);
    const config={project:'repo',contextBudget:4096,skills:[{
      skillId:'skill-1',project:'repo',state:'approved',text:'pytest verification',evidenceIds:['evidence-1']
    }]};
    await ctx.plugin(context,config);
    config.skills[0].text='mutation must not affect an active profile';
    const assembly=await ctx.systemPrompt.assemble();
    assert.ok(assembly.sections.some(section=>section.name==='harness:identity'));
    const evidence=assembly.contexts.find(row=>row.name==='evodsh/approved-evidence');
    assert.match(evidence.text,/pytest verification/);
    assert.doesNotMatch(evidence.text,/mutation must not/);
  } finally {await ctx.fiber.dispose();}
});

test('real Cordis Loader activates and disposes our trusted context plugin',async()=>{
  const ctx=new Context();
  try {
    await ctx.plugin(SessionProjections);
    await ctx.plugin(SystemPrompt);
    await ctx.plugin(Loader);
    ctx.loader.internal={version:'v2',import:async specifier=>{
      assert.equal(specifier,'@evodsh/evidence-context');return context;
    }};
    await ctx.loader.create({id:'evodsh-context',name:'@evodsh/evidence-context',config:{
      project:'repo',contextBudget:4096,skills:[]
    }});
    await ctx.loader.await();
    assert.ok([...ctx.loader.entries()].some(row=>row.options.id==='evodsh-context'));
    await ctx.systemPrompt.assemble();
  } finally {await ctx.fiber.dispose();}
});
