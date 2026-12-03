import { build } from 'esbuild';
import { mkdir,writeFile,readFile } from 'node:fs/promises';
const directory='packages/evolution-ui/lib';
await mkdir(directory,{recursive:true});
const pig=await readFile('packages/evolution-ui/assets/gyy-pig.svg','utf8');
await writeFile('packages/evolution-ui/src/brand-asset.ts',`// Generated from assets/gyy-pig.svg. Graphics: CC-BY-4.0; see assets/provenance.json.\nexport const PIG_SVG=${JSON.stringify(pig)};\nexport const PIG_DATA_URI="data:image/svg+xml,"+encodeURIComponent(PIG_SVG);\n`);
await build({entryPoints:['packages/evolution-ui/src/index.ts'],bundle:true,format:'esm',platform:'node',target:'node24',packages:'external',outfile:directory+'/index.js'});
// DSH loads client bundles as deferred closure factories, not ESM script tags.
// Externals resolve through the official ModuleLoader's injected require.
const client=await build({entryPoints:['packages/evolution-ui/src/client/index.ts'],bundle:true,format:'cjs',platform:'browser',target:'es2022',jsx:'automatic',packages:'external',write:false});
await writeFile(directory+'/client.js',`window.__ModuleLoader__.load({id:"@evodsh/evolution-ui",factory:(require)=>{var module={exports:{}};var exports=module.exports;\n${client.outputFiles[0].text}\nreturn module.exports;}});\n`);
console.log('Built DSH Host and native Client plugin: '+directory);

await build({entryPoints:["packages/workflow-context/src/index.ts"],bundle:true,format:"esm",platform:"node",target:"node24",packages:"external",outfile:"packages/workflow-context/lib/index.js"});
