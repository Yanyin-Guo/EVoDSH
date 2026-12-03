export interface LabCandidate {id:string;parent:string;module:string;field:string;hypothesis:string;before:unknown;after:unknown;state:string;reason:string;gain:number;ci95:number[];validationGain:number;anchorRegressions:string[];evidenceTrialIds:string[]}
export interface LabTrial {id:string;taskId:string;split:string;version:string;purpose:string;score:number;passed:boolean;failure:string|null;sha256:string;observation:{answer:string|null;sourceId:string|null;sourceVerified:boolean|null;contextBytes:number;retainedDocuments:number;sourceSha256:string|null}}
export interface LabReport {
 id:string;createdAt:string;status:string;selected:string;backend:string;reportSha256:string;stopReason:string;claim:string;
 protocol:{solver:string;sourceDigest:string;corpusDigest:string;splits:Record<string,number>;seed:number;maxEvaluations:number;trustedCoreMutable:boolean};
 budget:{limit:number;used:number;reservedForFinalTest?:number;apiCalls:number};policies:Record<string,Record<string,unknown>>;
 rounds:{number:number;parent:string;selected:string|null;failures:Record<string,number>;candidates:LabCandidate[]}[];
 evaluations:{version:string;split:string;purpose:string;score:number;cases:number;meanContextBytes:number;trialIds:string[]}[];
 trials:LabTrial[];attribution:{cells:{id:string;score:number;retrieveEvidence:boolean;requireVerification:boolean;trialIds:string[]}[];retrievalDelta:number;verificationDelta:number;interaction:number;scope:string}|null;
 holdout:{version:string;score:number;cases:number;usedForSelection:boolean}|null;
 suppressed:{round:number;field:string;value:unknown;reason:string;sourceCandidate:string|null}[];
 release:{allowed:boolean;reason:string};
}
export interface LabEntry {id:string;createdAt:string;status:string;selected:string;backend:string}
export interface LabApi {catalog(signal?:AbortSignal):Promise<{runs:LabEntry[]}>;detail(id:string,signal?:AbortSignal):Promise<LabReport>;start(signal?:AbortSignal):Promise<LabReport>}
