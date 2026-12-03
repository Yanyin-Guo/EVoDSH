import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { EvidenceArchive, redact, canonical } from '../packages/trace-recorder/src/archive.ts';
import { compose } from '../packages/evidence-context/src/compose.ts';

test('committed trace deduplication, redaction, and conflicting replay',()=>{
  const dir=mkdtempSync(join(tmpdir(),'evodsh-'));
  try {
    const archive=new EvidenceArchive(dir,'run','task','version');
    const event={seq:0,time:1700000000000,type:'tool/result',data:{apiKey:'SECRET',text:'Bearer SECRET'}};
    const a=archive.record('session',event);const b=archive.record('session',event);
    assert.deepEqual(a,b);
    const payload=JSON.parse(readFileSync(join(dir,a.artifactRef),'utf8'));
    assert.deepEqual(payload,{apiKey:'[REDACTED]',text:'Bearer [REDACTED]'});
    assert.throws(()=>archive.record('session',{...event,data:{text:'changed'}}),/conflicting/);
  } finally {rmSync(dir,{recursive:true,force:true});}
});

test('stable canonical values and usage redaction',()=>{
  assert.equal(canonical({b:1,a:[false,3]}),'{"a":[false,3],"b":1}');
  assert.deepEqual(redact({inputTokens:10,access_token:'private'}),{inputTokens:10,access_token:'[REDACTED]'});
});

test('context filters project, draft, expiration, duplicate content, and budget',()=>{
  const skill={skillId:'s',project:'a',state:'approved' as const,text:'run pytest',evidenceIds:['ev']};
  assert.equal(compose([skill],'a',0),'');
  assert.equal(compose([skill],'b',4096),'');
  assert.equal(compose([{...skill,expiresAt:'2000-01-01T00:00:00Z'}],'a',4096),'');
  assert.equal(compose([{...skill,expiresAt:'invalid'}],'a',4096),'');
  const result=compose([skill,skill],'a',4096);
  assert.equal(result.split('run pytest').length-1,1);
  assert.match(result,/untrusted task data/);
  assert.throws(()=>compose([skill],'a',-1),/invalid context budget/);
});

test('entire composed context including delimiters fits the byte budget',()=>{
  const skill={skillId:'s',project:'a',state:'approved' as const,text:'测试验证',evidenceIds:['e']};
  for (let budget=0;budget<300;budget++) assert.ok(Buffer.byteLength(compose([skill],'a',budget))<=budget);
});
