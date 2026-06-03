# Setup prompt

Paste this into an AI coding agent (or follow it yourself) to stand up `analytics-to-action` against your real data.

---

You are setting up the `analytics-to-action` runner for a product. It is a guardrailed pipeline:
`collect → analyze → decide → act → report`. It auto-queues only **safe, reversible** SEO content tasks (capped per day) and routes everything risky (ad scale/pause, ad-spend breaches, traffic/lead anomalies) to a human approval queue. It never writes to an ad platform. Dry-run is the default; `--live` is required to write or notify.

Do the following:

1. **Verify the offline path works first.** Run `python -m analytics_to_action.runner` (dry-run, fixtures, stdlib only). Confirm it prints a report with AUTO and GATED sections. Do not proceed until this works.

2. **Define guardrails.** Copy `guardrails.example.json` to `guardrails.json`. Set:
   - `max_daily_ad_spend` to the real daily ad budget ceiling (USD).
   - `max_auto_actions_per_day` to how many SEO tasks you are willing to auto-queue per run.
   - `traffic_drop_alert_pct` / `lead_drop_alert_pct` to the percent drop that should alert.
   - `ad_pause_roas_below` / `ad_scale_roas_above` to your ROAS thresholds.
   - Leave `auto_execute_ad_changes` at `false`. Do not change this without a real, audited ad write API.

3. **Implement real collectors.** Read `analytics_to_action/collectors/base.py` for the contract and return shapes. For each source you have, write a collector class with a `collect(window)` method that returns the documented shape. Import any vendor SDK **lazily inside the collector**, never at module top level, so the fixture path stays dependency-free. Sources:
   - `google_analytics` → current vs prior overview metrics (active_users, sessions, page_views).
   - `search_console` → keyword opportunities (high-impression, improvable position).
   - `leads` → daily lead counts from your CRM/database.
   - `facebook_ads` → Meta Ads report (summary, campaigns with ROAS, daily spend trend).
   You do not need all four. Omit any you lack; the runner records a warning and continues.

4. **Wire credentials via environment variables.** Never hardcode keys, tokens, property IDs, account IDs, database URLs, or webhook URLs in the repo. Read them from the environment inside your collectors.

5. **Set up notifications (optional).** Export `DISCORD_WEBHOOK_URL` to get a summary on each `--live` run. If unset, notification is a silent no-op.

6. **Run live and review.** `python -m analytics_to_action.runner --live --guardrails guardrails.json`. Inspect `examples/report.md`, the `seo-backlog.jsonl` (auto-queued safe tasks), and `action-queue.jsonl` (gated items awaiting approval). A human approves gated items out-of-band; this tool only proposes them.

7. **Schedule it.** Add a daily cron / scheduled task that runs the live command. Keep the approval-queue review in the loop — gated items must never auto-execute.

Constraints:
- Keep the fixture/dry-run path stdlib-only.
- Never commit `.env`, databases, real data, or secrets (see `.gitignore`).
- Never flip `auto_execute_ad_changes` to `true` unless a real, reviewed ad write integration exists.
