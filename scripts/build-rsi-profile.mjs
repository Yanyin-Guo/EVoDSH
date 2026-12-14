import { copyFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

const root = fileURLToPath(new URL('..', import.meta.url));
await build({
  absWorkingDir: root,
  entryPoints: ['packages/rsi-profile/src/index.ts'],
  bundle: true,
  format: 'esm',
  platform: 'node',
  target: 'node24',
  outfile: 'packages/rsi-profile/lib/index.js',
});
await copyFile(new URL('../LICENSE', import.meta.url), new URL('../packages/rsi-profile/lib/LICENSE', import.meta.url));
