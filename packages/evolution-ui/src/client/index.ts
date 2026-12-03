/** Browser half: additive navigation and keyed main panel within the existing DSH shell. */
import type { Context } from '@deepseek-ai/cordis';
import { createElement } from 'react';
import type {} from '@deepseek-ai/dsh-client-ui-layout/client';
import type {} from '@deepseek-ai/dsh-client-ui-sidebar/client';
import type {} from '@deepseek-ai/dsh-client-ui-renderer/client';
import type {} from '@deepseek-ai/dsh-client-ui-conversation/client';
import type { ClientConnectionRpc } from '@deepseek-ai/dsh-client-connection/client';
import type { ConsoleApi, Snapshot, RunEntry, EvidenceDetail } from '../model.js';
import { EvolutionPanel } from './Panel.js';
import {GyyPigMark,GyyBrandName,GyyHeroFrame} from './Brand.js';
import {brandedDocumentTitle,PIG_DATA_URI} from '../branding.js';
import type {} from '@deepseek-ai/dsh-client-ui-chat/client';
import {RuntimePanel,type RuntimeData} from './RuntimePanel.js';
import {TurnCost} from './TurnCost.js';
import {StudyPanel} from './StudyPanel.js';
import type {StudyReport} from '../study-model.js';
import {LabPanel} from './LabPanel.js';
import type {LabApi,LabEntry,LabReport} from '../lab-model.js';

export const inject=['slots','connection'];
export const PANEL_ID='evodsh-evolution';
export function apply(ctx:Context):void {
 ctx.slots.inject('sidebar.brand.mark',()=>ctx.slots.register({name:'sidebar.brand.mark',priority:-100},GyyPigMark));
 ctx.slots.inject('sidebar.brand.name',()=>ctx.slots.register({name:'sidebar.brand.name',priority:-100},GyyBrandName));
 ctx.slots.inject('conversation.hero.brand.mark',()=>ctx.slots.register({name:'conversation.hero.brand.mark',priority:-100},GyyPigMark));
 ctx.slots.inject('conversation.hero.frame',()=>ctx.slots.register({name:'conversation.hero.frame',id:'pixel-whale',priority:-100},GyyHeroFrame));
 ctx.effect(()=>{
  if(typeof document==='undefined')return()=>{};
  const syncTitle=()=>{const next=brandedDocumentTitle(document.title);if(next!==document.title)document.title=next};
  syncTitle();
  const observer=new MutationObserver(syncTitle);
  observer.observe(document.head,{subtree:true,childList:true,characterData:true});
  const icon=document.querySelector<HTMLLinkElement>('link[rel="icon"]')||document.head.appendChild(document.createElement('link'));
  icon.rel='icon';icon.type='image/svg+xml';icon.href=PIG_DATA_URI;
  return()=>observer.disconnect();
 },'evodsh: Gyy document branding');
 const rpc=(ctx.get('connection') as unknown as {rpc:ClientConnectionRpc}).rpc;
 async function call<T>(endpoint:string,payload:object,signal?:AbortSignal):Promise<T>{
  const result=await rpc.call('/api','evodsh-rsi/'+endpoint,payload,signal);
  if(!result.ok)throw Error(result.error.message);
  return result.value as T;
 }
 const api:ConsoleApi={catalog:signal=>call<{runs:RunEntry[]}>('catalog',{},signal),
  detail:(id,signal)=>call<Snapshot>('detail',{id},signal),evidence:(id,signal)=>call<EvidenceDetail>('evidence',{id},signal)};
 const loadRuntime=async(signal?:AbortSignal):Promise<RuntimeData>=>{
  const result=await rpc.call('/api','evodsh-runtime/usage',{},signal);
  if(!result.ok)throw Error(result.error.message);
  return result.value as RuntimeData;
 };
 async function labCall<T>(operation:string,payload:object,signal?:AbortSignal):Promise<T>{
  const result=await rpc.call('/api','evodsh-lab/'+operation,payload,signal);
  if(!result.ok)throw Error(result.error.message);
  return result.value as T;
 }
 const loadStudy=async(signal?:AbortSignal):Promise<StudyReport>=>{const r=await rpc.call('/api','evodsh-study/report',{},signal);if(!r.ok)throw Error(r.error.message);return r.value as StudyReport};
 ctx.slots.inject('main',()=>ctx.slots.register({name:'main',key:'evodsh-study',inject:()=>({load:loadStudy})},StudyPanel));
 ctx.slots.inject('sidebar.panellist',()=>ctx.slots.register({name:'sidebar.panellist',id:'evodsh-study',order:32,label:()=> 'RSI 服务修复'},({size}:{size:number})=>createElement(GyyPigMark,{size})));
 const labApi:LabApi={catalog:signal=>labCall<{runs:LabEntry[]}>('catalog',{},signal),detail:(id,signal)=>labCall<LabReport>('detail',{id},signal),start:signal=>labCall<LabReport>('start',{},signal)};
 ctx.slots.inject('main',()=>ctx.slots.register({name:'main',key:'evodsh-rsi-lab',inject:()=>({api:labApi})},LabPanel));
 ctx.slots.inject('sidebar.panellist',()=>ctx.slots.register({name:'sidebar.panellist',id:'evodsh-rsi-lab',order:33,label:()=> 'RSI 实验室'},({size}:{size:number})=>createElement(GyyPigMark,{size})));
 ctx.slots.inject('conversation.chat.turnTail',()=>ctx.slots.register({name:'conversation.chat.turnTail',id:'evodsh-turn-cost'},TurnCost));
 ctx.slots.inject('main',()=>ctx.slots.register({name:'main',key:'evodsh-runtime',inject:()=>({load:loadRuntime})},RuntimePanel));
 ctx.slots.inject('sidebar.panellist',()=>ctx.slots.register({name:'sidebar.panellist',id:'evodsh-runtime',order:34,label:()=> '运行与用量'},
  ({size}:{size:number})=>createElement('span',{style:{fontSize:size,fontWeight:600}},'◈')));
 ctx.slots.inject('main',()=>ctx.slots.register({name:'main',key:PANEL_ID,inject:()=>({api})},EvolutionPanel));
 ctx.slots.inject('sidebar.panellist',()=>ctx.slots.register({name:'sidebar.panellist',id:PANEL_ID,order:35,label:()=> 'EvoDSH 进化实验'},
  ({size}:{size:number})=>createElement(GyyPigMark,{size})));
}
