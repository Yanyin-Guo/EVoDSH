/** Render the presentation and capture native DSH interaction from saved receipts. */
import {readFile,writeFile,mkdir} from 'node:fs/promises';
import {chromium} from 'playwright';
const work='.evodsh/showcase',out='media';await mkdir(work,{recursive:true});await mkdir(out,{recursive:true});
const report=JSON.parse(await readFile('examples/results/service-repair/report.json','utf8'));
const a=report.baseline,b=report.improved,saving=((1-b.totalTokens/a.totalTokens)*100).toFixed(1);
const pig=await readFile('packages/evolution-ui/assets/gyy-pig.svg','utf8');
const style=`*{box-sizing:border-box}body{margin:0;background:#11151e;color:#f0f3fa;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",Arial,"Noto Sans CJK SC",sans-serif}main{width:1600px;height:1000px;padding:72px 100px;background:radial-gradient(ellipse at 90% 5%,#49384966,transparent 55%),radial-gradient(ellipse at 5% 95%,#183a4555,transparent 50%);display:flex;flex-direction:column}header{display:flex;align-items:center;gap:15px;font-size:25px;font-weight:600}header svg{width:48px;height:48px}.brand{color:#e6a6c7;font-weight:400;font-size:20px;margin-left:auto}.eyebrow{font-size:18px;color:#e6a6c7;margin:60px 0 18px;letter-spacing:2px}h1{font-size:66px;line-height:1.35;font-weight:600;margin:0 0 28px;letter-spacing:-1px}h2{font-size:29px;font-weight:500;margin:0 0 17px}p{font-size:26px;line-height:1.8;color:#b2bece;margin:6px 0}.grid{display:grid;grid-template-columns:1fr 1fr;gap:25px;margin-top:35px}.card{border:1px solid #ffffff20;border-radius:20px;background:#ffffff04;padding:30px}.flow{display:flex;gap:18px;margin:32px 0;align-items:stretch}.node{flex:1;border:1px solid #ffffff27;border-radius:17px;padding:27px 20px;text-align:center;font-size:24px}.node small{display:block;color:#a0b0c3;font-size:18px;margin-top:10px}.good{color:#76d7b4}.accent{color:#edaccc}.tag{display:inline-flex;align-self:flex-start;padding:9px 17px;border:1px solid #76d7b44a;border-radius:30px;color:#76d7b4;font-size:20px;margin-top:22px}.big{font:600 76px Arial,sans-serif;margin:22px 0 12px}.small{font-size:20px}pre{font:25px/1.8 "SF Mono",Consolas,"Liberation Mono",monospace;color:#e3d1e0;white-space:pre-wrap;margin:0}footer{margin-top:auto;display:flex;justify-content:space-between;color:#8394aa;font-size:18px;padding-top:28px}.bar{height:15px;border-radius:10px;background:#ecabca;margin:15px 0 28px}.bar.after{background:#76d7b4}`;
function card(eyebrow,title,body,foot='RSI · 观察 → 提议 → 验证 → 继承'){
 return `<!doctype html><html lang="zh-CN"><meta charset="utf-8"><style>${style}</style><main><header>${pig}Gyy · EvoDSH<span class="brand">Harness that learns</span></header><div class="eyebrow">${eyebrow}</div><h1>${title}</h1>${body}<footer><span>${foot}</span><span>Gyy ✦</span></footer></main></html>`;
}
const scenes=[
 {id:'intro',duration:8,caption:'让 AI 在解决问题的同时，学会改进自己的工作流。',html:card('RECURSIVE SELF-IMPROVEMENT','让工作流<br>从执行中学习',`<p>模型负责修复代码，Harness 负责组织更高效的执行。</p><div class="tag">真实模型修复 · 完整任务对比</div>`)},
 {id:'problem',duration:10,caption:'重复的检查、读取与模型往返，会放大每项任务的开销。',html:card('从一次代码修复开始','哪几步，还需要再次推理？',`<div class="flow"><div class="node">模型决策<small>该看什么？</small></div><div class="node">工具观察<small>测试、源码</small></div><div class="node">再次决策<small>下一步做什么？</small></div><div class="node">生成修复<small>验证结果</small></div></div><p>有些步骤已经确定，可以由工作流直接执行。</p>`)},
 {id:'principle',duration:13,caption:'外层从轨迹提出改进，验证后继承；内层继续用同一个模型完成任务。',html:card('RSI 的两个循环','每次执行，都能成为改进依据',`<div class="card"><h2>内层 · 完成任务</h2><p>上下文 → 模型 → 工具 → 修复与检查</p></div><div class="flow"><div class="node">观察<small>轨迹与开销</small></div><div class="node">提议<small>工作流候选</small></div><div class="node">验证<small>正确性与效率</small></div><div class="node good">继承 ↻<small>继续下一轮</small></div></div><p>固定模型与工具，演化预执行和上下文策略。</p>`)},
 {id:'research',duration:12,caption:'借鉴决策复用和递归改进，我们将轨迹、配置搜索与原生审查连接起来。',html:card('与相关工作的联系','从决策复用，到递归改进',`<div class="grid"><div class="card"><h2>HarnessMM</h2><p>复用已确定的动作，<br>减少推理回调。</p></div><div class="card"><h2>Harness²</h2><p>提议、探测与组合，<br>积累可迁移的改进经验。</p></div></div><div class="tag">EvoDSH：轨迹驱动的策略迭代 + 配对评估 + 原生审查</div>`,'论文、源码与实现差异见 docs/research.md')},
 {id:'question',duration:9,caption:'演示问题：修复标签去重，去掉空白、保留首次出现的顺序。',html:card('一个可验证的问题','“请修好服务的标签去重函数”',`<div class="grid"><div class="card"><h2>当前实现</h2><pre>def unique_tags(tags):\n    return sorted(set(tags))</pre></div><div class="card"><h2>期望行为</h2><p>[" b ", "a", "b", ""]<br><span class="good">→ ["b", "a"]</span></p></div></div><p style="margin-top:25px">公开检查引导修复，额外检查用于最终评估。</p>`)},
];
const browser=await chromium.launch({headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});
const render=await browser.newPage({viewport:{width:1600,height:1000},deviceScaleFactor:1});
const shots=[];for(const s of scenes){await render.setContent(s.html);await render.evaluate(()=>document.fonts.ready);const path=`${work}/${s.id}.png`;await render.screenshot({path});shots.push({...s,html:undefined,source:path,track:'image'});console.log('Rendered '+s.id)}
await render.screenshot({path:out+'/poster.png'}); // Replaced by the intro poster below.
await render.setContent(scenes[0].html);await render.screenshot({path:out+'/poster.png'});
const log=await readFile('.evodsh/new-preview.log','utf8');const url=[...log.matchAll(/http:\/\/127\.0\.0\.1:5080\/\?token=\S+/g)].at(-1)?.[0];if(!url)throw Error('Start the native Web with output in .evodsh/new-preview.log');
const ctx=await browser.newContext({viewport:{width:1600,height:1000},deviceScaleFactor:1,recordVideo:{dir:work,size:{width:1600,height:1000}}});
const page=await ctx.newPage();page.setDefaultTimeout(15000);const errors=[],httpErrors=[];
page.on('pageerror',e=>errors.push(e.message));page.on('response',r=>{if(r.status()>=400)httpErrors.push({path:new URL(r.url()).pathname,status:r.status()})});
const start=Date.now();async function native(id,duration,caption){await page.waitForTimeout(500);const begin=(Date.now()-start)/1000;await page.screenshot({path:`${work}/${id}.png`});await page.waitForTimeout(duration*1000);shots.push({id,duration,caption,track:'native',start:begin,source:`${work}/${id}.png`});console.log('Captured '+id)}
try{
 await page.goto(url,{waitUntil:'domcontentloaded'});await page.getByText('Gyy ✦',{exact:true}).waitFor();
 const notice=page.getByRole('button',{name:'Continue',exact:true});if(await notice.isVisible())await notice.click();
 try{const dialog=page.getByRole('dialog',{name:'Get started',exact:true});await dialog.waitFor({timeout:4000});await dialog.getByRole('button',{name:'Close',exact:true}).click()}catch(e){if(e.name!=='TimeoutError')throw e}
 await page.getByText('RSI 服务修复',{exact:true}).first().click();await page.getByText(`${a.totalTokens.toLocaleString()} → ${b.totalTokens.toLocaleString()}`,{exact:true}).waitFor();await page.waitForTimeout(1000);
 await native('native-overview',6,'在 DSH 原生界面，直接查看完整任务的正确性、调用数和 Token。');
 await page.getByRole('tab',{name:'修复轨迹',exact:true}).click();await page.getByRole('button',{name:'基础工作流',exact:true}).click();
 await native('native-before',7,'基础工作流为标签修复调用模型 5 次，记录每一步工具观察和最终补丁。');
 await page.getByRole('tab',{name:'递归改进',exact:true}).click();
 await native('native-rounds',10,'第一轮预执行检查与读取；第二轮继承策略，进一步聚焦失败模块。');
 await page.getByRole('tab',{name:'修复轨迹',exact:true}).click();await page.getByRole('button',{name:'演化工作流',exact:true}).click();
 await native('native-after',8,'演化后，确定步骤由工作流预执行。模型调用减少到 4 次，修复通过全部检查。');
 await page.getByLabel('选择修复任务',{exact:true}).selectOption('backoff-cap');
 await native('native-transfer',6,'同一策略用于另一项留出任务：修复重试退避上限，模型调用由 4 次降到 3 次。');
 await page.getByRole('tab',{name:'效果总览',exact:true}).click();
 await native('native-results',7,`两项留出任务全部通过，模型调用 ${a.modelCalls} 次降到 ${b.modelCalls} 次，总 Token 减少 ${saving}%。`);
 await page.setViewportSize({width:390,height:844});const collapse=page.getByRole('button',{name:'Collapse sidebar',exact:true});if(await collapse.isVisible())await collapse.click();await page.waitForTimeout(400);const geometry=await page.locator('.evodsh-study').evaluate(n=>({width:n.clientWidth,scroll:n.scrollWidth}));if(geometry.scroll>geometry.width+1)throw Error('Mobile horizontal overflow');
 await writeFile(work+'/browser-checks.json',JSON.stringify({errors,httpErrors,mobile:geometry},null,2));
 if(errors.length||httpErrors.length)throw Error('Native UI errors recorded');
}finally{await ctx.close();const path=await page.video().path();await writeFile(work+'/capture.json',JSON.stringify({native:path,shots},null,2))}
const ending=card('相同模型 · 更高效的工作流','修复质量不变，减少执行开销',`<div class="grid"><div class="card"><h2>最终检查</h2><div class="big good">${b.passedChecks} / ${b.checks}</div><p>前后均通过</p></div><div class="card"><h2>总 Token 减少</h2><div class="big accent">${saving}%</div><p>${a.totalTokens.toLocaleString()} → ${b.totalTokens.toLocaleString()}</p></div></div><p style="margin-top:24px">原生模型选择 · 上下文与用量 · Skills · MCP · RSI 轨迹</p>`,'2 项留出任务实测 · 完整记录随项目提供');
await render.setContent(ending);await render.screenshot({path:work+'/ending.png'});shots.push({id:'ending',duration:9,caption:'Gyy EvoDSH：让有效的执行经验，成为下一轮工作流的一部分。',track:'image',source:work+'/ending.png'});
await writeFile(work+'/capture.json',JSON.stringify({native:await page.video().path(),shots},null,2));
// A separate animated explainer uses measured values, not simulated metrics.
await render.setViewportSize({width:960,height:600});await mkdir(work+'/gif',{recursive:true});
for(let i=0;i<128;i++){
 const t=i/8,stage=Math.min(3,Math.floor(t/4));const title=['基础工作流','RSI：从轨迹提出改进','演化工作流','实测结果'][stage];
 const text=[`模型调用 ${a.modelCalls} 次 · ${a.totalTokens.toLocaleString()} tokens`,'预执行检查与读取 → 聚焦失败模块',`模型调用 ${b.modelCalls} 次 · ${b.totalTokens.toLocaleString()} tokens`,`检查 ${b.passedChecks}/${b.checks} 通过 · Token 减少 ${saving}%`][stage];
 const progress=stage===0?0:stage<2?Math.min(1,(t-4)/4):1;
 const html=`<html lang="zh-CN"><meta charset="utf-8"><style>${style}main{width:960px;height:600px;padding:36px 48px}header{font-size:22px}header svg{width:38px;height:38px}.eyebrow{margin:29px 0 12px;font-size:15px}h1{font-size:42px;margin-bottom:18px}p{font-size:22px}.flow{gap:9px;margin:20px 0}.node{font-size:17px;padding:14px 8px}.node.active{border-color:#76d7b4;color:#76d7b4;background:#76d7b40c}.node small{font-size:13px}footer{font-size:14px}.bar{margin:10px 0 15px;height:12px}.small{font-size:16px}</style><main><header>${pig}Gyy · EvoDSH<span class="brand">RSI 实测回放</span></header><div class="eyebrow">让工作流从执行中学习</div><h1>${title}</h1><p>${text}</p><div class="flow">${['观察轨迹','提出改进','配对验证','继承策略'].map((x,j)=>`<div class="node ${j<=stage?'active':''}">${x}</div>`).join('')}</div><div class="small">基础工作流 · ${a.totalTokens.toLocaleString()} tokens</div><div class="bar" style="width:100%"></div><div class="small">演化工作流 · ${stage<2?'聚焦失败模块':b.totalTokens.toLocaleString()+' tokens'}</div><div class="bar after" style="width:${100-progress*saving}%"></div><footer><span>同一模型、工具与额度 · 两项留出任务</span><span>完整记录随项目提供</span></footer></main></html>`;
 await render.setContent(html);await render.screenshot({path:`${work}/gif/${String(i).padStart(3,'0')}.png`});
}
await browser.close();console.log('Native capture, presentation and GIF frames ready.');
