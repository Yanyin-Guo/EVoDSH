import {test} from 'node:test';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createElement} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {makeHandler} from '../packages/evolution-ui/lib/index.js';
import {EvolutionPanel} from '../dist/packages/evolution-ui/src/client/Panel.js';
import {estimateTurn} from '../dist/packages/evolution-ui/src/cost.js';

test('turn cost counts disjoint native cache buckets and refuses missing pricing or accounting',()=>{
 const usage={uncachedInputTokens:600,cacheReadTokens:400,cacheWriteTokens:0,outputTokens:100,totalTokens:1100,routes:[{provider:'evodsh-budget',model:'deepseek-flash'}]};
 assert.ok(Math.abs(estimateTurn(usage)-.0003024)<1e-12);
 assert.ok(Math.abs(estimateTurn({...usage,cacheReadTokens:undefined,cacheWriteTokens:undefined})-.0003024)<1e-12);
 assert.equal(estimateTurn({...usage,routes:[{provider:'openai',model:'unknown'}]}),null);
 assert.equal(estimateTurn({...usage,totalTokens:1}),null);
 assert.equal(estimateTurn({...usage,cacheWriteTokens:20}),null);
});

const signal=new AbortController().signal;
const peer={principal:{kind:'owner'}};
test('native query handler rejects non-owners and invalid identifiers before execution',async()=>{
 let calls=0;const handler=makeHandler(async()=>{calls++;return {runs:[]}});
 assert.equal((await handler('catalog',{},signal,{principal:{kind:'guest'}})).ok,false);
 assert.equal((await handler('detail',{id:'../../etc/passwd'},signal,peer)).ok,false);
 assert.equal((await handler('catalog',{id:'--state-dir=/tmp'},signal,peer)).ok,false);
 assert.equal((await handler('promote',{},signal,peer)).ok,false);
 assert.equal(calls,0);
 assert.deepEqual(await handler('catalog',{},signal,peer),{ok:true,value:{runs:[]}});
 assert.equal(calls,1);
});
test('native React panel renders real completed experiment data inside its own scoped region',()=>{
 const data=JSON.parse(execFileSync(process.env.EVODSH_PYTHON||'python3',['scripts/query_dashboard.py','--state-dir','.evodsh','detail','demo'],{encoding:'utf8'}));
 const api={catalog:async()=>({runs:[]}),detail:async()=>data,evidence:async()=>null};
 const html=renderToStaticMarkup(createElement(EvolutionPanel,{api,initialData:data}));
 assert.match(html,/进化实验/);assert.match(html,/100%/);assert.match(html,/112 \/ 128/);
 assert.match(html,/已接受/);assert.match(html,/context-policy/);
 assert.doesNotMatch(html,/<iframe/);assert.doesNotMatch(html,/<nav/);
});

test('browser artifact follows the actual DSH deferred ModuleLoader factory contract',async()=>{
 const {readFileSync}=await import('node:fs');const {runInNewContext}=await import('node:vm');const {createRequire}=await import('node:module');
 let registration;runInNewContext(readFileSync('packages/evolution-ui/lib/client.js','utf8'),{window:{__ModuleLoader__:{load:r=>{registration=r}}}});
 assert.equal(registration.id,'@evodsh/evolution-ui');
 const exports=registration.factory(createRequire(import.meta.url));
 assert.equal(typeof exports.apply,'function');assert.equal(exports.PANEL_ID,'evodsh-evolution');
});

test('Gyy branding replaces display titles and favicon while preserving the session title',async()=>{
 const {brandIndexHtml,brandedDocumentTitle,PIG_DATA_URI}=await import('../dist/packages/evolution-ui/src/branding.js');
 assert.equal(brandedDocumentTitle('DeepSeek Harness'),'Gyy · EvoDSH');
 assert.equal(brandedDocumentTitle('修复一个 Bug — DeepSeek Harness'),'修复一个 Bug — Gyy · EvoDSH');
 assert.equal(brandedDocumentTitle('Review DeepSeek Harness code — DeepSeek Harness'),'Review DeepSeek Harness code — Gyy · EvoDSH');
 const html=brandIndexHtml('<html><head><title>DeepSeek Harness</title><link rel="icon" href="/whale.ico"></head><body>content</body></html>');
 assert.match(html,/<title>Gyy · EvoDSH<\/title>/);assert.doesNotMatch(html,/whale.ico/);
 assert.ok(html.includes(PIG_DATA_URI));assert.match(html,/name="author" content="Gyy"/);
});
test('Gyy brand name and pig mark render accessible locally bundled artwork',async()=>{
 const {GyyBrandName,GyyPigMark}=await import('../dist/packages/evolution-ui/src/client/Brand.js');
 const html=renderToStaticMarkup(createElement('div',null,createElement(GyyPigMark,{size:32}),createElement(GyyBrandName)));
 assert.match(html,/EvoDSH/);assert.match(html,/Gyy/);assert.match(html,/data:image\/svg\+xml/);
 assert.doesNotMatch(html,/src="https?:/);assert.match(html,/width="32"/);
});
