/** Run the portable bundle in a fresh upstream DSH profile against a local model fixture. */
import assert from 'node:assert/strict';
import { execFile } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { mkdtemp, mkdir, writeFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';

const archive = process.argv[2];
if (!archive || process.argv.length !== 3) {
  process.exitCode = 2;
  console.error('Usage: node scripts/demo_rsi_profile.mjs /path/to/evodsh-rsi-profile-0.1.0.tgz');
} else {
  await demo(resolve(archive));
}

async function demo(tarball) {
  const require = createRequire(import.meta.url);
  const sdk = require.resolve('@deepseek-ai/dsh-sdk-client/package.json');
  const dsh = join(dirname(require.resolve('@deepseek-ai/dsh/package.json', { paths: [sdk] })), 'lib/bin.js');
  const root = fileURLToPath(new URL('..', import.meta.url));
  const work = await mkdtemp(join(tmpdir(), 'evodsh-rsi-demo-'));
  const workspace = join(work, 'service');
  const stateDirectory = join(work, 'evidence');
  const config = join(work, 'rsi.json');
  const patch = join(work, 'model.patch.json');
  const expected = join(work, 'expected.txt');
  const answer = '14 days';
  const contract = 'Service request logs are retained for 14 days.\n';
  const observationFile = join(workspace, 'service-contract.txt');
  await mkdir(workspace);
  await writeFile(observationFile, contract);
  await writeFile(expected, answer + '\n');
  await writeFile(config, JSON.stringify({ workspace, stateDirectory, observationFile: 'service-contract.txt' }));
  console.error(`DSH profile and evidence: ${work}`);

  const env = {
    PATH: process.env.PATH,
    HOME: process.env.HOME,
    DSH_HOME: join(work, 'dsh-home'),
    EVODSH_RSI_CONFIG: config,
    EVODSH_DEMO_KEY: 'local-fixture',
    PYTHONDONTWRITEBYTECODE: '1',
    PYTHONPATH: join(root, 'src'),
  };
  const exec = promisify(execFile);
  const runDsh = (args, mode = 'active') => exec(process.execPath, [dsh, ...args], {
    cwd: workspace, env: { ...env, EVODSH_RSI_MODE: mode }, timeout: 180000, maxBuffer: 8 * 1024 * 1024,
  });
  const control = (...args) => exec(process.env.EVODSH_PYTHON || 'python3',
    [join(root, 'scripts/rsi_profile.py'), '--config', config, ...args], { cwd: workspace, env, timeout: 10000 });

  const observed = [];
  let regress = false;
  const server = createServer(async (req, res) => {
    try {
      assert.equal(req.url, '/v1/chat/completions');
      const chunks = [];
      for await (const chunk of req) chunks.push(chunk);
      const body = JSON.parse(Buffer.concat(chunks).toString('utf8'));
      const hasPreflight = body.messages.some(message => message.role === 'user' &&
        JSON.stringify(message.content).includes('EVoDSH preflight observation (service-contract.txt)') &&
        JSON.stringify(message.content).includes('retained for 14 days'));
      const hasRead = body.messages.some(message => message.role === 'tool' &&
        JSON.stringify(message.content).includes('retained for 14 days'));
      const answerNow = hasPreflight || hasRead;
      if (!answerNow) assert.ok(body.tools?.some(tool => tool.function?.name === 'read'));
      observed.push({ hasPreflight, hasRead });
      const id = 'chatcmpl-' + randomUUID();
      const base = { id, object: 'chat.completion.chunk', created: 1, model: body.model };
      const delta = answerNow ? { content: regress && hasPreflight ? '7 days' : answer } : {
        tool_calls: [{ index: 0, id: 'call_read_contract', type: 'function',
          function: { name: 'read', arguments: JSON.stringify({ file_path: 'service-contract.txt' }) } }],
      };
      const frames = [
        { ...base, choices: [{ index: 0, delta: { role: 'assistant', ...delta }, finish_reason: null }] },
        { ...base, choices: [{ index: 0, delta: {}, finish_reason: answerNow ? 'stop' : 'tool_calls' }] },
        { ...base, choices: [], usage: { prompt_tokens: 100, completion_tokens: 10, total_tokens: 110 } },
      ];
      res.writeHead(200, { 'content-type': 'text/event-stream' });
      res.end(frames.map(frame => 'data: ' + JSON.stringify(frame) + '\n\n').join('') + 'data: [DONE]\n\n');
    } catch (error) {
      res.writeHead(500, { 'content-type': 'text/plain' });
      res.end(String(error));
    }
  });
  await new Promise((resolveListen, reject) => {
    server.once('error', reject);
    server.listen(0, '127.0.0.1', resolveListen);
  });
  try {
    await writeFile(patch, JSON.stringify([
      ...['tool-registry-ptc', 'tool-registry-tool-search', 'llm-retry', 'session-title-llm',
        'session-title-first-prompt-llm', 'session-title-all-prompts-llm'].map(id => ({ id, disabled: true })),
      { id: 'agent-default-model', config: { provider: 'evodsh-fixture', model: 'fixture' } },
      { insert: [{ id: 'evodsh-fixture', name: '@deepseek-ai/dsh-llm-pi-ai/provider', config: {
        provider: 'evodsh-fixture', displayName: 'EVoDSH local fixture', apiKeyEnv: 'EVODSH_DEMO_KEY',
        api: 'openai-completions', baseURL: `http://127.0.0.1:${server.address().port}/v1`,
        compat: { supportsUsageInStreaming: true },
        models: [{ id: 'fixture', name: 'Fixture', contextWindow: 100000, maxTokens: 512 }],
      } }] },
    ]));
    await runDsh(['rsi-demo', '--from-default-profile', 'headless', '--dump-config']);
    await runDsh(['plugin', '--profile', 'rsi-demo', 'add', tarball]);

    const prompt = 'How long are service request logs retained? Read service-contract.txt if needed. Reply with only the duration.';
    async function runTask(mode, expectedAnswer = answer) {
      const { stdout } = await runDsh(['rsi-demo', '--patch', patch, '--approval-policy', 'never', '--json', prompt], mode);
      const events = stdout.trim().split('\n').map(line => JSON.parse(line));
      const result = events.findLast(event => event.sessionId && event.type === 'final');
      assert.ok(result, 'DSH did not emit a result with a session ID');
      assert.equal(result.text.trim(), expectedAnswer);
      return result.sessionId;
    }

    const baseline = await runTask('baseline');
    const trial = await runTask('trial');
    const pair = ['--pair', baseline, trial, expected];
    const comparison = JSON.parse((await control('compare', ...pair)).stdout);
    assert.equal(comparison.baseline.passed, 1);
    assert.equal(comparison.candidate.passed, 1);
    assert.equal(comparison.baseline.modelCalls, 2);
    assert.equal(comparison.candidate.modelCalls, 1);
    regress = true;
    const regressed = await runTask('trial', '7 days');
    regress = false;
    await assert.rejects(control('activate', '--pair', baseline, regressed, expected),
      err => err.code === 1 && JSON.parse(err.stdout).reason === 'per-task regression');
    assert.equal(JSON.parse((await control('activate', ...pair)).stdout).activated, true);
    await runTask('active');
    assert.deepEqual(observed.at(-1), { hasPreflight: true, hasRead: false });

    await writeFile(observationFile, contract + 'The contract was updated.\n');
    await runTask('active');
    assert.deepEqual(observed.at(-1), { hasPreflight: false, hasRead: true });
    await writeFile(observationFile, contract);

    await control('disable');
    await runTask('active');
    assert.deepEqual(observed.at(-2), { hasPreflight: false, hasRead: false });
    assert.deepEqual(observed.at(-1), { hasPreflight: false, hasRead: true });
    await runDsh(['plugin', '--profile', 'rsi-demo', 'remove', '@evodsh/rsi-profile']);
    const { stdout: cleanProfile } = await runDsh(['rsi-demo', '--dump-config']);
    assert.doesNotMatch(cleanProfile, /evodsh-rsi-profile/);
    console.log(JSON.stringify({ comparison, activationVerified: true, disableVerified: true, evidence: work }, null, 2));
  } finally {
    server.closeAllConnections();
    await new Promise(resolveClose => server.close(resolveClose));
  }
}
