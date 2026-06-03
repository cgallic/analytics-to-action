"""
Collector interface (the contract real collectors must satisfy).

A collector returns plain dicts. The runner classifies and acts on those dicts;
it does not care how you obtained them. This lets you drop in real GA4 /
Search Console / database / Meta clients without touching the runner.

------------------------------------------------------------------------------
THE CONTRACT
------------------------------------------------------------------------------

Implement a class (or any object) with:

    def collect(self, window: Window) -> dict | list | None: ...

Return ``None`` (or raise) to signal "no data / failed" — the runner records a
warning and keeps going (one bad source never kills the run).

The expected return SHAPES, keyed by the collector's slot name in the
collectors mapping:

  "google_analytics" ->
      {
        "current": {"active_users": int, "sessions": int, "page_views": int, ...},
        "prior":   {"active_users": int, "sessions": int, "page_views": int, ...}
      }

  "search_console" ->
      {
        "opportunities": [
            {"query": str, "impressions": int, "clicks": int, "position": str},
            ...
        ],
        "quick_wins": [ ... same shape ... ]   # optional
      }

  "leads" ->
      {
        "daily_leads": [ {"date": "YYYY-MM-DD", "leads": int}, ... ]
      }

  "facebook_ads" ->
      {
        "summary": {"spend_raw": float, ...},
        "campaigns": [ {"campaign_name": str, "spend_raw": float, "revenue": float, "roas": float}, ... ],
        "adsets": [ ... ],
        "ads": [ ... ],
        "daily_trend": [ {"date": "YYYY-MM-DD", "spend_raw": float}, ... ]
      }

------------------------------------------------------------------------------
EXAMPLE: a real GA4 collector (sketch — DO NOT run without the SDK installed)
------------------------------------------------------------------------------

    class RealGA4Collector:
        def __init__(self, property_id, credentials_path):
            # Import the vendor SDK HERE, lazily, inside the real collector —
            # never at module import time, so the fixture path stays SDK-free.
            self.property_id = property_id
            self.credentials_path = credentials_path

        def collect(self, window):
            from your_analytics_lib import GoogleAnalytics  # lazy import
            ga = GoogleAnalytics(self.property_id, self.credentials_path)
            return {
                "current": ga.get_overview(window.current_start, window.current_end),
                "prior":   ga.get_overview(window.prior_start,   window.prior_end),
            }

Pass it in:

    from analytics_to_action.runner import run
    run(collectors={"google_analytics": RealGA4Collector(...), ...}, live=True)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol, Union


@dataclass(frozen=True)
class Window:
    """The current vs prior comparison window the runner is analyzing."""

    current_start: str
    current_end: str
    prior_start: str
    prior_end: str
    days: int


class Collector(Protocol):
    """Anything with a ``collect(window)`` method is a collector."""

    def collect(self, window: "Window") -> Union[dict, list, None]:
        ...


def to_window(d: dict) -> Window:
    return Window(
        current_start=d["current_start"],
        current_end=d["current_end"],
        prior_start=d["prior_start"],
        prior_end=d["prior_end"],
        days=int(d.get("days", 7)),
    )
