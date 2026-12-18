import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { apply } from '../index.js'

const WORKSPACE = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..')
const FISH_HOME = path.join(os.homedir(), '.dsh-fish', 'home')

function makeCtx(sessionsMap, listeners) {
  return {
    get(name) {
      if (name === 'sessions') return { get: (id) => sessionsMap[id] }
      return undefined
    },
    on(event, fn) {
      listeners.set(event, fn)
      return () => listeners.delete(event)
    },
  }
}

test('records only sessions inside the workspace', async () => {
  const here = path.dirname(fileURLToPath(import.meta.url))
  fs.mkdirSync(path.join(here, '..', 'data'), { recursive: true })
  const tmp = fs.mkdtempSync(path.join(here, '..', 'data', 'tmp-host-'))
  const listeners = new Map()
  const sessions = {
    'in-1': { header: { cwd: WORKSPACE } },
    'sub-1': { header: { cwd: path.join(WORKSPACE, 'some-subdir') } },
    'out-1': { header: { cwd: path.join(os.tmpdir(), '1214-outside-workspace') } },
    'fish-1': { header: { cwd: path.join(FISH_HOME, 'room') } },
  }
  const ctx = makeCtx(sessions, listeners)
  const dispose = apply(ctx, {
    workspaceRoot: WORKSPACE, dataDir: tmp, profile: 'full',
    features: { ledger: true, events: true },
  })

  const stream = listeners.get('llm/stream')
  const preStep = listeners.get('agent/pre-step')
  assert.ok(stream && preStep)

  for (const id of ['in-1', 'out-1']) {
    preStep({
      agent: { id },
      turn: 1,
      step: 1,
      messages: [{ role: 'user', content: [{ type: 'text', text: '帮我修这个 python 函数的报错' }] }],
      modelSelection: { provider: 'p', model: 'm' },
    }, async () => ({ kind: 'enter', messages: [] }))
  }

  async function runStream(sessionId) {
    const inner = () => (async function* () {
      yield { type: 'usage', usage: { inputTokens: 10, outputTokens: 5, cacheReadTokens: 3 } }
      yield { type: 'finish', reason: { kind: 'stop' } }
    })()
    const iterable = stream({ sessionId, provider: 'deepseek-account', model: 'deepseek-flash' }, inner)
    for await (const chunk of iterable) { /* consume */ }
  }

  await runStream('in-1')
  await runStream('sub-1')
  await runStream('out-1')
  await runStream('fish-1')

  const ledger = fs.readFileSync(path.join(tmp, 'cost_ledger.jsonl'), 'utf8').trim().split('\n').map((l) => JSON.parse(l))
  assert.equal(ledger.length, 2)
  assert.equal(ledger[0].model_version, '1214')
  assert.equal(ledger[0].input_tokens, 13)
  assert.equal(ledger[0].output_tokens, 5)
  assert.equal(ledger[0].cache_hit_tokens, 3)
  assert.equal(ledger[0].schema_version, 3)
  assert.equal(ledger[0].task_bucket, 'code')

  const events = fs.readFileSync(path.join(tmp, 'host_events.jsonl'), 'utf8').trim().split('\n').map((l) => JSON.parse(l))
  const preSteps = events.filter((e) => e.type === 'pre_step')
  assert.equal(preSteps.length, 1)
  assert.equal(preSteps[0].sessionId, 'in-1')
  assert.equal(preSteps[0].bucket, 'code')
  assert.equal(preSteps[0].capability_gate, 'ok')

  dispose()
  fs.rmSync(tmp, { recursive: true, force: true })
})

test('refuses to activate when workspaceRoot points at the fish home', () => {
  const listeners = new Map()
  const ctx = makeCtx({}, listeners)
  const dispose = apply(ctx, { workspaceRoot: FISH_HOME, dataDir: path.join(FISH_HOME, 'x') })
  assert.equal(listeners.size, 0)
  dispose()
})

test('rejects dataDir outside the workspace', () => {
  const listeners = new Map()
  const ctx = makeCtx({}, listeners)
  assert.throws(() => apply(ctx, {
    workspaceRoot: WORKSPACE,
    dataDir: path.join(WORKSPACE, '..', '1214-outside-data'),
    profile: 'full',
  }), /dataDir/)
  assert.equal(listeners.size, 0)
})
