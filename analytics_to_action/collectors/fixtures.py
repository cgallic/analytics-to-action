"""
Fixture collectors — the DEFAULT, offline, SDK-free data source.

These read canned JSON from the repo's ``fixtures/`` directory and return it in
the documented collector shapes. They perform NO network I/O and import NO
vendor SDKs. This is what makes ``runner.py`` run out-of-the-box with
``--dry-run`` on a clean checkout using only the Python standard library.

The leads collector re-bases its demo dates relative to "today" so the
current/prior windows actually line up with the runner's date math, producing a
realistic lead-drop signal. All numbers are invented demo data.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict

from .base import Window

# Repo root is two levels up from this file: <root>/analytics_to_action/collectors/
_REPO_ROOT = Path(__file__).resolve().parents[2]
_FIXTURES_DIR = _REPO_ROOT / "fixtures"


def _load(name: str) -> Dict[str, Any]:
    path = _FIXTURES_DIR / name
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


class FixtureGA4Collector:
    """Returns a canned GA4 overview (current vs prior). Demo data."""

    def __init__(self, fixture: str = "ga4.json") -> None:
        self.fixture = fixture

    def collect(self, window: Window) -> Dict[str, Any]:
        data = _load(self.fixture)
        return {"current": data.get("current", {}), "prior": data.get("prior", {})}


class FixtureSearchConsoleCollector:
    """Returns canned Search Console opportunities. Demo data."""

    def __init__(self, fixture: str = "gsc.json") -> None:
        self.fixture = fixture

    def collect(self, window: Window) -> Dict[str, Any]:
        data = _load(self.fixture)
        return {
            "opportunities": data.get("opportunities", []),
            "quick_wins": data.get("quick_wins", []),
        }


class FixtureLeadsCollector:
    """Returns canned daily lead counts, re-based onto the active window. Demo data."""

    def __init__(self, fixture: str = "leads.json") -> None:
        self.fixture = fixture

    def collect(self, window: Window) -> Dict[str, Any]:
        data = _load(self.fixture)
        rows = list(data.get("daily_leads", []))
        # Re-base the fixture dates onto the real window so the current/prior
        # comparison is meaningful. The last row maps to current_end and we
        # walk backwards day by day.
        end = date.fromisoformat(window.current_end)
        rebased = []
        for offset, row in enumerate(reversed(rows)):
            row_date = end - timedelta(days=offset)
            rebased.append({"date": row_date.isoformat(), "leads": int(row.get("leads", 0))})
        rebased.sort(key=lambda r: r["date"])
        return {"daily_leads": rebased}


class FixtureFacebookAdsCollector:
    """Returns a canned Meta/Facebook Ads report. Demo data."""

    def __init__(self, fixture: str = "fbads.json") -> None:
        self.fixture = fixture

    def collect(self, window: Window) -> Dict[str, Any]:
        return _load(self.fixture)


def build_fixture_collectors() -> Dict[str, Any]:
    """The default collector mapping used by the runner."""
    return {
        "google_analytics": FixtureGA4Collector(),
        "search_console": FixtureSearchConsoleCollector(),
        "leads": FixtureLeadsCollector(),
        "facebook_ads": FixtureFacebookAdsCollector(),
    }
