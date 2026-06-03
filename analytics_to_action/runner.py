#!/usr/bin/env python3
"""
analytics-to-action — a guardrailed marketing report runner.

Pipeline: collect -> analyze -> decide -> act -> report.

  collect   Pull data from pluggable collectors. DEFAULT collectors are offline
            fixtures (no network, no vendor SDKs). One failing source never
            kills the run.
  analyze   Turn raw data into typed Signals using guardrail thresholds.
  decide    Split signals into AUTO-safe actions (SEO tasks, capped) and
            risky-GATED actions (ad/budget/anomaly -> approval queue).
  act       In --dry-run (the DEFAULT) nothing is written and nothing is
            notified. With --live, AUTO actions append to a task backlog,
            GATED actions append to an approval queue, and a Discord summary
            is sent (no-op unless DISCORD_WEBHOOK_URL is set).
  report    Write report.md + report.json describing the whole run.

Safety posture:
  * Dry-run is the default. You must pass --live to write or notify.
  * Only SEO content tasks auto-queue, and only up to max_auto_actions_per_day.
  * Everything that touches money or signals an anomaly is gated for review.
  * This runner NEVER writes to an ad platform. auto_execute_ad_changes is a
    documented kill-switch that stays false.

Standard library only.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional

from .collectors import build_fixture_collectors
from .collectors.base import Window, to_window
from .notify import send_discord

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_GUARDRAILS = REPO_ROOT / "guardrails.example.json"
DEFAULT_OUT_DIR = REPO_ROOT / "examples"

logger = logging.getLogger("analytics_to_action")


# --------------------------------------------------------------------------- #
# Models
# --------------------------------------------------------------------------- #
@dataclass
class Signal:
    source: str
    kind: str
    severity: str  # info | warning | alert
    title: str
    detail: str
    payload: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Action:
    source: str
    kind: str
    mode: str  # AUTO | GATED
    title: str
    detail: str
    payload: Dict[str, Any] = field(default_factory=dict)
    signal: Optional[Dict[str, Any]] = None


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _iso(value: date) -> str:
    return value.isoformat()


def make_window(days: int) -> Window:
    current_end = date.today() - timedelta(days=1)
    current_start = current_end - timedelta(days=max(days - 1, 0))
    prior_end = current_start - timedelta(days=1)
    prior_start = prior_end - timedelta(days=max(days - 1, 0))
    return to_window(
        {
            "current_start": _iso(current_start),
            "current_end": _iso(current_end),
            "prior_start": _iso(prior_start),
            "prior_end": _iso(prior_end),
            "days": days,
        }
    )


def _as_list(value: Any) -> List[Dict[str, Any]]:
    if isinstance(value, list):
        return [item for item in value if isinstance(item, dict)]
    if isinstance(value, dict):
        return [value]
    return []


def _parse_number(value: Any) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, list) and value:
        return _parse_number(value[0])
    if isinstance(value, dict):
        for key in ("value", "roas", "purchase_roas"):
            parsed = _parse_number(value.get(key))
            if parsed is not None:
                return parsed
        return None
    text = str(value).strip()
    if not text or text.upper() == "N/A":
        return None
    text = text.replace("$", "").replace(",", "").replace("%", "")
    try:
        return float(text)
    except ValueError:
        return None


def _drop_pct(current: Any, prior: Any) -> Optional[float]:
    cur = _parse_number(current)
    pri = _parse_number(prior)
    if cur is None or pri is None or pri <= 0:
        return None
    if cur >= pri:
        return 0.0
    return ((pri - cur) / pri) * 100


def _sum_leads(rows: Iterable[Dict[str, Any]], start: str, end: str) -> int:
    total = 0
    for row in rows:
        row_date = str(row.get("date", ""))[:10]
        if start <= row_date <= end:
            total += int(_parse_number(row.get("leads", row.get("count", 0))) or 0)
    return total


def _flatten_ads_items(data: Any) -> List[Dict[str, Any]]:
    if not isinstance(data, dict):
        return []
    items: List[Dict[str, Any]] = []
    for key in ("campaigns", "adsets", "ads"):
        items.extend(_as_list(data.get(key)))
    return items


def _item_name(item: Dict[str, Any]) -> str:
    return (
        item.get("campaign_name")
        or item.get("adset_name")
        or item.get("ad_name")
        or item.get("name")
        or item.get("id")
        or "Unnamed ad object"
    )


def _item_roas(item: Dict[str, Any]) -> Optional[float]:
    for key in ("roas", "return_on_ad_spend", "purchase_roas", "website_purchase_roas"):
        parsed = _parse_number(item.get(key))
        if parsed is not None:
            return parsed
    spend = _parse_number(item.get("spend_raw", item.get("spend")))
    revenue = _parse_number(
        item.get("revenue") or item.get("purchase_value") or item.get("value")
    )
    if spend and spend > 0 and revenue is not None:
        return revenue / spend
    return None


# --------------------------------------------------------------------------- #
# Guardrails
# --------------------------------------------------------------------------- #
def load_guardrails(path: Optional[Path] = None) -> Dict[str, Any]:
    path = path or DEFAULT_GUARDRAILS
    with Path(path).open("r", encoding="utf-8") as handle:
        raw = json.load(handle)
    # Drop documentation keys (prefixed with "_") from the operative guardrails.
    return {k: v for k, v in raw.items() if not k.startswith("_")}


# --------------------------------------------------------------------------- #
# COLLECT
# --------------------------------------------------------------------------- #
def _safe_collect(label: str, fn: Callable[[], Any]) -> Dict[str, Any]:
    try:
        data = fn()
        if data is None:
            return {"ok": False, "data": None, "warning": f"{label} returned no data."}
        return {"ok": True, "data": data, "warning": None}
    except Exception as exc:  # one bad source must not kill the run
        return {"ok": False, "data": None, "warning": f"{label} failed: {exc}"}


def collect(collectors: Dict[str, Any], window: Window) -> Dict[str, Any]:
    sources: Dict[str, Any] = {}
    for slot, collector in collectors.items():
        sources[slot] = _safe_collect(slot, lambda c=collector: c.collect(window))
    return {
        "days": window.days,
        "windows": {
            "current_start": window.current_start,
            "current_end": window.current_end,
            "prior_start": window.prior_start,
            "prior_end": window.prior_end,
        },
        "sources": sources,
        "collected_at": datetime.utcnow().isoformat(),
    }


# --------------------------------------------------------------------------- #
# ANALYZE
# --------------------------------------------------------------------------- #
def analyze(collected: Dict[str, Any], guardrails: Dict[str, Any]) -> List[Signal]:
    found: List[Signal] = []
    sources = collected.get("sources", {})

    # Search Console -> SEO opportunities (auto-safe downstream)
    gsc = sources.get("search_console", {}).get("data")
    if isinstance(gsc, dict):
        for item in _as_list(gsc.get("opportunities")) + _as_list(gsc.get("quick_wins")):
            query = item.get("query")
            if not query:
                continue
            found.append(
                Signal(
                    source="search_console",
                    kind="seo_opportunity",
                    severity="info",
                    title=f"Create SEO content for '{query}'",
                    detail="Search demand with improvable position or CTR.",
                    payload=item,
                )
            )

    # Facebook/Meta Ads -> spend guardrail + scale/pause recommendations (gated)
    fb = sources.get("facebook_ads", {}).get("data")
    scale_above = float(guardrails.get("ad_scale_roas_above", 3.0))
    pause_below = float(guardrails.get("ad_pause_roas_below", 1.0))
    spend_cap = float(guardrails.get("max_daily_ad_spend", 100))
    if isinstance(fb, dict):
        daily_spend = [
            _parse_number(row.get("spend_raw", row.get("spend")))
            for row in _as_list(fb.get("daily_trend"))
        ]
        over_cap = [s for s in daily_spend if s is not None and s > spend_cap]
        if over_cap:
            found.append(
                Signal(
                    source="facebook_ads",
                    kind="ad_spend_guardrail",
                    severity="alert",
                    title="Ad spend cap exceeded",
                    detail=f"Daily ad spend exceeded max_daily_ad_spend ${spend_cap:.2f} on {len(over_cap)} day(s).",
                    payload={"max_daily_ad_spend": spend_cap, "over_cap_days": over_cap},
                )
            )

    for item in _flatten_ads_items(fb):
        roas = _item_roas(item)
        if roas is None:
            continue
        name = _item_name(item)
        if roas > scale_above:
            found.append(
                Signal(
                    source="facebook_ads",
                    kind="ad_recommendation",
                    severity="warning",
                    title=f"Scale candidate: {name}",
                    detail=f"ROAS {roas:.2f} is above scale threshold {scale_above:.2f}.",
                    payload={"recommendation": "scale", "roas": roas, "item": item},
                )
            )
        elif roas < pause_below:
            found.append(
                Signal(
                    source="facebook_ads",
                    kind="ad_recommendation",
                    severity="warning",
                    title=f"Pause candidate: {name}",
                    detail=f"ROAS {roas:.2f} is below pause threshold {pause_below:.2f}.",
                    payload={"recommendation": "pause", "roas": roas, "item": item},
                )
            )

    # GA4 -> traffic anomaly (gated)
    ga = sources.get("google_analytics", {}).get("data")
    if isinstance(ga, dict):
        current = ga.get("current") or {}
        prior = ga.get("prior") or {}
        threshold = float(guardrails.get("traffic_drop_alert_pct", 25))
        for metric_name in ("active_users", "sessions", "page_views"):
            drop = _drop_pct(current.get(metric_name), prior.get(metric_name))
            if drop is not None and drop >= threshold:
                found.append(
                    Signal(
                        source="google_analytics",
                        kind="traffic_anomaly",
                        severity="alert",
                        title=f"Traffic drop: {metric_name}",
                        detail=f"{metric_name} dropped {drop:.1f}% versus the prior window.",
                        payload={
                            "metric": metric_name,
                            "drop_pct": round(drop, 2),
                            "current": current.get(metric_name),
                            "prior": prior.get(metric_name),
                        },
                    )
                )

    # Leads -> lead anomaly (gated)
    leads = sources.get("leads", {}).get("data")
    if isinstance(leads, dict):
        rows = _as_list(leads.get("daily_leads"))
        windows = collected.get("windows", {})
        current_total = _sum_leads(rows, windows["current_start"], windows["current_end"])
        prior_total = _sum_leads(rows, windows["prior_start"], windows["prior_end"])
        drop = _drop_pct(current_total, prior_total)
        threshold = float(guardrails.get("lead_drop_alert_pct", 25))
        if drop is not None and drop >= threshold:
            found.append(
                Signal(
                    source="leads",
                    kind="lead_anomaly",
                    severity="alert",
                    title="Lead volume drop",
                    detail=f"Leads dropped {drop:.1f}% versus the prior window.",
                    payload={"drop_pct": round(drop, 2), "current": current_total, "prior": prior_total},
                )
            )

    return found


# --------------------------------------------------------------------------- #
# DECIDE
# --------------------------------------------------------------------------- #
def decide(signals: List[Signal], guardrails: Dict[str, Any]) -> Dict[str, List[Action]]:
    max_auto = int(guardrails.get("max_auto_actions_per_day", 5))
    decisions: Dict[str, List[Action]] = {"auto": [], "gated": []}

    for signal in signals:
        signal_data = asdict(signal)

        # AUTO-SAFE: SEO content tasks, capped.
        if signal.kind == "seo_opportunity":
            topic = signal.payload.get("query") or signal.title
            under_cap = len(decisions["auto"]) < max_auto
            action = Action(
                source=signal.source,
                kind="seo_task",
                mode="AUTO" if under_cap else "GATED",
                title=f"Queue SEO content task: {topic}",
                detail=(
                    "Reversible content task; auto-queued under the daily cap."
                    if under_cap
                    else "Auto-action cap reached; gated for review."
                ),
                payload={"topic": topic, "channel": "blog"},
                signal=signal_data,
            )
            decisions["auto" if under_cap else "gated"].append(action)
            continue

        # RISKY-GATED: ad recommendations never auto-execute.
        if signal.kind == "ad_recommendation":
            recommendation = signal.payload.get("recommendation", "review")
            decisions["gated"].append(
                Action(
                    source=signal.source,
                    kind="ad_recommendation",
                    mode="GATED",
                    title=f"Review ad recommendation ({recommendation}): {_item_name(signal.payload.get('item', {}))}",
                    detail="Ad writes are disabled; this is a recommendation for human approval only.",
                    payload=signal.payload,
                    signal=signal_data,
                )
            )
            continue

        # Everything else (anomalies, spend guardrail) -> gated alert.
        decisions["gated"].append(
            Action(
                source=signal.source,
                kind=signal.kind,
                mode="GATED",
                title=signal.title,
                detail=signal.detail,
                payload=signal.payload,
                signal=signal_data,
            )
        )

    return decisions


# --------------------------------------------------------------------------- #
# ACT
# --------------------------------------------------------------------------- #
def act(decisions: Dict[str, List[Action]], out_dir: Path, dry_run: bool) -> Dict[str, Any]:
    result: Dict[str, Any] = {"auto": [], "gated": [], "dry_run": dry_run}

    if dry_run:
        result["auto"] = [{"status": "planned", "action": asdict(a)} for a in decisions["auto"]]
        result["gated"] = [{"status": "planned", "action": asdict(a)} for a in decisions["gated"]]
        return result

    out_dir.mkdir(parents=True, exist_ok=True)
    backlog_path = out_dir / "seo-backlog.jsonl"
    queue_path = out_dir / "action-queue.jsonl"

    for action in decisions["auto"]:
        entry = {"queued_at": datetime.utcnow().isoformat(), "action": asdict(action)}
        with backlog_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, sort_keys=True) + "\n")
        result["auto"].append({"status": "appended", "title": action.title, "path": str(backlog_path)})

    for action in decisions["gated"]:
        entry = {"queued_at": datetime.utcnow().isoformat(), "action": asdict(action)}
        with queue_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, sort_keys=True) + "\n")
        result["gated"].append({"status": "queued", "title": action.title, "path": str(queue_path)})

    return result


# --------------------------------------------------------------------------- #
# REPORT
# --------------------------------------------------------------------------- #
def _collect_rows(collected: Dict[str, Any]) -> List[str]:
    rows = ["| Source | Status | Warning |", "|---|---|---|"]
    for source, result in collected.get("sources", {}).items():
        status = "ok" if result.get("ok") else "warning"
        warning = result.get("warning") or ""
        rows.append(f"| {source} | {status} | {warning} |")
    return rows


def render_report_md(
    collected: Dict[str, Any],
    signals: List[Signal],
    decisions: Dict[str, List[Action]],
    act_result: Dict[str, Any],
    guardrails: Dict[str, Any],
) -> str:
    w = collected["windows"]
    lines = [
        "# analytics-to-action — Daily Report",
        "",
        f"Generated: {datetime.utcnow().isoformat()} UTC",
        f"Window: {w['current_start']} to {w['current_end']} (prior {w['prior_start']} to {w['prior_end']})",
        f"Mode: {'DRY-RUN (no writes, no notify)' if act_result.get('dry_run') else 'LIVE'}",
        "",
        "## COLLECT",
        "",
        *_collect_rows(collected),
        "",
        "## ANALYZE",
        "",
    ]
    if signals:
        for s in signals:
            lines.append(f"- [{s.severity}] {s.source}: {s.title} — {s.detail}")
    else:
        lines.append("- No actionable signals found.")

    lines += [
        "",
        "## DECIDE",
        "",
        f"- AUTO (safe, auto-queued) actions: {len(decisions['auto'])}",
        f"- GATED (risky, needs approval) actions: {len(decisions['gated'])}",
        f"- Max auto actions/day: {guardrails.get('max_auto_actions_per_day')}",
        f"- Auto ad writes enabled: {guardrails.get('auto_execute_ad_changes')}",
        "",
        "### AUTO queue (safe)",
        "",
    ]
    for a in decisions["auto"]:
        lines.append(f"- {a.title}")
    if not decisions["auto"]:
        lines.append("- (none)")

    lines += ["", "### GATED queue (approval required)", ""]
    for a in decisions["gated"]:
        lines.append(f"- [{a.kind}] {a.title}")
    if not decisions["gated"]:
        lines.append("- (none)")

    lines += ["", "## ACT", ""]
    if act_result.get("dry_run"):
        lines.append("- Dry run: no files were written and no Discord notification was sent.")
    else:
        for item in act_result.get("auto", []):
            lines.append(f"- AUTO {item.get('status')}: {item.get('title')}")
        for item in act_result.get("gated", []):
            lines.append(f"- GATED {item.get('status')}: {item.get('title')}")

    lines += ["", "## GUARDRAILS", "", "```json", json.dumps(guardrails, indent=2), "```", ""]
    return "\n".join(lines)


def build_report_payload(
    collected: Dict[str, Any],
    signals: List[Signal],
    decisions: Dict[str, List[Action]],
    act_result: Dict[str, Any],
    guardrails: Dict[str, Any],
) -> Dict[str, Any]:
    return {
        "generated_at": datetime.utcnow().isoformat(),
        "windows": collected.get("windows", {}),
        "collect": {
            source: {"ok": value.get("ok"), "warning": value.get("warning")}
            for source, value in collected.get("sources", {}).items()
        },
        "signals": [asdict(s) for s in signals],
        "decisions": {
            "auto": [asdict(a) for a in decisions["auto"]],
            "gated": [asdict(a) for a in decisions["gated"]],
        },
        "act": act_result,
        "guardrails": guardrails,
    }


def _discord_text(decisions: Dict[str, List[Action]]) -> str:
    lines = [f"analytics-to-action: {len(decisions['auto'])} AUTO, {len(decisions['gated'])} GATED."]
    for action in decisions["gated"]:
        lines.append(f"GATED: {action.title}")
    return "\n".join(lines)


def report(
    collected: Dict[str, Any],
    signals: List[Signal],
    decisions: Dict[str, List[Action]],
    act_result: Dict[str, Any],
    guardrails: Dict[str, Any],
    out_dir: Path,
    dry_run: bool,
) -> Dict[str, Any]:
    text = render_report_md(collected, signals, decisions, act_result, guardrails)
    payload = build_report_payload(collected, signals, decisions, act_result, guardrails)

    if dry_run:
        return {"dry_run": True, "md_path": None, "json_path": None, "text": text, "payload": payload, "discord_sent": False}

    out_dir.mkdir(parents=True, exist_ok=True)
    md_path = out_dir / "report.md"
    json_path = out_dir / "report.json"
    md_path.write_text(text, encoding="utf-8")
    json_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    discord_sent = send_discord(_discord_text(decisions))
    return {
        "dry_run": False,
        "md_path": str(md_path),
        "json_path": str(json_path),
        "text": text,
        "payload": payload,
        "discord_sent": discord_sent,
    }


# --------------------------------------------------------------------------- #
# Orchestration
# --------------------------------------------------------------------------- #
def run(
    collectors: Optional[Dict[str, Any]] = None,
    guardrails: Optional[Dict[str, Any]] = None,
    days: int = 7,
    out_dir: Optional[Path] = None,
    live: bool = False,
) -> Dict[str, Any]:
    """Run the full pipeline. Dry-run unless ``live=True``."""
    if days < 1:
        raise ValueError("days must be at least 1")
    collectors = collectors or build_fixture_collectors()
    guardrails = guardrails if guardrails is not None else load_guardrails()
    out_dir = out_dir or DEFAULT_OUT_DIR
    dry_run = not live

    window = make_window(days)
    collected = collect(collectors, window)
    signals = analyze(collected, guardrails)
    decisions = decide(signals, guardrails)
    act_result = act(decisions, out_dir, dry_run=dry_run)
    report_result = report(collected, signals, decisions, act_result, guardrails, out_dir, dry_run=dry_run)

    if dry_run:
        print(report_result["text"])
    else:
        print(f"analytics-to-action complete. Report: {report_result.get('md_path')}")

    return {
        "days": days,
        "dry_run": dry_run,
        "collect": {
            source: {"ok": value.get("ok"), "warning": value.get("warning")}
            for source, value in collected.get("sources", {}).items()
        },
        "signals": [asdict(s) for s in signals],
        "decisions": report_result["payload"]["decisions"],
        "act": act_result,
        "report": {
            "md_path": report_result.get("md_path"),
            "json_path": report_result.get("json_path"),
            "discord_sent": report_result.get("discord_sent"),
        },
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="analytics-to-action — guardrailed marketing report runner")
    parser.add_argument("--days", type=int, default=7, help="Current/prior window size in days (default 7)")
    parser.add_argument("--guardrails", type=str, default=None, help="Path to a guardrails JSON (default guardrails.example.json)")
    parser.add_argument("--out-dir", type=str, default=None, help="Output directory for reports/queues (default examples/)")
    parser.add_argument(
        "--live",
        action="store_true",
        help="Write reports/queues and send a Discord notification. DEFAULT is dry-run (no writes, no notify).",
    )
    return parser


def main(argv: Optional[List[str]] = None) -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = _build_parser().parse_args(argv)
    guardrails = load_guardrails(Path(args.guardrails)) if args.guardrails else None
    out_dir = Path(args.out_dir) if args.out_dir else None
    run(guardrails=guardrails, days=args.days, out_dir=out_dir, live=args.live)


if __name__ == "__main__":
    sys.exit(main())
