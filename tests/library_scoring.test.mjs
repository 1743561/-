import test from 'node:test'
import assert from 'node:assert/strict'
import { queryTerms, rowScore, projectVisible } from '../src/libraryScoring.js'

test('queryTerms drops generic words and keeps raw query', () => {
  const terms = queryTerms('python code 缓存')
  assert.ok(terms.includes('缓存'))
  assert.ok(!terms.includes('python'))
})

test('rowScore sums weighted matches', () => {
  assert.equal(rowScore([['Cache LRU', 4], ['other', 1]], ['lru']), 12)
})

test('projectVisible keeps legacy, current project, and explicit global', () => {
  assert.equal(projectVisible('{}', 'proj-a'), true)
  assert.equal(projectVisible('{"project_id":"proj-a"}', 'proj-a'), true)
  assert.equal(projectVisible('{"project_id":"proj-b"}', 'proj-a'), false)
  assert.equal(projectVisible('{"project_id":"proj-b","project_scope":"global"}', 'proj-a'), true)
  assert.equal(projectVisible('{"project_id":"proj-b"}', null), true)
})
