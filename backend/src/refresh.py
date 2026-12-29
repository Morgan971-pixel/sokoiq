"""Updates saved ratings, one company at a time. Any failed source leaves the last rating untouched."""
import asyncio
import logging
from collections.abc import AsyncIterator
from datetime import datetime, time

import httpx

from src import record
from src.company_rating import SECTORS, build_company_rating
from src.earnings import load_earnings
from src.headlines import fetch_headlines
from src.prices import fetch_price

logger = logging.getLogger(__name__)

# The price site's robots.txt asks for 60 seconds between pages. Google News refuses bursts too.
PAUSE_SECONDS = 60
# The host drops a connection that stays silent for a minute, so waits are cut into short steps.
STEP_SECONDS = 20
COMPANY_TIMEOUT_SECONDS = 40

# Trading ends at 15:00 in Nairobi. The extra hour lets the price site publish the final close.
DAY_COMPLETE_AT = time(16)

running = asyncio.Lock()


def new_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=15)


async def refresh_company(ticker: str, client: httpx.AsyncClient, now: datetime) -> str:
    """Returns "saved", "unchanged", "skipped: ..." or "failed: ...". `now` is Nairobi time."""
    earnings = load_earnings().get(ticker)
    if earnings is None:
        return "skipped: earnings not checked"
    try:
        price = await fetch_price(ticker, client)
        if price.trade_date > now.date():
            raise ValueError("the trade date is in the future")
        if record.has(ticker, price.trade_date):
            return "unchanged"
        if price.trade_date == now.date() and now.time() < DAY_COMPLETE_AT:
            return "skipped: trading day not finished"
        headlines = await fetch_headlines(ticker, client, now.date())
    except (httpx.HTTPError, ValueError) as e:
        logger.warning("Refresh failed for %s: %r", ticker, e)
        return f"failed: {type(e).__name__}"
    return "saved" if record.save(build_company_rating(ticker, earnings, price, headlines)) else "unchanged"


async def refresh_all(now: datetime) -> AsyncIterator[tuple[str, str] | None]:
    """Yields each company's result as it finishes, and None while waiting. One failure never stops the rest."""
    async with running, new_client() as client:
        for i, ticker in enumerate(SECTORS):
            if i:
                for _ in range(PAUSE_SECONDS // STEP_SECONDS):
                    await asyncio.sleep(STEP_SECONDS)
                    yield None
            try:
                async with asyncio.timeout(COMPANY_TIMEOUT_SECONDS):
                    result = await refresh_company(ticker, client, now)
            except Exception as e:
                logger.exception("Refresh failed for %s", ticker)
                result = f"failed: {type(e).__name__}"
            yield ticker, result
