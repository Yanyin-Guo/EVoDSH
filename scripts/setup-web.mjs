/** Install the built local UI into this checkout's isolated DSH profile. */
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {dirname,resolve} from 'node:path';
const root=resolve(dirname(fileURLToPath(import.meta.url)),'..');
const r=spawnSync(process.execPath,[resolve(root,'scripts/dsh-local.mjs'),'plugin','--profile','web','add',resolve(root,'packages/evolution-ui')],{cwd:root,stdio:'inherit'});
process.exitCode=r.status??1;
