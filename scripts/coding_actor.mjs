/** Real, pinned DSH SDK actor. Input and observations arrive on stdin. */
import {DeepSeekHarness} from '@deepseek-ai/dsh-sdk-client';
import {readFile,writeFile} from 'node:fs/promises';
const chunks=[];for await(const c of process.stdin)chunks.push(c);const input=JSON.parse(Buffer.concat(chunks).toString());
const harness=new DeepSeekHarness({profile:'sdk',cwd:input.caseRoot,processCwd:input.root,dshHome:input.home,patches:[input.patch],
 provider:'evodsh-budget',model:'deepseek-flash',maxTokens:512,requestTimeoutMs:90000,
 env:{PATH:process.env.PATH,HOME:process.env.HOME,EVODSH_GATEWAY_TOKEN:process.env.EVODSH_GATEWAY_TOKEN,
 DSH_PERMISSION_MODE:'danger-full-access',DSH_PRIMARY_RUNTIME:'',PYTHONIOENCODING:'utf-8'}});
try{
 const result=await harness.run(input.prompt);
 const calls=result.events.filter(e=>e.type==='assistant/message'&&e.data?.usage).map(e=>e.data.usage);
 const receipt={finishReason:result.finishReason,finalResponse:result.finalResponse,sessionId:result.sessionId,
  modelCalls:calls.length,usage:calls,events:result.events};
 await writeFile(input.receipt,JSON.stringify(receipt,null,2)+'\n');
 process.stdout.write(JSON.stringify({modelCalls:calls.length,finishReason:result.finishReason})+'\n');
}finally{await harness.close()}
