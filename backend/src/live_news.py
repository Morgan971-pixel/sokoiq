"""Headlines for live runs, shared between visitors so clicks can never flood the news source."""
import asyncio
import logging
import time
from datetime import date

import httpx

from src.company_rating import Headline
from src.headlines import fetch_headlines

logger = logging.getLogger(__name__)

KEEP_SECONDS = 30 * 60
FETCH_SECONDS = 10
WAIT_AFTER_FAILURE_SECONDS = 5 * 60

_cache: dict[str, tuple[float, list[Headline]]] = {}
_paused_until = 0.0
_one_at_a_time = asyncio.Lock()


async def recent_headlines(ticker: str, today: date) -> list[Headline] | None:
    """None when the source did not answer. An empty list means there was no news.

    Requests go one at a time. After any failure every company waits, so visitors never queue
    behind a source that is down.
    """
    global _paused_until
    async with _one_at_a_time:
        kept = _cache.get(ticker)
        if kept and time.monotonic() < kept[0]:
            return kept[1]
        if time.monotonic() < _paused_until:
            return None
        try:
            async with asyncio.timeout(FETCH_SECONDS), httpx.AsyncClient(timeout=FETCH_SECONDS) as client:
                found = await fetch_headlines(ticker, client, today)
        except (httpx.HTTPError, ValueError, TimeoutError) as e:
            logger.warning("Live news failed for %s: %r", ticker, e)
            _paused_until = time.monotonic() + WAIT_AFTER_FAILURE_SECONDS
            return None
        _cache[ticker] = (time.monotonic() + KEEP_SECONDS, found)
        return found
