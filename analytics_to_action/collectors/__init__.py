"""
Pluggable collectors for analytics-to-action.

A collector is any object with a ``collect(window)`` method that returns a plain
dict in the documented shape for its source. The runner only ever calls
``collect(window)`` and treats the result as data — it never imports a vendor
SDK itself.

By DEFAULT the runner uses the fixture collectors in this package, which read
canned JSON from ``fixtures/`` and perform NO network I/O and import NO vendor
SDKs. To wire real data, implement the ``Collector`` protocol (see
``base.py``) against your GA4 / Search Console / database / Meta Ads client and
pass instances into ``build_collectors`` / the runner.

Nothing here imports google-analytics, facebook-business, supabase, or any
other third-party SDK. The fixture path runs on the Python standard library
alone.
"""

from .base import Collector, Window
from .fixtures import (
    FixtureFacebookAdsCollector,
    FixtureGA4Collector,
    FixtureLeadsCollector,
    FixtureSearchConsoleCollector,
    build_fixture_collectors,
)

__all__ = [
    "Collector",
    "Window",
    "FixtureGA4Collector",
    "FixtureSearchConsoleCollector",
    "FixtureLeadsCollector",
    "FixtureFacebookAdsCollector",
    "build_fixture_collectors",
]
