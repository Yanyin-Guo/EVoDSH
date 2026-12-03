/** Launch the SDK's exact DSH version in an isolated, project-local DSH_HOME. */
import {createRequire} from 'node:module';
import {spawn} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {resolve,dirname} from 'node:path';
const root=resolve(dirname(fileURLToPath(import.meta.url)),'..');
const require=createRequire(import.meta.url);
const sdk=require.resolve('@deepseek-ai/dsh-sdk-client/package.json');
const binary=require.resolve('@deepseek-ai/dsh/package.json',{paths:[sdk]}).replace('package.json','lib/bin.js');
const child=spawn(process.execPath,[binary,...process.argv.slice(2)],{cwd:root,stdio:'inherit',
 env:{...process.env,DSH_HOME:process.env.EVODSH_DSH_HOME||resolve(root,'.evodsh/dsh-native')}});
for(const signal of ['SIGINT','SIGTERM'])process.on(signal,()=>child.kill(signal));
child.on('exit',code=>process.exitCode=code??1);
