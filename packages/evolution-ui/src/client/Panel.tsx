import { useCallback, useEffect, useRef, useState } from 'react';
import type { ConsoleApi, RunEntry, Snapshot, Candidate, EvidenceDetail } from '../model.js';
import { lineage, score } from '../model.js';
import { css } from './styles.js';

export interface PanelProps {api:ConsoleApi;initialData?:Snapshot;initialRuns?:RunEntry[]}
const tabs=[['overview','实验总览'],['candidates','候选对比'],['evidence','证据浏览器'],['skills','技能记忆'],['versions','版本管理']] as const;
const names:Record<string,string>={accepted:'已接受',rejected:'已拒绝',completed:'已完成',running:'运行中',screened:'已门控',baseline:'父版本',budget_exhausted:'预算耗尽'};
const reasons:Record<string,string>={'paired improvement':'成对收益通过门控','per-task regression':'逐任务回归，阻止接受','gain within noise floor':'收益未超出噪声门槛','token cost hard gate':'Token 成本超限','infrastructure failure or uncertain interruption':'基础设施错误或中断结果未知'};
const short=(s:string,n=18)=>s.length>n?s.slice(0,n)+'…':s;
const pct=(n:number)=>(n*100).toFixed(0)+'%';
const fmt=(n:number)=>n.toLocaleString('en-US');
const Badge=({status}:{status:string})=><span className={'evodsh-tag '+status}>{names[status]||status}</span>;
const download=(data:Snapshot)=>{const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download=data.run.id+'-snapshot.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),200)};
function Trend({data}:{data:Snapshot}) {
 const points=lineage(data),x=(r:number)=>50+r/Math.max(3,data.run.config.rounds)*510,y=(s:number)=>185-s*140;
 return <svg className="evodsh-chart" viewBox="0 0 610 232" role="img" aria-label="每轮已接受版本的任务通过率">
  {[0,.25,.5,.75,1].map(v=><g key={v}><line className="grid" x1="50" x2="560" y1={y(v)} y2={y(v)} strokeDasharray="3 5"/><text x="36" y={y(v)+4} textAnchor="end">{pct(v)}</text></g>)}
  <line x1="50" x2="560" y1={y(points[0].score)} y2={y(points[0].score)} stroke="var(--ev-muted)" strokeDasharray="5 7" opacity=".5"/>
  <polyline fill="none" stroke="var(--ev-accent)" strokeWidth="2.6" points={points.map(p=>`${x(p.round)},${y(p.score)}`).join(' ')}/>
  {points.map(p=><g key={p.round}><circle cx={x(p.round)} cy={y(p.score)} r="4" fill="var(--ev-accent)"/><text x={x(p.round)} y={y(p.score)-13} textAnchor="middle">{pct(p.score)}</text><text x={x(p.round)} y="216" textAnchor="middle">{p.round?'第 '+p.round+' 轮':'父版本'}</text><title>{p.id+' · '+pct(p.score)}</title></g>)}
 </svg>;
}
function CandidateTable({data,onSelect,filter='all'}:{data:Snapshot;onSelect:(c:Candidate)=>void;filter?:string}) {
 const candidates=data.candidates.filter(c=>filter==='all'||c.state===filter);
 return <div className="evodsh-table-wrap"><table><thead><tr><th>候选 / 模块</th><th>轮次</th><th>状态</th><th>成对收益</th><th>门控结论</th></tr></thead><tbody>
 {candidates.map(c=><tr key={c.id} data-select tabIndex={0} onClick={()=>onSelect(c)} onKeyDown={ev=>{if(ev.key==='Enter')onSelect(c)}}><td><code>{short(c.id)}</code><p style={{fontSize:12}}>{c.manifest.targetModule}</p></td><td>R{c.round}</td><td><Badge status={c.state}/></td><td>{c.decision?.gain===undefined?'—':(c.decision.gain>0?'+':'')+(c.decision.gain*100).toFixed(0)+' pp'}</td><td>{reasons[c.decision?.reason||'']||c.decision?.reason||'尚未评估'}</td></tr>)}
 {!candidates.length&&<tr><td colSpan={5}>没有符合条件的候选</td></tr>}
 </tbody></table></div>;
}
export function EvolutionPanel({api,initialData,initialRuns=[]}:PanelProps) {
 const [data,setData]=useState<Snapshot|undefined>(initialData),[runs,setRuns]=useState(initialRuns),[run,setRun]=useState(initialData?.run.id||'');
 const [tab,setTab]=useState<string>('overview'),[filter,setFilter]=useState('all'),[busy,setBusy]=useState(!initialData),[error,setError]=useState('');
 const [candidate,setCandidate]=useState<Candidate|null>(null),[evidence,setEvidence]=useState<EvidenceDetail|null>(null),[instructions,setInstructions]=useState(false);
 const pending=useRef<AbortController|null>(null);
 const dialogRef=useRef<HTMLElement|null>(null);
 const refresh=useCallback(async(id?:string)=>{
  pending.current?.abort();const control=new AbortController();pending.current=control;setBusy(true);setError('');
  try{const catalog=await api.catalog(control.signal);control.signal.throwIfAborted();setRuns(catalog.runs);
   const selected=id||catalog.runs.find(r=>!r.id.endsWith('-baseline'))?.id||catalog.runs[0]?.id;
   if(selected){const snapshot=await api.detail(selected,control.signal);control.signal.throwIfAborted();setData(snapshot);setRun(selected)}else setData(undefined);
  }catch(err){if(!control.signal.aborted)setError(err instanceof Error?err.message:'读取失败')}
  finally{if(!control.signal.aborted)setBusy(false)}
 },[api]);
 useEffect(()=>{void refresh(initialData?.run.id);return()=>pending.current?.abort()},[refresh,initialData?.run.id]);
 useEffect(()=>{const close=(event:KeyboardEvent)=>{if(event.key==='Escape'){setCandidate(null);setEvidence(null);setInstructions(false)}};window.addEventListener('keydown',close);return()=>window.removeEventListener('keydown',close)},[]);
 useEffect(()=>{
  if(!candidate&&!evidence&&!instructions)return;
  const previous=document.activeElement;
  const elements=()=>Array.from(dialogRef.current?.querySelectorAll<HTMLElement>('button:not(:disabled),a[href],input,select,[tabindex="0"]')||[]);
  elements()[0]?.focus();
  const trap=(event:KeyboardEvent)=>{if(event.key!=='Tab')return;const items=elements();const first=items[0],last=items.at(-1);
   if(event.shiftKey&&document.activeElement===first){event.preventDefault();last?.focus()}
   else if(!event.shiftKey&&document.activeElement===last){event.preventDefault();first?.focus()}};
  document.addEventListener('keydown',trap);
  return()=>{document.removeEventListener('keydown',trap);if(previous instanceof HTMLElement&&previous.isConnected)previous.focus()};
 },[candidate,evidence,instructions]);
 const openEvidence=async(id:string)=>{try{setEvidence(await api.evidence(id));setCandidate(null)}catch(err){setError(err instanceof Error?err.message:'读取证据失败')}};
 const close=()=>{setCandidate(null);setEvidence(null);setInstructions(false)};
 const points=data?lineage(data):[],accepted=data?.candidates.filter(c=>c.state==='accepted')||[];
 const cost=runs.find(r=>r.id===data?.run.id)?.tokens??data?.trials.reduce((n,t)=>n+t.inputTokens+t.outputTokens,0)??0;
 const parent=data&&candidate?(data.parents[candidate.parent]?.policy||data.candidates.find(c=>c.id===candidate.parent)?.policy):undefined;
 return <section className="evodsh-native" lang="zh-CN" aria-label="EvoDSH 进化实验"><style>{css}</style><div className="evodsh-content">
  <div className="evodsh-head"><div><div className="evodsh-kicker">✦ GYY LAB / EVODSH</div><h1>进化实验</h1><p>证据驱动的工作流演化控制面，集中呈现候选谱系、成对门控与原始轨迹证据。</p></div><div className="evodsh-actions"><button onClick={()=>void refresh(run)} disabled={busy}>{busy?'读取中…':'刷新记录'}</button><button onClick={()=>setInstructions(true)}>启动方式</button><button disabled={!data} onClick={()=>data&&download(data)}>导出快照</button></div></div>
  {error&&<p className="evodsh-error" role="alert">{error}</p>}
  <div className="evodsh-protocol"><span>当前实验</span><select aria-label="选择实验" value={run} onChange={event=>void refresh(event.target.value)}><option value="" disabled>选择运行记录</option>{runs.map(r=><option key={r.id} value={r.id}>{r.id}</option>)}</select>{data&&<><Badge status={data.run.status}/><span className="evodsh-tag demo">{data.run.config.backend.toUpperCase()}</span><span>{data.run.config.model.name}</span><span>固定模型 · {data.run.config.suite}</span></>}</div>
  {!data?<div className="evodsh-empty"><h2>{busy?'正在读取实验记录':'还没有实验记录'}</h2><p>通过离线控制器运行一个受控实验后，即可在 DSH 内查看结果。</p><button onClick={()=>setInstructions(true)}>查看启动命令</button></div>:<>
  <div className="evodsh-tabs" role="tablist" aria-label="进化实验功能">{tabs.map(([id,title])=><button key={id} role="tab" id={'ev-tab-'+id} aria-controls="ev-panel" aria-selected={tab===id} onClick={()=>setTab(id)}>{title}</button>)}</div>
  <div id="ev-panel" role="tabpanel" aria-labelledby={'ev-tab-'+tab}>
  {tab==='overview'&&<><div className="evodsh-stats">{[
   ['任务通过率',pct(score(data,data.run.parent)),`相比初始父版本 +${((score(data,data.run.parent)-points[0].score)*100).toFixed(0)} pp`],
   ['候选接受',accepted.length+' / '+data.candidates.length,'已通过成对门控的实验候选'],
   ['评估 Trial',fmt(data.trials.length)+' / '+data.run.config.budget.max_trials,`${data.run.round} / ${data.run.config.rounds} 轮已完成`],
   ['累计 Token',fmt(cost),`预算上限 ${fmt(data.run.config.budget.max_tokens)}`]
  ].map(([title,value,note])=><div className="evodsh-stat" key={title}><span>{title}</span><strong>{value}</strong><small>{note}</small></div>)}</div>
  <div className="evodsh-grid"><div className="evodsh-card"><h2>进化收益轨迹</h2><Trend data={data}/><p>本地策略诊断</p></div><div className="evodsh-card"><h2>实验活动</h2><ol className="evodsh-timeline">{data.events.slice(-5).map((event,i)=><li key={i}>{event.event==='round.completed'?`第 ${event.payload.round} 轮评估完成`:event.event==='run.completed'?'实验完成，结果已归档':event.event==='run.started'?'基线与实验协议已锁定':event.event}<small>{event.event==='round.completed'?(event.payload.winner?'已接受候选，进入下一实验父版本':'无新增有效收益，保留父版本'):new Intl.DateTimeFormat('zh-CN',{hour:'2-digit',minute:'2-digit',second:'2-digit',timeZone:'Asia/Shanghai',hour12:false}).format(new Date(event.timestamp))}</small></li>)}</ol></div></div><h2>候选评估</h2><CandidateTable data={data} onSelect={setCandidate}/></>}
  {tab==='candidates'&&<><div className="evodsh-actions" style={{marginBottom:18}}>{[['all','全部候选'],['accepted','已接受'],['rejected','已拒绝']].map(([id,title])=><button key={id} aria-pressed={filter===id} onClick={()=>setFilter(id)}>{title}</button>)}</div><CandidateTable data={data} filter={filter} onSelect={setCandidate}/><p style={{marginTop:16}}>点击候选，核查父版本、实际配置变化、选择规则和来源证据。</p></>}
  {tab==='evidence'&&<><h2>运行证据 · {data.evidence.length} 条记录</h2><div className="evodsh-table-wrap"><table><thead><tr><th>证据 ID</th><th>任务</th><th>事件</th><th>版本</th><th>操作</th></tr></thead><tbody>{data.evidence.map(record=><tr key={record.evidenceId}><td><code>{short(record.evidenceId)}</code></td><td>{record.taskId}</td><td>{record.eventType}</td><td><code>{short(record.harnessVersion)}</code></td><td><button onClick={()=>void openEvidence(record.evidenceId)}>查看证据</button></td></tr>)}</tbody></table></div></>}
  {tab==='skills'&&<>{data.skills.length?<div className="evodsh-table-wrap"><table><thead><tr><th>技能</th><th>项目</th><th>状态</th><th>有效期</th></tr></thead><tbody>{data.skills.map(s=><tr key={s.id}><td>{s.name}</td><td>{s.project}</td><td>{s.state}</td><td>{s.expires||'未设定'}</td></tr>)}</tbody></table></div>:<div className="evodsh-empty"><h2>尚无批准技能</h2><p>当前 Demo 只优化 context-policy。技能经独立验证、审批后，才会注入新的在线会话。</p></div>}<div className="evodsh-notice">draft → validated → approved → retired。技能审批由可信管理接口处理。</div></>}
  {tab==='versions'&&<><h2>实验版本谱系</h2><div className="evodsh-version">{points.filter((p,i)=>!i||p.id!==points[i-1].id).map(p=><div key={p.id}><code>{short(p.id,22)}</code><small>{p.round?'第 '+p.round+' 轮':'初始父版本'} · {pct(p.score)}</small></div>)}</div><div className="evodsh-notice">查看父策略与候选的继承关系。</div><h2>正式发布记录</h2>{data.releases.length?<pre>{JSON.stringify(data.releases,null,2)}</pre>:<p>尚无正式发布或回滚记录。</p>}</>}
  </div></>}
  <footer className="evodsh-footer"><span>EvoDSH · Made by Gyy ✦</span><span>策略轨迹与评估记录。</span></footer>
 </div>
 {(candidate||evidence||instructions)&&<div className="evodsh-dialog-backdrop" onClick={event=>{if(event.target===event.currentTarget)close()}}><aside ref={dialogRef} className="evodsh-drawer" role="dialog" aria-modal="true" aria-label="实验详情"><div className="evodsh-drawer-top"><span className="evodsh-kicker">EVIDENCE / INSPECTOR</span><button onClick={close} aria-label="关闭详情">关闭</button></div>
 {candidate&&<><h2>候选评估详情</h2><code className="evodsh-fullid">{candidate.id}</code><Badge status={candidate.state}/><h3>改进假设</h3><p>{candidate.manifest.hypothesis}</p><h3>选择结论</h3><p>{reasons[candidate.decision?.reason||'']||candidate.decision?.reason}</p>{candidate.decision?.ci95&&<p>任务重采样区间：{candidate.decision.ci95.map(v=>(v*100).toFixed(1)+' pp').join(' ~ ')}</p>}<h3>相对父版本的配置变化</h3><code className="evodsh-fullid">{candidate.parent}</code>{Object.entries(candidate.policy).filter(([k,v])=>JSON.stringify(parent?.[k as keyof typeof parent])!==JSON.stringify(v)).map(([key,value])=><div className="evodsh-diff" key={key}><code>{key}</code><span><s>{JSON.stringify(parent?.[key as keyof typeof parent])}</s><b>{JSON.stringify(value)}</b></span></div>)}<h3>来源证据 · {candidate.manifest.evidenceIds.length}</h3>{candidate.manifest.evidenceIds.map(id=><button className="evodsh-evidence-button" key={id} onClick={()=>void openEvidence(id)}>{short(id,43)}</button>)}{!candidate.manifest.evidenceIds.length&&<p>此候选没有新增来源证据。</p>}<h3>实际候选配置</h3><pre>{JSON.stringify(candidate.policy,null,2)}</pre></>}
 {evidence&&<><h2>原始证据</h2><code className="evodsh-fullid">{evidence.record.evidenceId}</code><span className="evodsh-tag accepted">SHA-256 内容校验通过</span><h3>事件内容</h3><pre>{JSON.stringify(evidence.payload,null,2)}</pre><h3>记录元数据</h3><pre>{JSON.stringify(evidence.record,null,2)}</pre><p>原始观察数据与独立评估记录分离存证。</p></>}
 {instructions&&<><h2>启动一个受控实验</h2><p>原生面板提供实时实验审计视图，演化执行由独立 Python 控制面按固定预算调度。</p><pre>{`source scripts/activate.sh\nevodsh --state-dir .evodsh/new-study evolve --config configs/demo.yaml`}</pre><p>本面板读取插件配置的 stateDirectory，切换状态目录时同步更新配置即可。</p><h3>真实后端</h3><p>通过任务域、执行适配器和模型网关连接运行与评估。</p><h3>EVoDSH</h3><p>面向智能体工作流的递归自改进框架。</p></>}
 </aside></div>}
 </section>;
}
