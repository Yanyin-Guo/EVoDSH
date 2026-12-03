/** Price only complete, unambiguous accounting. Native input buckets are disjoint. */
export interface Usage {uncachedInputTokens:number;outputTokens:number;totalTokens:number;cacheReadTokens?:number;cacheWriteTokens?:number;routes?:readonly {provider:string;model:string}[]}
export function estimateTurn(usage:Usage|undefined):number|null {
 if(!usage?.routes?.length||usage.routes.some(r=>r.model!=='deepseek-flash'||!['evodsh-budget','deepseek-official'].includes(r.provider)))return null;
 // DeepSeek Flash has read-only prompt caching, no separate cache-write bucket.
 // pi-ai intentionally omits zero cache fields. Infer omitted reads only from
 // the authoritative full total, never from an approximate context meter.
 if(usage.cacheWriteTokens!==undefined&&usage.cacheWriteTokens!==0)return null;
 const cache=usage.cacheReadTokens??(usage.totalTokens-usage.uncachedInputTokens-usage.outputTokens);
 const counts=[usage.uncachedInputTokens,usage.outputTokens,cache,usage.cacheWriteTokens??0];
 if(counts.some(n=>!Number.isSafeInteger(n)||n<0)||counts.reduce((a,b)=>a+b,0)!==usage.totalTokens)return null;
 return (usage.uncachedInputTokens*.3+cache*.006+usage.outputTokens*1.2)/1_000_000;
}
