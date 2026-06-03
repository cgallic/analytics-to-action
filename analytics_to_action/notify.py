"""
Discord notification helper.

No-op unless the DISCORD_WEBHOOK_URL environment variable is set. NEVER hardcode
a webhook URL here — it is read from the environment at call time only. Standard
library only (urllib).
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict, List, Optional
from urllib import error, request

logger = logging.getLogger(__name__)

DISCORD_CONTENT_LIMIT = 1900


def send_discord(text: str, embeds: Optional[List[Dict[str, Any]]] = None) -> bool:
    """Post to a Discord webhook, or no-op when DISCORD_WEBHOOK_URL is unset."""
    webhook_url = os.getenv("DISCORD_WEBHOOK_URL")
    if not webhook_url:
        logger.info("DISCORD_WEBHOOK_URL is not set; skipping Discord notification.")
        return False

    if len(text) > DISCORD_CONTENT_LIMIT:
        text = text[: DISCORD_CONTENT_LIMIT - 1].rstrip() + "…"

    payload: Dict[str, Any] = {"content": text}
    if embeds:
        payload["embeds"] = embeds

    data = json.dumps(payload).encode("utf-8")
    req = request.Request(
        webhook_url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with request.urlopen(req, timeout=10) as response:
            if 200 <= response.status < 300:
                return True
            logger.warning("Discord webhook returned HTTP %s", response.status)
            return False
    except (error.URLError, TimeoutError) as exc:
        logger.warning("Discord notification failed: %s", exc)
        return False
