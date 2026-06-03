# analytics-to-action — Daily Report

Generated: 2026-06-03T01:16:53.470635 UTC
Window: 2026-05-26 to 2026-06-01 (prior 2026-05-19 to 2026-05-25)
Mode: LIVE

## COLLECT

| Source | Status | Warning |
|---|---|---|
| google_analytics | ok |  |
| search_console | ok |  |
| leads | ok |  |
| facebook_ads | ok |  |

## ANALYZE

- [info] search_console: Create SEO content for 'ai phone answering for small business' — Search demand with improvable position or CTR.
- [info] search_console: Create SEO content for 'virtual receptionist software comparison' — Search demand with improvable position or CTR.
- [info] search_console: Create SEO content for 'missed call text back automation' — Search demand with improvable position or CTR.
- [info] search_console: Create SEO content for 'after hours call answering service' — Search demand with improvable position or CTR.
- [info] search_console: Create SEO content for 'best business voicemail to text' — Search demand with improvable position or CTR.
- [info] search_console: Create SEO content for 'how to never miss a customer call' — Search demand with improvable position or CTR.
- [info] search_console: Create SEO content for 'small business phone automation tools' — Search demand with improvable position or CTR.
- [info] search_console: Create SEO content for 'ai receptionist pricing' — Search demand with improvable position or CTR.
- [alert] facebook_ads: Ad spend cap exceeded — Daily ad spend exceeded max_daily_ad_spend $100.00 on 5 day(s).
- [warning] facebook_ads: Scale candidate: PingDesk - Prospecting - Broad — ROAS 4.00 is above scale threshold 3.00.
- [warning] facebook_ads: Scale candidate: PingDesk - Retargeting - Site Visitors — ROAS 3.50 is above scale threshold 3.00.
- [warning] facebook_ads: Pause candidate: PingDesk - Cold - Interest Stack — ROAS 0.70 is below pause threshold 1.00.
- [alert] google_analytics: Traffic drop: active_users — active_users dropped 33.5% versus the prior window.
- [alert] google_analytics: Traffic drop: sessions — sessions dropped 31.1% versus the prior window.
- [alert] google_analytics: Traffic drop: page_views — page_views dropped 28.5% versus the prior window.
- [alert] leads: Lead volume drop — Leads dropped 48.9% versus the prior window.

## DECIDE

- AUTO (safe, auto-queued) actions: 5
- GATED (risky, needs approval) actions: 11
- Max auto actions/day: 5
- Auto ad writes enabled: False

### AUTO queue (safe)

- Queue SEO content task: ai phone answering for small business
- Queue SEO content task: virtual receptionist software comparison
- Queue SEO content task: missed call text back automation
- Queue SEO content task: after hours call answering service
- Queue SEO content task: best business voicemail to text

### GATED queue (approval required)

- [seo_task] Queue SEO content task: how to never miss a customer call
- [seo_task] Queue SEO content task: small business phone automation tools
- [seo_task] Queue SEO content task: ai receptionist pricing
- [ad_spend_guardrail] Ad spend cap exceeded
- [ad_recommendation] Review ad recommendation (scale): PingDesk - Prospecting - Broad
- [ad_recommendation] Review ad recommendation (scale): PingDesk - Retargeting - Site Visitors
- [ad_recommendation] Review ad recommendation (pause): PingDesk - Cold - Interest Stack
- [traffic_anomaly] Traffic drop: active_users
- [traffic_anomaly] Traffic drop: sessions
- [traffic_anomaly] Traffic drop: page_views
- [lead_anomaly] Lead volume drop

## ACT

- AUTO appended: Queue SEO content task: ai phone answering for small business
- AUTO appended: Queue SEO content task: virtual receptionist software comparison
- AUTO appended: Queue SEO content task: missed call text back automation
- AUTO appended: Queue SEO content task: after hours call answering service
- AUTO appended: Queue SEO content task: best business voicemail to text
- GATED queued: Queue SEO content task: how to never miss a customer call
- GATED queued: Queue SEO content task: small business phone automation tools
- GATED queued: Queue SEO content task: ai receptionist pricing
- GATED queued: Ad spend cap exceeded
- GATED queued: Review ad recommendation (scale): PingDesk - Prospecting - Broad
- GATED queued: Review ad recommendation (scale): PingDesk - Retargeting - Site Visitors
- GATED queued: Review ad recommendation (pause): PingDesk - Cold - Interest Stack
- GATED queued: Traffic drop: active_users
- GATED queued: Traffic drop: sessions
- GATED queued: Traffic drop: page_views
- GATED queued: Lead volume drop

## GUARDRAILS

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
