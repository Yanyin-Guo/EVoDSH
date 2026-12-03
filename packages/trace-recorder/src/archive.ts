import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import type { EvidenceRecord } from '../../schemas/src/index.js';

export function redact(value: unknown): unknown {
  if (typeof value === 'string') return value
    .replace(/Bearer\s+[^\s"']+/gi, 'Bearer [REDACTED]')
    .replace(/\bsk-[A-Za-z0-9_-]{8,}/g, '[REDACTED]')
    .replace(/((?:api[_-]?key|password|secret|access[_-]?token)\s*[=:]\s*)[^\s,;]+/gi, '$1[REDACTED]');
  if (Array.isArray(value)) return value.map(redact);
  if (value && typeof value === 'object') return Object.fromEntries(Object.entries(value).map(([key,v]) =>
    [key, /api.?key|password|secret|authorization|credential|access.?token/i.test(key) ? '[REDACTED]' : redact(v)]));
  return value;
}

export function canonical(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(canonical).join(',')}]`;
  if (value && typeof value === 'object') return `{${Object.entries(value).sort(([a],[b])=>a<b?-1:a>b?1:0)
    .map(([k,v])=>`${JSON.stringify(k)}:${canonical(v)}`).join(',')}}`;
  const result = JSON.stringify(value);
  if (result === undefined) throw new Error('non-JSON event');
  return result;
}
const hash = (v: string) => createHash('sha256').update(v).digest('hex');

function immutable(path: string, text: string): void {
  try { writeFileSync(path, text, { flag: 'wx', mode: 0o400 }); }
  catch (error) {
    if ((error as NodeJS.ErrnoException).code !== 'EEXIST') throw error;
    if (readFileSync(path,'utf8') !== text) throw new Error('conflicting event or artifact');
  }
}

/** Runtime-local inbox only. A trusted importer validates before adding to the controller archive. */
export class EvidenceArchive {
  readonly directory: string;
  readonly runId: string;
  readonly taskId: string;
  readonly harnessVersion: string;
  constructor(directory: string, runId: string, taskId: string, harnessVersion: string) {
    this.directory=directory; this.runId=runId; this.taskId=taskId; this.harnessVersion=harnessVersion;
    mkdirSync(directory,{recursive:true,mode:0o700});
  }

  record(sessionId: string, event: {seq: number; time: number; type: string; data: unknown}): EvidenceRecord {
    if (!Number.isSafeInteger(event.seq) || event.seq < 0 || !Number.isFinite(event.time)) throw new Error('invalid Session event');
    const data = canonical(redact(event.data));
    const sha = hash(data);
    const evidenceId = hash(canonical([this.runId,sessionId,event.seq]));
    const dir = join(this.directory,'artifacts',sha.slice(0,2));
    mkdirSync(dir,{recursive:true});
    immutable(join(dir,sha),data);
    const record: EvidenceRecord = {schemaVersion:1,evidenceId,runId:this.runId,taskId:this.taskId,sessionId,
      harnessVersion:this.harnessVersion,sequence:event.seq,eventType:event.type,
      artifactRef:`artifacts/${sha.slice(0,2)}/${sha}`,artifactSha256:sha,timestamp:new Date(event.time).toISOString()};
    const records = join(this.directory,'records'); mkdirSync(records,{recursive:true});
    immutable(join(records,`${evidenceId}.json`),canonical(record));
    return record;
  }
}
