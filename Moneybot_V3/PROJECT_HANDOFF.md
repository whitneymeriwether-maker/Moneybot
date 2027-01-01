# Moneybot V3 persistent handoff

Updated 2027-01-01. Read before each run; update using current blob SHA before ending. Preserve prior failed attempts and evidence. Never include secrets.

## Mission
Ship operational automatic multi-asset paper trading first (SPY, QQQ, IWM), then expand. Only moneybot-v3-research and isolated V3 staging. No real orders, paid services, V2/main changes, capital/history resets, fabricated quotes or duplicate accounting. Fail closed on invalid quotes or ledger failures.

## Verified state
Dec 30 Neon project aged-dawn-32726851: 302 SPY cycles, latest 2026-12-11 18:30:25 UTC. automated_fills still has integer shares and lacks fee and strategy columns. Dec 22 Render service srv-dbkdbovlk1mc73fduf20 returned HTTP 503 /automated-paper and UndefinedColumn. Dec 30 logs empty; current HTTP status unverified. Existing migration in Moneybot_V3/postgres_paper_schema.sql was submitted Dec 22 but did not take effect; exact failure response unavailable. Do not repeat inspection as a substitute for repair.

## Jan 1 verified migration
At 21:31–21:32 UTC, with Whitney's approval, applied the existing SQL migration (blob aac1d13d26d8ad4997e948531622e2073a0cf17b) to Neon project aged-dawn-32726851, paper-staging branch br-rapid-band-bbbqjqj7, database/schema moneybot_v3_paper. Prepared migration on temporary branch, verified all expected schema changes and original counts, then completed it on staging; Neon returned applied=true and confirmed temporary branch cleanup. Independent read-back confirmed 302 cycles, 34 fills (all baseline strategy, fee 0), 0 positions, and 1 cash event. Verified fractional shares numeric(20,6), fee and realized P&L numeric(26,8), strategy column, cost basis numeric(26,8), symbol-generalized checks, and unique (symbol, quote_timestamp). No V2/main or real trading changes. Do not reapply migration without an actual demonstrated schema regression.

## Jan 1 dashboard and ledger validation
HTTP GET /, /healthz, /readyz, /automated-paper all returned 200. Health reported PAPER_ENABLED; readiness reported true based on historical persisted cycle; /automated-paper returned all 34 historical fills with automatic_paper_trading=true and real_money_trading=false. Render deployed revision a59d4f5086cf79576fba6ab6dfdacf03ecfcb798; no deployment needed for the migration. Independent Neon ledger reconciliation: deposits $1,000.00, realized P&L -$33.21 matches fill sum, unrealized $0, cash and equity $966.79, no positions or orphan fills. No new cycle yet verified. January 1 is market-closed; confirm new genuine SPY/QQQ/IWM cycles in the next eligible market session. Dot has a one-time read-only Monday check scheduled.

## Active task and next action
Migration, dashboard restoration and historical ledger reconciliation complete. Verify new persisted SPY/QQQ/IWM cycles during the next eligible market session. Run focused tests and deploy only if needed. No universe expansion before release. Coordinate with the Dot to avoid overlapping changes.

## Run protocol
Read this file first. Resume next action, not initial discovery. Record actual tool errors, attempted alternatives, commits, tests, deployment and database evidence, and one concrete next action. If blocked by permission or missing capability, state exactly what user action is required. Do not claim progress from diagnostics alone. Update this handoff at end even if blocked; preserve earlier evidence. Avoid overlapping mutations; use current SHA and explicit branch.
