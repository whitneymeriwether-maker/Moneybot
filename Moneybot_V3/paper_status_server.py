"""Moneybot V3 staging dashboard and authenticated paper-cycle trigger."""

import hmac
import json
import logging
import os
import sqlite3
from decimal import Decimal
from pathlib import Path
from paper_snapshot import paper_cash_snapshot
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


_STATUS = {
    "application": "Moneybot V3",
    "environment": "isolated staging",
    "mode": "research-and-paper-only",
    "trading_state": "NOT_ACTIVATED",
    "automatic_paper_trading": False,
    "real_money_trading": False,
    "market_data": "NOT_CONNECTED",
    "persistent_paper_ledger": "NOT_CONNECTED",
    "execution_time_risk_gate": "NOT_CONNECTED",
    "note": "Deployment smoke-test only. No trades, signals, or performance data.",
}

_LOG = logging.getLogger(__name__)


def _paper_state():
    from automated_paper_trader import read_trading_state

    return read_trading_state(os.environ["MONEYBOT_V3_DATABASE_URL"])


def _paper_dashboard_enabled():
    return os.environ.get("V3_PAPER_TRADING_ENABLED") in {"0", "1"}


def _paper_cycle_token():
    if (os.environ.get("V3_PAPER_TRADING_ENABLED") == "1"
            and os.environ.get("MONEYBOT_V3_DATABASE_URL")):
        return os.environ.get("V3_PAPER_CYCLE_TOKEN")
    return None


def _trading_state():
    return "PAPER_ENABLED" if _paper_cycle_token() else "NOT_ACTIVATED"


def _verified_paper_cycle():
    try:
        return bool(_paper_state().get("latest_cycle"))
    except Exception as error:
        _LOG.warning("Paper cycle verification failed (%s)", type(error).__name__)
        return False


