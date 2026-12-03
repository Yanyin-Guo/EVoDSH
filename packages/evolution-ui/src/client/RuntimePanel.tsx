import {useEffect,useState} from 'react';
import {css} from './styles.js';
interface Receipt {id:string;turn:string;model:string;status:string;timestamp:number;chargedUsd:string;estimatedUsd?:string;reservationUsd:string;usage?:{prompt_tokens:number;completion_tokens:number;prompt_cache_hit_tokens?:number}}
export interface RuntimeData {receipts:Receipt[];budget:{limitUsd:string;maxRequests:number;outputCap:number}|null}
export function RuntimePanel({load}:{load:(signal?:AbortSignal)=>Promise<RuntimeData>}){
 const [data,setData]=useState<RuntimeData>({receipts:[],budget:null}),[error,setError]=useState('');
 useEffect(()=>{const abort=new AbortController();const refresh=()=>load(abort.signal).then(value=>{setData(value);setError('')}).catch(e=>{if(!abort.signal.aborted)setError(String(e.message))});void refresh();const timer=setInterval(()=>void refresh(),3000);return()=>{abort.abort();clearInterval(timer)}},[load]);
 const rows=data.receipts,total=rows.reduce((sum,r)=>sum+Number(r.chargedUsd),0),groups=new Map<string,Receipt[]>();
 for(const row of rows)groups.set(row.turn,[...(groups.get(row.turn)||[]),row]);
 const features=[['模型与 API','DSH 原生','在 Settings → Models 添加/编辑 Provider，在输入框模型按钮或 /model 切换。支持 OpenAI、Anthropic、Google、DeepSeek 及各类 OpenAI 兼容接口与本地模型。'],['上下文与压缩','DSH 原生','会话中的 Context / Trajectory 查看完整请求链路与系统提示；Stats 显示逐轮输入、输出、缓存与耗时；支持 /compact 手动压缩与阈值自动压缩。'],['Skill','DSH 原生 + Gyy 技能','自动发现项目 .agents/skills/<name>/SKILL.md；支持 /evidence-review 显式调用或按描述自动加载。'],['MCP','DSH 原生 + 证据 MCP','原生 MCP manager 支持 stdio / HTTP 与 profile 管理。已接入 gyy-evidence 只读证据查询并自动校验 SHA-256。'],['开发工作流','DSH 原生','完整保留原生终端、文件读写、工具权限、任务、会话持久化与插件管理，默认提供轻量级 gyy-evidence 预设以优化上下文开销。'],['RSI 递归演化','EVoDSH 新增','失败证据 → 局部候选 → 成对评估 → 成本与回归门控 → 策略谱系继承。在进化实验面板统一审阅策略谱系、门控裁决与原始证据。']];
 return <section className="evodsh-native" lang="zh-CN" aria-label="运行与用量"><style>{css}</style><div className="evodsh-content" style={{maxWidth:1200,margin:'auto'}}>
 <span className="evodsh-kicker">GYY LAB / RUNTIME</span><h1>运行与用量</h1><p>原生 Harness 能力，加上可核查的证据与实验额度。</p>{error&&<p role="alert">{error}</p>}
 <div className="evodsh-stats">{[['网关已发请求',String(rows.length),data.budget?`最多 ${data.budget.maxRequests} 次`:'尚未启动预算网关'],['计入实验额度',`$${total.toFixed(6)}`,data.budget?`上限 $${data.budget.limitUsd} USD`:'按 API 用量估算'],['输出上限',data.budget?String(data.budget.outputCap):'—','tokens / 请求'],['回答分组',String(groups.size),'按上下文前缀聚合网关请求']].map(([label,value,note])=><div className="evodsh-stat" key={label}><span>{label}</span><strong>{value}</strong><small>{note}</small></div>)}</div>
 <h2>逐次回答 · 网关记录</h2><p>同一请求上下文前缀聚合为一次回答。原生聊天底部另外按 Session Turn 显示本轮 Token 和费用。用量记录按请求归集。</p>
 {rows.length?<div className="evodsh-table-wrap"><table><thead><tr><th>回答指纹</th><th>模型 / 调用</th><th>输入 / 输出</th><th>估算金额 USD</th><th>状态</th></tr></thead><tbody>{[...groups].reverse().map(([key,items])=><tr key={key}><td><code>{key.slice(0,12)}</code></td><td>{[...new Set(items.map(r=>r.model))].join(', ')} · {items.length}</td><td>{items.reduce((s,r)=>s+(r.usage?.prompt_tokens||0),0)} / {items.reduce((s,r)=>s+(r.usage?.completion_tokens||0),0)}</td><td>{items.every(r=>r.estimatedUsd!==undefined)?'$'+items.reduce((s,r)=>s+Number(r.estimatedUsd),0).toFixed(6):'未知；计入预留额度'}</td><td>{items.every(r=>r.status==='completed')?'已完成':items.map(r=>r.status).join(', ')}</td></tr>)}</tbody></table></div>:<div className="evodsh-notice">尚无网关请求。运行 python scripts/run_live.py 即可启用预算路由并记录逐次 API 用量。</div>}
 <p style={{fontSize:13}}>价格：<a href="https://api-docs.deepseek.com/quick_start/pricing/" target="_blank" rel="noreferrer">DeepSeek 官方目录</a>，按输入、缓存与输出分别计价。</p>
 <h2>功能入口与来源</h2><div className="evodsh-grid">{features.map(([title,source,description])=><article className="evodsh-card" key={title}><span className="evodsh-kicker">{source}</span><h2>{title}</h2><p>{description}</p></article>)}</div>
 <footer className="evodsh-footer">Gyy · EvoDSH ✦　运行过程与用量记录。</footer>
 </div></section>;
}
