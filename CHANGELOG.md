# Changelog

All notable changes to this project are documented here. Format follows Keep a Changelog.

## v0.1.0 - 2026-12-17

### Added
- Initial open-source release of the 1214 DSH plugin: task bucketing, ledger, verification,
  mainline hallucination checks, confidence/effort/semantic-uncertainty labs, code/idea library,
  library retrieval with GitHub auto-collection, and weekly code harvesting.
- `NEXT_TASKS.md`, `HARVEST_PLAN.md`, `TEST_REPORT.md`, unit tests.
- FTS5 code/idea indexes with LIKE fallback and recall/latency benchmark.
- Contract verification (`contract.tests` in an isolated subprocess), outcomes and steer wiring.
- Project isolation (`project_id`), rule-based user-project judge, and explicit global lookups.
- L1→L2/L3 reverse pipeline with anchors, pending area and multi-source confidence gates.
- Weekly harvest report, repo queue (GitHub/GitLab), candidate pool and review-failure report.
- Structural decomposition of third-party code and architecture visibility audit.
- Atomic JSON report writes, migration/schema version checks and architecture docs.

### Security
- M-07 workspace-root validation against over-broad roots.
- M-10 license gate for URL imports and export license filtering.
- M-08 read allowlist, export redaction, purge, and feature gates for ledger/events/pierce.
- URL import SSRF/file-read guard (public http/https only; validated redirects).
- dataDir/ledgerPath/eventsPath must stay within workspaceRoot; contract tests skipped for unverified records unless explicitly allowed.
