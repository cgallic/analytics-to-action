# analytics-to-action

A small, guardrailed runner that turns marketing analytics into **safe, reversible actions** — and routes anything risky to a human approval queue.

It runs a five-stage pipeline:

```
collect → analyze → decide → act → report
```

- **collect** — pull data from pluggable collectors. The defaults are **offline fixtures** (no network, no vendor SDKs). One failing source never kills the run.
- **analyze** — turn raw data into typed signals using guardrail thresholds.
- **decide** — split signals into **AUTO-safe** actions (SEO content tasks, capped per day) and **risky-GATED** actions (ad scale/pause, spend breaches, traffic/lead anomalies).
- **act** — in dry-run (the default) nothing is written; with `--live`, AUTO actions append to a backlog, GATED actions append to an approval queue, and a Discord summary is sent (no-op unless a webhook env var is set).
- **report** — write `report.md` + `report.json`.

The reference runner **never writes to an ad platform**. Spend-touching changes are always gated for a human.

## Safety model

| Stage | Default behaviour |
|---|---|
| Writes | None unless `--live` is passed (dry-run is the default). |
| Auto-safe actions | Only SEO content tasks, capped by `max_auto_actions_per_day`. Overflow is gated. |
| Risky actions | Ad scale/pause, spend-cap breaches, traffic/lead anomalies — always gated, never auto-executed. |
| Ad writes | Disabled. `auto_execute_ad_changes` is a documented kill-switch that stays `false`. |
| Notifications | Discord only, no-op unless `DISCORD_WEBHOOK_URL` is set. No webhook is ever hardcoded. |

## Quickstart (dry-run with fixtures — no setup, stdlib only)

Requires Python 3.8+. No dependencies for the fixture/dry-run path.

```bash
python -m analytics_to_action.runner
```

This collects the canned fixtures under `fixtures/`, analyzes them, decides AUTO vs GATED, and **prints** the report to stdout. Nothing is written. Nothing is sent.

To actually write `report.md`, `report.json`, `seo-backlog.jsonl`, and `action-queue.jsonl` into `examples/`:

```bash
python -m analytics_to_action.runner --live
```

(The repo ships a pre-generated sample in `examples/`.)

### View the dashboard

Serve the repo root and open the dashboard (it reads `examples/report.json`):

```bash
python -m http.server 8000
# then open http://localhost:8000/dashboard/index.html
```

The dashboard renders cards for collect status, signals, the AUTO queue, the GATED approval queue, and the active guardrails. No build step.

## CLI

```
python -m analytics_to_action.runner [--days N] [--guardrails PATH] [--out-dir DIR] [--live]
```

| Flag | Default | Meaning |
|---|---|---|
| `--days` | `7` | Size of the current and prior comparison windows. |
| `--guardrails` | `guardrails.example.json` | Path to a guardrails JSON. |
| `--out-dir` | `examples/` | Where reports and queues are written (in `--live`). |
| `--live` | off | Write outputs and send a Discord notification. Default is dry-run. |

## Wiring real data sources

The runner only ever calls `collector.collect(window)` and treats the result as a dict. It does **not** import any vendor SDK itself — that keeps the fixture path dependency-free.

To use real data, implement the collector contract (documented in [`analytics_to_action/collectors/base.py`](analytics_to_action/collectors/base.py)) against your own GA4 / Search Console / database / Meta Ads client, importing the SDK **lazily inside your collector** so the fixture path stays SDK-free. Then:

```python
from analytics_to_action.runner import run

collectors = {
    "google_analytics": RealGA4Collector(property_id="...", credentials_path="..."),
    "search_console":   RealSearchConsoleCollector(site_url="..."),
    "leads":            RealLeadsCollector(dsn="..."),
    "facebook_ads":     RealMetaAdsCollector(access_token="...", ad_account_id="..."),
}

run(collectors=collectors, days=7, live=True)
```

Each collector must return the shape documented in `base.py`. Return `None` or raise to mark a source as failed — the run continues and the report records the warning.

## Configuring guardrails

Copy `guardrails.example.json` to `guardrails.json` and tune it. The file documents every field and the auto-safe vs risky-gated classification inline (keys prefixed with `_` are docs and are ignored at runtime).

```json
{
  "max_daily_ad_spend": 100,
  "max_auto_actions_per_day": 5,
  "traffic_drop_alert_pct": 25,
  "lead_drop_alert_pct": 25,
  "ad_pause_roas_below": 1.0,
  "ad_scale_roas_above": 3.0,
  "auto_execute_ad_changes": false
}
```

Run with it via `--guardrails guardrails.json`.

## Notifications

Set `DISCORD_WEBHOOK_URL` in your environment to receive a one-line summary plus every gated item on each `--live` run. If it is unset, notification is a silent no-op. No webhook URL is ever stored in the repo.

## Repo layout

```
analytics-to-action/
├── analytics_to_action/
│   ├── runner.py            # collect → analyze → decide → act → report
│   ├── notify.py            # Discord webhook sender (no-op if unset)
│   └── collectors/
│       ├── base.py          # Collector contract + return shapes (read this to wire real data)
│       └── fixtures.py      # default offline fixture collectors (stdlib only)
├── fixtures/                # fake GA4 / GSC / leads / Meta Ads JSON (demo data)
├── examples/                # pre-generated sample report.md / report.json / queues
├── dashboard/index.html     # static report dashboard (reads examples/report.json)
├── guardrails.example.json  # guardrail schema + safe defaults
├── SETUP-PROMPT.md          # paste-into-an-agent setup brief
├── requirements.txt         # empty for fixture path; lists optional real-source SDKs
└── LICENSE                  # MIT
```

All numbers in `fixtures/` and `examples/` are invented demo data for a fictional product, "PingDesk." Replace them with your own collectors and guardrails.

## License

MIT — see [LICENSE](LICENSE).


---

*Built and maintained by [Connor Gallic](https://pr.linkedin.com/in/cgallic) — connect on LinkedIn.*
