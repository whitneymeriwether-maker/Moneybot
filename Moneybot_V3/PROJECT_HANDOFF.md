# Moneybot V3 persistent handoff

Updated 2026-12-30. Read before each run; update using current blob SHA before ending. Preserve prior failed attempts and evidence. Never include secrets.

## Mission
Ship operational automatic multi-asset paper trading first (SPY, QQQ, IWM), then expand. Only moneybot-v3-research and isolated V3 staging. No real orders, paid services, V2/main changes, capital/history resets, fabricated quotes or duplicate accounting. Fail closed on invalid quotes or ledger failures.

## Verified state
Dec 30 Neon project aged-dawn-32726851: 302 SPY cycles, latest 2026-12-11 18:30:25 UTC. automated_fills still has integer shares and lacks fee and strategy columns. Dec 22 Render service srv-dbkdbovlk1mc73fduf20 returned HTTP 503 /automated-paper and UndefinedColumn. Dec 30 logs empty; current HTTP status unverified. Existing migration in Moneybot_V3/postgres_paper_schema.sql was submitted Dec 22 but did not take effect; exact failure response unavailable. Do not repeat inspection as a substitute for repair.

## Active task and next action
Apply existing compatibility migration to isolated staging using an authorized transactional migration path. If blocked, capture exact error and use a permitted alternative (e.g. Neon prepared migration workflow or existing deployment migration). Do not bypass approval requirements. Verify schema, preserved cycle count, ledger reconciliation, dashboard HTTP 200, and new persisted cycles across all three symbols. Run focused tests and deploy only if needed. No universe expansion before release.

## Run protocol
Read this file first. Resume next action, not initial discovery. Record actual tool errors, attempted alternatives, commits, tests, deployment and database evidence, and one concrete next action. If blocked by permission or missing capability, state exactly what user action is required. Do not claim progress from diagnostics alone. Update this handoff at end even if blocked; preserve earlier evidence. Avoid overlapping mutations; use current SHA and explicit branch.
