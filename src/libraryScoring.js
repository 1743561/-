// Pure scoring helpers for the local code/idea library (no I/O).
export function queryTerms(q) {
  const raw = String(q || '').toLowerCase().trim()
  const stop = new Set(['python', 'javascript', 'typescript', 'java', 'code', 'script',
    '代码', '函数', '工具', '编程'])
  let parts = raw.split(/[\s,，、;/|]+/).filter(t => t.length >= 2)
  if (parts.length > 1) parts = parts.filter(t => !stop.has(t))
  return [...new Set([...parts, raw].filter(Boolean))]
}

export function rowScore(fields, terms) {
  let score = 0
  for (const [text, weight] of fields) {
    const low = String(text || '').toLowerCase()
    for (const t of terms) if (low.includes(t)) score += weight * Math.min(6, t.length)
  }
  return score
}

export function parseArray(text) {
  try { const v = JSON.parse(text || '[]'); return Array.isArray(v) ? v : [] } catch { return [] }
}

export function projectVisible(extraJson, pid) {
  if (!pid) return true
  let extra = {}
  try { extra = JSON.parse(extraJson || '{}') || {} } catch {}
  if (!extra.project_id) return true
  return extra.project_id === pid || extra.project_scope === 'global'
}
