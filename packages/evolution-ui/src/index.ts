/** Host half: owner-only inspection and a bounded, zero-API local RSI experiment. */
import type { Context } from '@deepseek-ai/cordis';
import type { HostConnectionHandle, ConnectionRpcHandler } from '@deepseek-ai/dsh-client-connection';
import z from '@deepseek-ai/schemastery';
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import { isAbsolute, join } from 'node:path';
import {brandIndexHtml} from './branding.js';
import {readFile} from 'node:fs/promises';
import {randomUUID} from 'node:crypto';

export const name='@evodsh/evolution-ui';
export const inject=['connection'];
export const Config=z.object({projectRoot:z.string().required(),stateDirectory:z.string().required(),python:z.string().required()});
export interface PluginConfig {projectRoot:string;stateDirectory:string;python:string}
const execute=promisify(execFile);
export type Query=(operation:'catalog'|'detail'|'evidence',id:string|undefined,signal:AbortSignal)=>Promise<unknown>;

export function makeHandler(query:Query):ConnectionRpcHandler {
 return async(endpoint,payload,signal,peer)=>{
  if(peer.principal.kind!=='owner')return {ok:false,error:{code:'forbidden',message:'Only the DSH owner may inspect RSI experiments.',details:{}}};
  try{
   if(!['catalog','detail','evidence'].includes(endpoint))throw Error('Unknown RSI endpoint');
   if(payload===null||typeof payload!=='object'||Array.isArray(payload))throw Error('Expected request object');
   const record=payload as Record<string,unknown>;
   if(Object.keys(record).some(k=>k!=='id'))throw Error('Unexpected request fields');
   if(endpoint==='catalog'&&Object.keys(record).length)throw Error('Catalog accepts no arguments');
   const id=record.id;
   if(endpoint!=='catalog'&&(typeof id!=='string'||!(/^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$/).test(id)))throw Error('Invalid record identifier');
   signal.throwIfAborted();
   return {ok:true,value:await query(endpoint as 'catalog'|'detail'|'evidence',typeof id==='string'?id:undefined,signal)};
  }catch(error){return {ok:false,error:{code:'evodsh/query-failed',message:error instanceof Error?error.message:'Query failed',details:{}}}}
 };
}
export function apply(ctx:Context,config:PluginConfig):void {
 if(!isAbsolute(config.projectRoot)||!isAbsolute(config.stateDirectory)||!isAbsolute(config.python))throw Error('EvoDSH paths must be absolute trusted configuration');
 const connection=ctx.get('connection') as unknown as HostConnectionHandle;
 ctx.inject(['webServer'],webCtx=>{
  const server=webCtx.get('webServer') as unknown as {tapIndex(transform:(html:string)=>string):()=>void};
  webCtx.effect(()=>server.tapIndex(brandIndexHtml),'evodsh: Gyy product title and pig favicon');
 });
 const handler=makeHandler(async(operation,id,signal)=>{
  const args=[join(config.projectRoot,'scripts/query_dashboard.py'),'--state-dir',config.stateDirectory,operation,...id?[id]:[]];
  const {stdout}=await execute(config.python,args,{cwd:config.projectRoot,timeout:15000,maxBuffer:16*1024*1024,signal,
   env:{PATH:process.env.PATH,PYTHONIOENCODING:'utf-8',PYTHONNOUSERSITE:'1'}});
  return JSON.parse(stdout);
 });
 const runtimeHandler:ConnectionRpcHandler=async(_endpoint,payload,_signal,peer)=>{
  if(peer.principal.kind!=='owner')return {ok:false,error:{code:'forbidden',message:'Owner access required',details:{}}};
  if(payload===null||typeof payload!=='object'||Array.isArray(payload)||Object.keys(payload).length)return {ok:false,error:{code:'invalid-input',message:'Expected empty object',details:{}}};
  try{
   const read=async(path:string,fallback:string)=>{try{return await readFile(path,'utf8')}catch(e){if((e as NodeJS.ErrnoException).code==='ENOENT')return fallback;throw e}};
   const ledger=await read(join(config.stateDirectory,'live/usage.jsonl'),'');
   if(ledger.length>4*1024*1024)throw Error('Gateway ledger exceeds inspection limit');
   const records=new Map<string,unknown>();
   for(const line of ledger.trim().split('\n').filter(Boolean)){const row=JSON.parse(line);records.set(row.id,row)}
   const budget=JSON.parse(await read(join(config.stateDirectory,'live/status.json'),'null'));
   return {ok:true,value:{receipts:[...records.values()],budget}};
  }catch{return {ok:false,error:{code:'usage-read-failed',message:'Cannot read local gateway receipts',details:{}}}}
 };
 const studyHandler:ConnectionRpcHandler=async(_endpoint,payload,_signal,peer)=>{
  if(peer.principal.kind!=='owner')return {ok:false,error:{code:'forbidden',message:'Owner access required',details:{}}};
  if(!payload||typeof payload!=='object'||Array.isArray(payload)||Object.keys(payload).length)return {ok:false,error:{code:'invalid-input',message:'Expected empty object',details:{}}};
  try{
   const raw=await readFile(join(config.stateDirectory,'coding-study/report.json'),'utf8');
   if(raw.length>4*1024*1024)throw Error('Report exceeds limit');
   return {ok:true,value:JSON.parse(raw)};
  }catch{return {ok:false,error:{code:'study/unavailable',message:'尚未导入 RSI 服务修复记录',details:{}}}};
 };
 let labRunning=false;
 const labHandler:ConnectionRpcHandler=async(endpoint,payload,signal,peer)=>{
  if(peer.principal.kind!=='owner')return {ok:false,error:{code:'forbidden',message:'Owner access required',details:{}}};
  try{
   const operation=endpoint.slice('evodsh-lab/'.length);
   if(!payload||typeof payload!=='object'||Array.isArray(payload))throw Error('Expected request object');
   const row=payload as Record<string,unknown>;
   if(operation==='detail'){
    if(Object.keys(row).length!==1||typeof row.id!=='string'||!(/^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$/).test(row.id))throw Error('Invalid lab identifier');
   }else if(Object.keys(row).length)throw Error('This operation accepts no arguments');
   if(!['catalog','detail','start'].includes(operation))throw Error('Unknown lab operation');
   if(operation==='start'&&labRunning)throw Error('A local RSI experiment is already running');
   if(operation==='start')labRunning=true;
   try{
    const id=operation==='start'?'lab-'+Date.now()+'-'+randomUUID().slice(0,8):row.id;
    const args=[join(config.projectRoot,'scripts/rsi_lab.py'),'--state-dir',config.stateDirectory,operation==='start'?'run':operation,...typeof id==='string'?[id]:[]];
    const {stdout}=await execute(config.python,args,{cwd:config.projectRoot,timeout:15000,maxBuffer:16*1024*1024,signal,
     env:{PATH:process.env.PATH,PYTHONIOENCODING:'utf-8',PYTHONNOUSERSITE:'1'}});
    return {ok:true,value:JSON.parse(stdout)};
   }finally{if(operation==='start')labRunning=false}
  }catch(error){return {ok:false,error:{code:'lab/failed',message:error instanceof Error?error.message:'Local experiment failed',details:{}}}}
 };
 // The shared /api interceptor belongs exclusively to DSH's Typert Gateway.
 // Exact Fetch routes are additive and preserve native controller dispatch.
 for(const endpoint of ['evodsh-study/report','evodsh-rsi/catalog','evodsh-rsi/detail','evodsh-rsi/evidence','evodsh-runtime/usage','evodsh-lab/catalog','evodsh-lab/detail','evodsh-lab/start']){
  ctx.effect(()=>connection.fetch.register({path:'/api/'+endpoint,methods:['POST'],requestBody:'buffered',fetch:async request=>{
   if(request.headers.get('content-type')?.split(';')[0]!=='application/json')return new Response('Expected JSON',{status:415});
   let envelope:unknown;try{envelope=await request.json()}catch{return new Response('Invalid JSON',{status:400})}
   if(!envelope||typeof envelope!=='object')return new Response('Invalid RPC envelope',{status:400});
   const message=envelope as Record<string,unknown>;
   if(message.type!=='client-request'||typeof message.rpcId!=='string'||message.rpcId.length>128||message.method!==endpoint||!Object.hasOwn(message,'payload'))return new Response('Invalid RPC envelope',{status:400});
   // Connection admits only authenticated owner peers to exact Fetch routes.
   const owner={principal:{kind:'owner'}} as Parameters<ConnectionRpcHandler>[3];
   const result=endpoint==='evodsh-study/report'?await studyHandler(endpoint,message.payload,request.signal,owner):endpoint.startsWith('evodsh-lab/')?await labHandler(endpoint,message.payload,request.signal,owner):endpoint==='evodsh-runtime/usage'?await runtimeHandler(endpoint,message.payload,request.signal,owner):await handler(endpoint.slice('evodsh-rsi/'.length),message.payload,request.signal,owner);
   return Response.json({type:'server-response',rpcId:message.rpcId,result});
  }}),'evodsh: exact owner-only query '+endpoint);
 }
}
