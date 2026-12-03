import type { EvolutionCandidate, ContextPolicy, TrialReport, EvidenceRecord } from '../../schemas/src/index.js';
export interface RunEntry { id:string; status:string; round:number; rounds:number; backend:string; suite:string; model:string; trials:number; tokens:number }
export interface Candidate { id:string;parent:string;state:string;round:number;policy:ContextPolicy;manifest:EvolutionCandidate;decision: {accepted:boolean;selected?:boolean;reason:string;gain?:number;ci95?:number[];tokenRatio?:number}|null }
export interface Snapshot {
 run:{id:string;status:string;parent:string;round:number;config:{rounds:number;backend:string;suite:string;model:{name:string};budget:{max_trials:number;max_tokens:number}};fingerprint:string};
 candidates:Candidate[];parents:Record<string,{id:string;policy:ContextPolicy;state:string}>;
 trials:TrialReport[];evidence:EvidenceRecord[];
 events:Array<{timestamp:string;event:string;payload:Record<string,unknown>}>;
 skills:Array<{id:string;name:string;project:string;state:string;expires:string|null}>;
 releases:Array<{version:string;actor:string;action:string;timestamp:string}>;
 pending:{count:number;tokens:number};
}
export interface EvidenceDetail {record:EvidenceRecord;payload:unknown;verified:boolean}
export interface ConsoleApi {catalog(signal?:AbortSignal):Promise<{runs:RunEntry[]}>;detail(id:string,signal?:AbortSignal):Promise<Snapshot>;evidence(id:string,signal?:AbortSignal):Promise<EvidenceDetail>}
export function score(snapshot:Snapshot,version:string):number {
 const trials=snapshot.trials.filter(t=>t.candidateId===version);
 return trials.length?trials.reduce((n,t)=>n+(t.score??0),0)/trials.length:0;
}
export function lineage(snapshot:Snapshot){
 let version=snapshot.candidates.find(c=>c.round===1)?.parent||snapshot.run.parent;
 const points=[{round:0,id:version,score:score(snapshot,version)}];
 for(let round=1;round<=snapshot.run.round;round++){
  version=snapshot.candidates.find(c=>c.round===round&&c.state==='accepted')?.id||version;
  points.push({round,id:version,score:score(snapshot,version)});
 }
 return points;
}