_HTML = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Moneybot V3 | Paper Research Dashboard</title>
<style>
:root{font-family:system-ui,-apple-system,sans-serif;color:#e6edf5;background:#0d1522}
*{box-sizing:border-box}body{max-width:1120px;margin:auto;padding:30px 18px}
header{display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap}
h1{margin:0;font-size:1.7rem}h2{font-size:1rem;margin:0 0 14px}p{line-height:1.5}
.tag{background:#382f17;color:#ffdb87;padding:8px 12px;border-radius:20px;font-weight:700}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:14px;margin-top:22px}
section{background:#172338;border:1px solid #33445d;border-radius:12px;padding:20px}
.value{font-size:1.25rem;font-weight:700}.muted{color:#a9bad0}.warn{color:#ffdb87}
table{width:100%;border-collapse:collapse;text-align:left}td,th{padding:10px 4px;border-bottom:1px solid #33445d}
.full{grid-column:1/-1}code{color:#c8d9f2}a{color:#a5ceff}
</style></head><body>
<header><div><h1>Moneybot V3</h1><p class="muted">Isolated staging · research &amp; paper-only</p></div>
<span class="tag">NOT ACTIVATED</span></header>
<p class="warn"><strong>Actual state only — no demo balances, fabricated trades, or simulated performance are shown.</strong>
This dashboard is a read-only staging diagnostic, not an operating paper trader.</p>
<p><button id="refresh-now" type="button">Refresh status now</button> <span id="refresh-feedback" class="muted" role="status" aria-live="polite">Automatic refresh every 30 seconds</span></p>
<div class="grid">
<section><h2>System health</h2><p id="snapshot-time" class="muted" role="status" aria-live="polite">Snapshot not yet checked · data freshness unknown</p><div class="value" id="service-health" role="status" aria-live="polite">Checking service…</div><p id="readiness-health" class="warn" role="status" aria-live="polite">Trading readiness unverified</p><p class="muted">Live liveness check; trading readiness is separately verified and remains unavailable.</p><p><a href="/healthz">Liveness JSON</a> · <a href="/readyz">Readiness JSON</a></p></section>
<section><h2>Account state</h2><div class="value" id="paper-account-state">Not connected</div><p id="paper-account-movements" class="muted">Recorded cash movements unavailable.</p><p id="paper-account-recency" class="muted">Last journal entry unavailable.</p><p class="muted">Journal-derived cash is shown above only when a valid isolated journal is configured. Broker-verified cash, equity, buying power, and positions remain unavailable. No demo values.</p></section>
<section class="full"><h2>Recorded paper cash activity (NOT trades)</h2><p id="journal-activity-status" class="muted" role="status" aria-live="polite">Checking isolated journal…</p><table><thead><tr><th>UTC recorded time</th><th>Movement</th><th>Amount</th></tr></thead><tbody id="journal-activity-rows"></tbody></table><p class="muted">Up to 25 journal-only cash movements. No broker verification, trade fills, or performance.</p></section>
<section><h2>Paper trades</h2><p class="muted">Trade count unknown, not zero, unless an audited offline ledger is available. Offline fills are hypothetical, not authenticated executions.</p><div class="value" id="ledger-summary">Offline ledger not configured</div><p id="ledger-detail" class="muted">No verified execution feed. Local hypothetical fills are not authenticated broker trades.</p></section>
<section class="full"><h2>Open local hypothetical positions (NOT market-valued)</h2><p id="hypothetical-position-status" class="muted">Checking audited local ledger…</p><table><thead><tr><th>Symbol</th><th>Shares</th><th>Recorded cost basis</th></tr></thead><tbody id="hypothetical-position-rows"></tbody></table><p class="muted">No live prices, market value, unrealized gain, or broker verification.</p></section>
<section class="full"><h2>Recent hypothetical fills (NOT broker trades)</h2><p id="hypothetical-fill-status" class="muted">Checking audited local ledger…</p><table><thead><tr><th>UTC time</th><th>Symbol</th><th>Side</th><th>Shares</th><th>Price</th></tr></thead><tbody id="hypothetical-fill-rows"></tbody></table></section>
<section><h2>Risk limits</h2><div class="value warn">Execution gate unavailable</div><p class="muted">Research policy targets (not enforced here): 1.5% risk/trade, 3% daily loss, 50% exposure, 10% drawdown pause, 25% overnight exposure.</p></section>
<section><h2>Performance</h2><div class="value" id="offline-realized-pnl">Unavailable</div><p class="muted">No verified realized P&amp;L is available without an audited isolated ledger. Only audited LOCAL hypothetical realized P&amp;L may appear above. No market-valued return, drawdown, equity curve, authenticated execution, or profitability claim. No profitability claim.</p></section>
<section><h2>Integration status</h2><p id="integration-health" class="warn" role="status" aria-live="polite">Checking actual integration status…</p><table><tr><th>Component</th><th>Actual state</th></tr>
<tr><td>Market data</td><td>Not connected</td></tr><tr><td>Durable paper ledger</td><td>Not connected</td></tr>
<tr><td>Automatic paper execution</td><td>Disabled</td></tr><tr><td>Live orders</td><td>Disabled</td></tr></table></section>
<section class="full"><h2>Operational status</h2><p id="deployed-revision" class="muted">Deployment revision: checking…</p><p>Trading readiness: <strong class="warn">NOT READY</strong>.
No live-money or paper orders can be submitted by this service. Check <a href="/status">machine-readable status</a>.
This page deliberately does not equate a green health check with trading readiness.</p></section>
</div>
<script>
"use strict";
const health = document.getElementById("service-health");
const readiness = document.getElementById("readiness-health");
const integration = document.getElementById("integration-health");
const account = document.getElementById("paper-account-state");
const movements = document.getElementById("paper-account-movements");
const recency = document.getElementById("paper-account-recency");
const revision = document.getElementById("deployed-revision");
const activityStatus = document.getElementById("journal-activity-status");
const activityRows = document.getElementById("journal-activity-rows");
const ledgerSummary = document.getElementById("ledger-summary");
const ledgerDetail = document.getElementById("ledger-detail");
const offlinePnl = document.getElementById("offline-realized-pnl");
let refreshInProgress = false;
async function refreshHealth() {
  // Prevent slow polls from racing newer snapshots and overwriting their state.
  if (refreshInProgress) return;
  refreshInProgress = true;
  document.getElementById("refresh-now").disabled = true;
  document.getElementById("refresh-feedback").textContent = "Refreshing status…";
  try {
  try {
    const response = await fetch("/version", {cache: "no-store", signal: AbortSignal.timeout(10000)});
    if (!response.ok) throw new Error("version unavailable");
    const data = await response.json();
    revision.textContent = typeof data.git_commit === "string" && /^[0-9a-f]{40}$/.test(data.git_commit)
      ? "Deployed Git revision: " + data.git_commit
      : "Deployment revision unavailable · cannot establish code provenance";
  } catch (_) {
    revision.textContent = "Deployment revision unavailable · cannot establish code provenance";
  }
  try {
    const response = await fetch("/healthz", {cache: "no-store", signal: AbortSignal.timeout(10000)});
    if (!response.ok) throw new Error("Health endpoint unavailable");
    const data = await response.json();
    health.textContent = data.service === "up" && data.trading_state === "NOT_ACTIVATED"
      ? "Service reachable · trading disabled"
      : "Unexpected health response · trading unverified";
  } catch (_) {
    health.textContent = "Service health unavailable · trading unverified";
  }
  // The read-only status snapshot is independently checked on every poll.
  // A missing or inconsistent status response must never be treated as connected.
  try {
    const response = await fetch("/status", {cache: "no-store", signal: AbortSignal.timeout(10000)});
    if (!response.ok) throw new Error("Status endpoint unavailable");
    const data = await response.json();
    integration.textContent = data.application === "Moneybot V3"
      && data.trading_state === "NOT_ACTIVATED"
      && data.automatic_paper_trading === false
      && data.real_money_trading === false
      && data.market_data === "NOT_CONNECTED"
      && data.persistent_paper_ledger === "NOT_CONNECTED"
      && data.execution_time_risk_gate === "NOT_CONNECTED"
      ? "Verified snapshot: integrations NOT CONNECTED · trading disabled"
      : "Unexpected status response · integrations unverified";
  } catch (_) {
    integration.textContent = "Integration status unavailable · trading unverified";
  }
  try {
    const response = await fetch("/paper-account", {cache: "no-store", signal: AbortSignal.timeout(10000)});
    if (!response.ok) throw new Error("journal unavailable");
    const data = await response.json();
    const amountIsValid = value => typeof value === "string"
      && /^(0|[1-9][0-9]*)(\.[0-9]{2})$/.test(value)
      && value.length <= 32;
    const valid = data.available === true
      && data.source === "isolated_paper_journal"
      && data.verification === "journal_only_not_broker_or_market_verified"
      && data.trading_ready === false
      && amountIsValid(data.cash)
      && amountIsValid(data.deposits)
      && amountIsValid(data.withdrawals)
      // Never display a contradictory cash projection even when metadata looks valid.
      && (BigInt(data.deposits.replace(".", "")) - BigInt(data.withdrawals.replace(".", "")) === BigInt(data.cash.replace(".", "")))
      && Number.isSafeInteger(data.event_count) && data.event_count >= 0
      && (data.event_count === 0 ? data.last_recorded_at === null
        : typeof data.last_recorded_at === "string"
          && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?\+00:00$/.test(data.last_recorded_at)
          && !Number.isNaN(Date.parse(data.last_recorded_at)))
      && data.paper_trades === null && data.performance === null;
    account.textContent = valid
      ? "Journal-only cash: " + data.cash + " · NOT broker verified"
      : "Paper account unverified";
    recency.textContent = valid
      ? (data.last_recorded_at === null ? "No journal events recorded" : "Last journal entry (UTC): " + data.last_recorded_at + " · NOT market-data freshness")
      : "Last journal entry unverified";
    movements.textContent = valid
      ? "Journal-only deposits: " + data.deposits + " · withdrawals: " + data.withdrawals
        + " · recorded events: " + data.event_count + " · NOT verified fills"
      : "Recorded cash movements unavailable · no verified fills";
  } catch (_) {
    account.textContent = "Paper account unavailable · no verified balance";
    movements.textContent = "Recorded cash movements unavailable · no verified fills";
    recency.textContent = "Last journal entry unavailable";
  }
  // Validate the entire activity response before displaying any rows.
  // textContent prevents persisted journal strings from becoming HTML.
  activityRows.replaceChildren();
  try {
    const response = await fetch("/paper-journal-activity", {cache: "no-store", signal: AbortSignal.timeout(10000)});
    if (!response.ok) throw new Error("activity unavailable");
    const data = await response.json();
    const amountValid = value => typeof value === "string"
      && /^(0|[1-9][0-9]*)\.[0-9]{2}$/.test(value) && value.length <= 32;
    const timestampValid = value => typeof value === "string"
      && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?\+00:00$/.test(value)
      && !Number.isNaN(Date.parse(value));
    const valid = data.available === true && data.source === "isolated_paper_journal"
      && data.verification === "journal_only_not_broker_or_market_verified"
      && data.activity_type === "cash_movements_not_trades"
      && data.trading_ready === false && Array.isArray(data.events)
      && data.events.length <= 25
      && data.events.every((event, index) => event && Number.isSafeInteger(event.sequence)
        && event.sequence > 0 && (index === 0 || event.sequence > data.events[index - 1].sequence)
        && (event.type === "paper_deposit" || event.type === "paper_withdrawal")
        && amountValid(event.amount) && timestampValid(event.recorded_at));
    if (!valid) throw new Error("invalid activity");
    for (const event of data.events) {
      const row = document.createElement("tr");
      for (const value of [event.recorded_at, event.type === "paper_deposit" ? "Deposit" : "Withdrawal", event.amount]) {
        const cell = document.createElement("td");
        cell.textContent = value;
        row.appendChild(cell);
      }
      activityRows.appendChild(row);
    }
    activityStatus.textContent = data.events.length
      ? "Journal-only cash movements · NOT verified paper trades"
      : "No cash movements recorded in isolated journal · NOT a trade count";
  } catch (_) {
    activityRows.replaceChildren();
    activityStatus.textContent = "Cash activity unavailable or unverified · no trades inferred";
  }
  // The fill table may only be trusted after the independently audited summary passes.
  let verifiedLedgerFillCount = null;
  let verifiedLedgerPositionCount = null;
  // Offline ledger is independent of the cash journal and is never called actual execution.
  try {
    const response = await fetch("/paper-ledger-summary", {cache: "no-store", signal: AbortSignal.timeout(10000)});
    if (!response.ok) throw new Error("ledger unavailable");
    const data = await response.json();
    if (data.available !== true || data.source !== "local_hypothetical_sqlite_ledger"
        || data.verification !== "audited_local_records_not_broker_verified"
        || data.trading_ready !== false || !Number.isSafeInteger(data.fill_count)
        || data.fill_count < 0 || !Number.isSafeInteger(data.position_count)
        || data.position_count < 0 || typeof data.cash !== "string"
        || !/^(0|[1-9][0-9]*)\.[0-9]{2}$/.test(data.cash) || typeof data.realized_pnl !== "string"
        || !/^-?(0|[1-9][0-9]*)\.[0-9]{2}$/.test(data.realized_pnl)
        || data.marked_equity !== null || data.performance !== null) throw new Error("unverified ledger");
    verifiedLedgerFillCount = data.fill_count;
    verifiedLedgerPositionCount = data.position_count;
    offlinePnl.textContent = "Audited local hypothetical realized P&L: " + data.realized_pnl + " · NOT market-verified";
    ledgerSummary.textContent = data.fill_count + " locally recorded hypothetical fills";
    ledgerDetail.textContent = "Audited local ledger only · cash " + data.cash
      + " · open symbols " + data.position_count
      + " · NOT broker-verified, market-valued, or trading-ready.";
  } catch (_) {
    offlinePnl.textContent = "Unavailable · no verified performance";
    ledgerSummary.textContent = "Offline ledger unavailable or unverified";
    ledgerDetail.textContent = "No authenticated paper execution or verified trade count.";
  }
  // Positions are local cost records, never marked equity or broker holdings.
  const positionRows = document.getElementById("hypothetical-position-rows");
  const positionStatus = document.getElementById("hypothetical-position-status");
  positionRows.replaceChildren();
  try {
    const response = await fetch("/paper-ledger-positions", {cache: "no-store", signal: AbortSignal.timeout(10000)});
    if (!response.ok) throw new Error("positions unavailable");
    const data = await response.json();
    const valid = data.available === true && data.source === "local_hypothetical_sqlite_ledger"
      && data.verification === "audited_local_records_not_broker_verified"
      && data.trading_ready === false && data.market_valued === false
      && Number.isSafeInteger(data.fill_count) && data.fill_count === verifiedLedgerFillCount
      && Array.isArray(data.positions) && data.positions.length <= 100
      && data.positions.length === data.position_count
      && data.position_count === verifiedLedgerPositionCount
      && data.positions.every((p, i) => p && typeof p.symbol === "string"
        && /^[A-Z][A-Z0-9.\-]{0,14}$/.test(p.symbol)
        && (i === 0 || data.positions[i - 1].symbol < p.symbol)
        && Number.isSafeInteger(p.quantity) && p.quantity > 0
        && typeof p.cost_basis === "string"
        && /^(0|[1-9][0-9]*)\.[0-9]{2}$/.test(p.cost_basis));
    if (!valid) throw new Error("unverified positions");
    for (const p of data.positions) {
      const row = document.createElement("tr");
      for (const value of [p.symbol, String(p.quantity), p.cost_basis]) {
        const cell = document.createElement("td");
        cell.textContent = value;
        row.appendChild(cell);
      }
      positionRows.appendChild(row);
    }
    positionStatus.textContent = data.positions.length
      ? "Audited LOCAL hypothetical holdings · NOT broker or market verified"
      : "No open positions in audited local hypothetical ledger";
  } catch (_) {
    positionRows.replaceChildren();
    positionStatus.textContent = "Local hypothetical positions unavailable or unverified";
    // A failed positions audit invalidates the whole ledger snapshot, not just
    // holdings. Never show an apparently audited P&L beside rejected positions.
    verifiedLedgerFillCount = null;
    verifiedLedgerPositionCount = null;
    offlinePnl.textContent = "Unavailable · inconsistent or unverified ledger";
    ledgerSummary.textContent = "Offline ledger unavailable or inconsistent";
    ledgerDetail.textContent = "No authenticated paper execution or verified trade count.";
  }
  // Render only audited hypothetical fills, never inferred or broker-verified trades.
  const fillRows = document.getElementById("hypothetical-fill-rows");
  const fillStatus = document.getElementById("hypothetical-fill-status");
  fillRows.replaceChildren();
  try {
    const response = await fetch("/paper-ledger-fills", {cache: "no-store", signal: AbortSignal.timeout(10000)});
    if (!response.ok) throw new Error("fills unavailable");
    const data = await response.json();
    const money = v => typeof v === "string" && /^(0|[1-9][0-9]*)\.[0-9]{2}$/.test(v) && v.length <= 32;
    const valid = data.available === true && data.source === "local_hypothetical_sqlite_ledger"
      && data.verification === "audited_local_records_not_broker_verified"
      && data.trading_ready === false && Number.isSafeInteger(data.fill_count)
      && data.fill_count >= 0 && Array.isArray(data.fills) && data.fills.length <= 25
      && data.fills.length <= data.fill_count && data.fills.every(e => e
        && typeof e.timestamp_utc === "string" && !Number.isNaN(Date.parse(e.timestamp_utc))
        && typeof e.symbol === "string" && /^[A-Z][A-Z0-9.\-]{0,14}$/.test(e.symbol)
        && (e.side === "BUY" || e.side === "SELL")
        && Number.isSafeInteger(e.quantity) && e.quantity > 0
        && money(e.price) && money(e.fee));
    if (!valid || verifiedLedgerFillCount === null
        || data.fill_count !== verifiedLedgerFillCount
        || (data.fill_count > 0 && data.fills.length === 0))
      throw new Error("inconsistent or unverified hypothetical fills");
    for (const e of data.fills) {
      const row = document.createElement("tr");
      for (const value of [e.timestamp_utc, e.symbol, e.side, String(e.quantity), e.price]) {
        const cell = document.createElement("td");
        cell.textContent = value;
        row.appendChild(cell);
      }
      fillRows.appendChild(row);
    }
    fillStatus.textContent = data.fills.length
      ? "Audited LOCAL HYPOTHETICAL fills · NOT authenticated broker executions"
      : "No local hypothetical fills recorded";
  } catch (_) {
    fillRows.replaceChildren();
    fillStatus.textContent = "Hypothetical fill history unavailable or unverified";
    // The summary and recent fills are separate HTTP reads. If they disagree,
    // neither the purported fill count nor hypothetical P&L is trustworthy.
    // Fail the entire offline-ledger panel closed rather than showing a
    // misleading audited summary beside rejected transaction history.
    // Reject positions from the same inconsistent ledger snapshot as well.
    // Otherwise valid-looking holdings could remain beside a failed fill audit.
    positionRows.replaceChildren();
    positionStatus.textContent = "Local hypothetical positions unavailable or inconsistent";
    offlinePnl.textContent = "Unavailable · inconsistent or unverified ledger";
    ledgerSummary.textContent = "Offline ledger unavailable or inconsistent";
    ledgerDetail.textContent = "No authenticated paper execution or verified trade count.";
  }
  // Readiness is separate from liveness. Never present an unexpected 200,
  // invalid JSON, or network failure as permission to trade.
  try {
    const response = await fetch("/readyz", {cache: "no-store", signal: AbortSignal.timeout(10000)});
    const data = await response.json();
    readiness.textContent = response.status === 503 && data.ready_for_automatic_paper_trading === false
      ? "Paper execution NOT READY · safeguards unvalidated"
      : "Unexpected readiness response · trading unverified";
  } catch (_) {
    readiness.textContent = "Trading readiness unavailable · trading unverified";
  }
  } finally {
    document.getElementById("snapshot-time").textContent = "Last refresh attempt (UTC): " + new Date().toISOString() + " · failed endpoints remain unverified";
    refreshInProgress = false;
    document.getElementById("refresh-now").disabled = false;
    document.getElementById("refresh-feedback").textContent = "Refresh completed · check individual panels for unavailable data";
  }
}
document.getElementById("refresh-now").addEventListener("click", refreshHealth);
refreshHealth();
setInterval(refreshHealth, 30000);
</script></body></html>"""


def _read_cash_journal():
    """Prefer explicitly configured V3 Postgres; never fall back on failure."""
    dsn = os.environ.get("MONEYBOT_V3_DATABASE_URL")
    journal_path = os.environ.get("MONEYBOT_V3_PAPER_JOURNAL_PATH")
    if dsn is not None:
        if journal_path:
            raise ValueError("Ambiguous journal configuration")
        try:
            from postgres_cash_reader import read_cash_events
            snapshot, events = read_cash_events(dsn)
        except Exception:
            # Driver/network errors must not expose credentials or fall back.
            raise ValueError("V3 database unavailable") from None
        if not events:
            raise ValueError("V3 cash journal not initialized")
        return snapshot, events
    if not journal_path or not Path(journal_path).is_file():
        raise ValueError("missing journal")
    from paper_journal import PaperJournal
    from paper_snapshot import project_cash_events
    events = PaperJournal(journal_path).events()
    return project_cash_events(events), events


class StatusHandler(BaseHTTPRequestHandler):
    """Read-only dashboard with a separately authenticated scheduler route."""

    def _send(self, status, body, content_type):
        payload = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if not getattr(self, "_head_only", False):
            self.wfile.write(payload)

    def do_HEAD(self):
        """Expose the same status as GET without a response body.

        Render and other uptime probes may issue HEAD before GET. A HEAD
        request must not make the staging service appear unhealthy.
        """
        self._head_only = True
        try:
            self.do_GET()
        finally:
            # HEAD must not suppress a subsequent GET on a reused connection.
            self._head_only = False

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/":
            if _paper_dashboard_enabled():
                from automated_paper_dashboard import HTML
                self._send(200, HTML, "text/html; charset=utf-8")
            else:
                self._send(200, _HTML, "text/html; charset=utf-8")
        elif path == "/healthz":
            self._send(
                200,
                json.dumps({"service": "up", "trading_state": _trading_state()}),
                "application/json; charset=utf-8",
            )
        elif path == "/version":
            revision = os.environ.get("RENDER_GIT_COMMIT", "")
            self._send(200, json.dumps({"git_commit": revision if len(revision) == 40 and all(ch in "0123456789abcdef" for ch in revision) else None}), "application/json; charset=utf-8")
        elif path == "/status":
            status = _STATUS
            if _paper_dashboard_enabled():
                enabled = bool(_paper_cycle_token())
                verified = _verified_paper_cycle()
                status = {
                    **_STATUS,
                    "trading_state": _trading_state(),
                    "automatic_paper_trading": enabled,
                    "verified_paper_cycle": verified,
                    "market_data": "VERIFIED_ON_LAST_CYCLE" if verified else "UNVERIFIED",
                    "persistent_paper_ledger": "CYCLE_PERSISTED" if verified else "UNVERIFIED",
                    "execution_time_risk_gate": "PAPER_SIMULATION_ONLY",
                    "note": "Use /automated-paper for persisted account and cycle results.",
                }
            self._send(200, json.dumps(status), "application/json; charset=utf-8")
        elif path == "/automated-paper":
            try:
                payload = json.dumps({
                    **_paper_state(),
                    "automatic_paper_trading": bool(_paper_cycle_token()),
                    "real_money_trading": False,
                })
            except Exception as error:
                _LOG.warning("Automated paper account unavailable (%s)", type(error).__name__)
                self._send(503, '{"reason":"paper account unavailable"}', "application/json; charset=utf-8")
                return
            self._send(200, payload, "application/json; charset=utf-8")
        elif path == "/paper-account":
            if not any(k in os.environ for k in ("MONEYBOT_V3_DATABASE_URL", "MONEYBOT_V3_PAPER_JOURNAL_PATH")):
                self._send(503, json.dumps({"available": False, "reason": "journal not configured"}), "application/json; charset=utf-8")
                return
            try:
                snapshot, _ = _read_cash_journal()
            except (ValueError, OSError, RuntimeError, KeyError, TypeError, sqlite3.DatabaseError):
                self._send(503, json.dumps({"available": False, "reason": "journal invalid or unavailable"}), "application/json; charset=utf-8")
                return
            self._send(200, json.dumps({"available": True, **snapshot}), "application/json; charset=utf-8")
        elif path == "/paper-journal-activity":
            # Cash movements only. Never expose payloads or call observations fills.
            if not any(k in os.environ for k in ("MONEYBOT_V3_DATABASE_URL", "MONEYBOT_V3_PAPER_JOURNAL_PATH")):
                self._send(503, json.dumps({"available": False, "reason": "journal not configured"}), "application/json; charset=utf-8")
                return
            try:
                _, events = _read_cash_journal()
                activity = [
                    {"sequence": e["sequence"], "type": e["event_type"],
                     "amount": e["amount"], "recorded_at": e["recorded_at"]}
                    for e in events[-25:]
                ]
            except (ValueError, OSError, RuntimeError, KeyError, TypeError, sqlite3.DatabaseError):
                self._send(503, json.dumps({"available": False, "reason": "journal invalid or unavailable"}), "application/json; charset=utf-8")
                return
            self._send(200, json.dumps({
                "available": True, "source": "isolated_paper_journal",
                "verification": "journal_only_not_broker_or_market_verified",
                "activity_type": "cash_movements_not_trades", "trading_ready": False,
                "events": activity,
            }), "application/json; charset=utf-8")
        elif path == "/paper-ledger-summary":
            # Read-only offline accounting, never a market or execution claim.
            ledger_path = os.environ.get("MONEYBOT_V3_OFFLINE_LEDGER_PATH")
            if not ledger_path or not Path(ledger_path).is_file():
                self._send(503, json.dumps({"available": False, "reason": "offline ledger not configured"}), "application/json; charset=utf-8")
                return
            try:
                from paper_ledger import PaperLedger
                # Open strictly read-only: no BEGIN IMMEDIATE, reseeding, or sidecar files.
                ledger = PaperLedger.open_readonly(ledger_path)
                audit = ledger.audit_history()
                snapshot = ledger.snapshot()
                if (audit["audited_fills"] != snapshot["fill_count"]
                    or audit["cash"] != snapshot["cash"]
                    or audit["realized_pnl"] != snapshot["realized_pnl"]):
                    raise ValueError("inconsistent offline ledger")
                result = {
                    "available": True, "source": "local_hypothetical_sqlite_ledger",
                    "verification": "audited_local_records_not_broker_verified",
                    "trading_ready": False, "fill_count": snapshot["fill_count"],
                    "position_count": len(snapshot["positions"]),
                    "cash": snapshot["cash"], "realized_pnl": snapshot["realized_pnl"],
                    "marked_equity": None, "performance": None,
                }
            except (ValueError, OSError, RuntimeError, KeyError, TypeError, sqlite3.DatabaseError):
                self._send(503, json.dumps({"available": False, "reason": "offline ledger invalid or unavailable"}), "application/json; charset=utf-8")
                return
            self._send(200, json.dumps(result), "application/json; charset=utf-8")
        elif path == "/paper-ledger-positions":
            # Audited cost records only: no quotes, broker positions, or valuation.
            ledger_path = os.environ.get("MONEYBOT_V3_OFFLINE_LEDGER_PATH")
            if not ledger_path or not Path(ledger_path).is_file():
                self._send(503, json.dumps({"available": False, "reason": "offline ledger not configured"}), "application/json; charset=utf-8")
                return
            try:
                from paper_ledger import PaperLedger
                ledger = PaperLedger.open_readonly(ledger_path)
                audit = ledger.audit_history()
                snapshot = ledger.snapshot()
                if (audit["audited_fills"] != snapshot["fill_count"]
                    or audit["cash"] != snapshot["cash"]
                    or audit["realized_pnl"] != snapshot["realized_pnl"]
                    or len(snapshot["positions"]) > 100):
                    raise ValueError("inconsistent offline ledger")
                positions = [
                    {"symbol": symbol, "quantity": item["quantity"],
                     "cost_basis": item["cost_basis"]}
                    for symbol, item in sorted(snapshot["positions"].items())
                ]
            except (ValueError, OSError, RuntimeError, KeyError, TypeError, sqlite3.DatabaseError):
                self._send(503, json.dumps({"available": False, "reason": "offline ledger invalid or unavailable"}), "application/json; charset=utf-8")
                return
            self._send(200, json.dumps({
                "available": True, "source": "local_hypothetical_sqlite_ledger",
                "verification": "audited_local_records_not_broker_verified",
                "trading_ready": False, "market_valued": False,
                "fill_count": snapshot["fill_count"],
                "position_count": len(positions), "positions": positions,
            }), "application/json; charset=utf-8")
        elif path == "/paper-ledger-fills":
            # Explicitly hypothetical, locally recorded fills; never broker executions.
            ledger_path = os.environ.get("MONEYBOT_V3_OFFLINE_LEDGER_PATH")
            if not ledger_path or not Path(ledger_path).is_file():
                self._send(503, json.dumps({"available": False, "reason": "offline ledger not configured"}), "application/json; charset=utf-8")
                return
            try:
                from paper_ledger import PaperLedger
                ledger = PaperLedger.open_readonly(ledger_path)
                audit = ledger.audit_history()
                snapshot = ledger.snapshot()
                if (audit["audited_fills"] != snapshot["fill_count"]
                    or audit["cash"] != snapshot["cash"]
                    or audit["realized_pnl"] != snapshot["realized_pnl"]):
                    raise ValueError("inconsistent offline ledger")
                with ledger._connect() as db:
                    rows = db.execute(
                        """SELECT timestamp_utc, symbol, side, quantity, price_cents, fee_cents
                           FROM paper_fills ORDER BY rowid DESC LIMIT 25"""
                    ).fetchall()
                events = [
                    {"timestamp_utc": stamp, "symbol": symbol, "side": side,
                     "quantity": quantity, "price": str((Decimal(price) / 100).quantize(Decimal("0.01"))),
                     "fee": str((Decimal(fee) / 100).quantize(Decimal("0.01")))}
                    for stamp, symbol, side, quantity, price, fee in rows
                ]
            except (ValueError, OSError, RuntimeError, KeyError, TypeError, sqlite3.DatabaseError):
                self._send(503, json.dumps({"available": False, "reason": "offline ledger invalid or unavailable"}), "application/json; charset=utf-8")
                return
            self._send(200, json.dumps({
                "available": True, "source": "local_hypothetical_sqlite_ledger",
                "verification": "audited_local_records_not_broker_verified",
                "trading_ready": False, "fill_count": snapshot["fill_count"],
                "fills": events,
            }), "application/json; charset=utf-8")
        elif path == "/readyz":
            if _paper_cycle_token():
                ready = _verified_paper_cycle()
                self._send(200 if ready else 503, json.dumps({
                    "ready_for_automatic_paper_trading": ready,
                    "reason": "A paper cycle is persisted" if ready else "No verified paper cycle",
                }), "application/json; charset=utf-8")
                return
            self._send(
                503,
                json.dumps({
                    "ready_for_automatic_paper_trading": False,
                    "reason": "Required integrations and safeguards unvalidated",
                }),
                "application/json; charset=utf-8",
            )
        else:
            self._send(404, '{"error":"not found"}', "application/json; charset=utf-8")

    def do_POST(self):
        if self.path == "/api/paper-cycle":
            token = _paper_cycle_token()
            if token:
                received = self.headers.get_all("Authorization", [])
                expected = f"Bearer {token}".encode("utf-8")
                if len(received) != 1 or not hmac.compare_digest(received[0].encode("utf-8"), expected):
                    self._send(401, '{"error":"unauthorized"}', "application/json; charset=utf-8")
                    return
                try:
                    from automated_paper_schedule import run_scheduled_cycle
                    result = run_scheduled_cycle()
                    payload = json.dumps(result)
                    _LOG.info("Scheduled paper cycle result: %s", result["status"])
                except Exception as error:
                    _LOG.warning("Scheduled paper cycle failed (%s)", type(error).__name__)
                    self._send(503, '{"error":"paper cycle failed"}', "application/json; charset=utf-8")
                    return
                self._send(200, payload, "application/json; charset=utf-8")
                return
        self._send(405, '{"error":"read-only service"}', "application/json; charset=utf-8")

    # Explicitly reject every state-changing HTTP method with the same
    # fail-closed response, including on order-like paths.
    def _reject_method(self):
        self._send(405, '{"error":"read-only service"}', "application/json; charset=utf-8")

    do_PUT = _reject_method
    do_PATCH = _reject_method
    do_DELETE = _reject_method
    # Do not advertise alternate methods or expose request reflection.
    do_OPTIONS = _reject_method
    do_TRACE = _reject_method
    do_CONNECT = _reject_method


def main():
    raw_port = os.environ.get("PORT", "10000")
    if not raw_port.isascii() or not raw_port.isdecimal():
        raise ValueError("Invalid PORT")
    port = int(raw_port)
    if not 1 <= port <= 65535:
        raise ValueError("Invalid PORT")
    server = ThreadingHTTPServer(("0.0.0.0", port), StatusHandler)
    logging.basicConfig(level=logging.INFO)
    print(f"Moneybot V3 staging status service; trading {_trading_state()}", flush=True)
    if _paper_dashboard_enabled():
        try:
            _paper_state()
        except Exception as error:
            _LOG.warning("V3 paper ledger unavailable (%s)", type(error).__name__)
        else:
            _LOG.info("V3 paper ledger readable")
        keys_present = all(os.environ.get(key, "").strip() for key in (
            "APCA_API_KEY_ID", "APCA_API_SECRET_KEY",
        ))
        _LOG.info("Alpaca IEX credentials %s", "configured" if keys_present else "missing")
    # Free staging wakes on HTTP traffic; run locally as well as accepting authenticated triggers.
    # The existing transactional interval key prevents duplicate accounting across triggers.
    if _paper_cycle_token():
        from threading import Thread
        from time import sleep

        def paper_loop():
            from automated_paper_schedule import run_scheduled_cycle
            while True:
                try:
                    result = run_scheduled_cycle()
                    _LOG.info("Internal paper scheduler: %s", result["status"])
                except Exception as error:
                    _LOG.warning("Internal paper scheduler failed (%s)", type(error).__name__)
                sleep(60)

        Thread(target=paper_loop, name="v3-paper-scheduler", daemon=True).start()
    server.serve_forever()


if __name__ == "__main__":
    main()
