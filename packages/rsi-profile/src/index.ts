import type { Context } from '@deepseek-ai/cordis';
import type { Session, SessionEvent } from '@deepseek-ai/dsh-session';
import type {} from '@deepseek-ai/dsh-system-prompt';
import { createHash } from 'node:crypto';
import { closeSync, openSync, readSync, realpathSync } from 'node:fs';
import { isAbsolute, join, relative, sep } from 'node:path';
import { canonical, EvidenceArchive } from '../../trace-recorder/src/archive.js';

export const name = '@evodsh/rsi-profile';
export const inject = ['sessions', 'systemPrompt'];

const CONTEXT_NAME = 'evodsh/preflight';
const sha = (value: string) => createHash('sha256').update(value).digest('hex');

function readText(path: string, limit: number): string {
  const buffer = Buffer.alloc(limit + 1);
  const fd = openSync(path, 'r');
  try {
    let size = 0;
    while (size < buffer.length) {
      const n = readSync(fd, buffer, size, buffer.length - size, null);
      if (!n) break;
      size += n;
    }
    if (size > limit) throw new Error('EVoDSH file exceeds its configured size limit');
    return new TextDecoder('utf-8', { fatal: true, ignoreBOM: true }).decode(buffer.subarray(0, size));
  } finally {
    closeSync(fd);
  }
}

function projectEvent(event: SessionEvent): object | undefined {
  switch (event.type) {
    case 'user/message': {
      if (event.data.source.kind === 'user') return { promptSha256: sha(canonical(event.data.content)) };
      const source = event.data.source;
      if ('form' in source && source.form === 'snapshot') {
        const observation = source.sections.find(section => section.name === CONTEXT_NAME);
        if (observation) return { observationSha256: sha(observation.text) };
      }
      return;
    }
    case 'request/header':
      return { requestSha256: sha(canonical(event.data.header)) };
    case 'assistant/message': {
      const { message, turn, usage, interrupted } = event.data;
      const text = message.content.flatMap(block => block.type === 'text' ? [block.text] : []).join('').trim();
      return {
        turn, provider: message.source.provider, model: message.source.model,
        answerSha256: sha(text), totalTokens: usage?.totalTokens ?? null, interrupted: interrupted === true,
      };
    }
    case 'assistant/attempt':
    case 'tool/call':
    case 'turn/start':
      return { turn: event.data.turn };
    default:
      return;
  }
}

export function apply(ctx: Context): void {
  const configFile = process.env.EVODSH_RSI_CONFIG;
  if (!configFile) return;
  if (!isAbsolute(configFile)) throw new Error('EVODSH_RSI_CONFIG must be an absolute path');

  const { workspace, stateDirectory, observationFile } = JSON.parse(readText(configFile, 16384));
  if ([workspace, stateDirectory, observationFile].some(value => typeof value !== 'string' || !value) ||
      !isAbsolute(workspace) || !isAbsolute(stateDirectory) || isAbsolute(observationFile)) {
    throw new Error('Set absolute workspace and stateDirectory paths and a workspace-relative observationFile');
  }
  const root = realpathSync(workspace);
  const target = realpathSync(join(root, observationFile));
  const path = relative(root, target);
  if (!path || path === '..' || path.startsWith('..' + sep) || isAbsolute(path)) {
    throw new Error('EVoDSH observationFile must stay within the workspace');
  }
  const observation = readText(target, 24000);
  if (!observation.trim()) throw new Error('EVoDSH observationFile is empty');
  const text = `EVoDSH preflight observation (${path}):\n${observation.trim()}`;
  const policy = { workspace: root, observationFile: path, observationSha256: sha(text) };

  const mode = process.env.EVODSH_RSI_MODE ?? 'active';
  if (!['baseline', 'trial', 'active'].includes(mode)) throw new Error('Invalid EVODSH_RSI_MODE');
  let enabled = mode === 'trial';
  if (mode === 'active') {
    try {
      const snapshot = JSON.parse(readText(join(stateDirectory, 'active.json'), 16384));
      enabled = snapshot.schemaVersion === 1 && snapshot.accepted === true &&
        typeof snapshot.comparisonSha256 === 'string' && /^[a-f0-9]{64}$/.test(snapshot.comparisonSha256) &&
        canonical(snapshot.policy) === canonical(policy);
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code !== 'ENOENT') throw error;
    }
  }
  const matches = (session: Session) => session.header.cwd === root &&
    !session.header.isSeeded && !session.header.parentSession && !session.header.origin;

  if (enabled) {
    ctx.systemPrompt.context({
      name: CONTEXT_NAME,
      order: 800,
      interpolate: false,
      text: ({ session }) => session && matches(session) ? text : '',
    });
  }
  const archives = new WeakMap<Session, EvidenceArchive>();
  ctx.on('session/event', (session, event) => {
    if (!matches(session)) return;
    const data = event.type === 'turn/end'
      ? { turn: event.data.turn, finishReason: event.data.reason.kind, mode, policy }
      : projectEvent(event);
    if (!data) return;
    let archive = archives.get(session);
    if (!archive) {
      archive = new EvidenceArchive(join(stateDirectory, 'traces', sha(session.id)), 'portable-rsi',
        'profile-task', enabled ? 'preflight' : 'baseline');
      archives.set(session, archive);
    }
    archive.record(session.id, { seq: event.seq, time: event.time, type: event.type, data });
  });
}
