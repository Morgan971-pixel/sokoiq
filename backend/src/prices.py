"""Latest closing price, 4-week change and trade date from afx.kwayisi.org."""
import math
from datetime import date

import httpx
from bs4 import BeautifulSoup

from src.company_rating import Price

SOURCE = "afx.kwayisi.org"
PAGE_URL = "https://afx.kwayisi.org/nse/{ticker}.html"
USER_AGENT = {"User-Agent": "SokoIQ/1.0"}


def _rows(soup: BeautifulSoup, heading: str) -> list[dict[str, str]]:
    """Rows of the first table with this heading, each keyed by column name."""
    for table in soup.find_all("table"):
        cells = [[c.get_text(strip=True) for c in tr.find_all(["td", "th"])] for tr in table.find_all("tr")]
        if cells and heading in cells[0]:
            return [dict(zip(cells[0], row)) for row in cells[1:]]
    return []


def _number(text: str) -> float | None:
    try:
        x = float(text.replace(",", "").rstrip("%"))
    except ValueError:
        return None
    return x if math.isfinite(x) else None


def parse_price(ticker: str, html: str) -> Price:
    # The source never closes its table cells. html5lib repairs that the way a browser does;
    # html.parser would nest the cells and corrupt every value.
    soup = BeautifulSoup(html, "html5lib")
    history, changes = _rows(soup, "Date"), _rows(soup, "4WK")
    newest = history[0] if history else {}
    kes = _number(newest.get("Close", ""))
    try:
        trade_date = date.fromisoformat(newest.get("Date", ""))
    except ValueError:
        trade_date = None
    if kes is None or trade_date is None:
        raise ValueError(f"No dated price found for {ticker}.")
    change = _number(changes[0].get("4WK", "")) if changes else None
    # Saved ratings are permanent, so an impossible value must stop here.
    if kes <= 0 or (change is not None and change < -100):
        raise ValueError(f"Impossible price data for {ticker}.")
    return Price(
        kes=kes, change_4w_pct=change,
        trade_date=trade_date, source=SOURCE, url=PAGE_URL.format(ticker=ticker.lower()),
    )


async def fetch_price(ticker: str, client: httpx.AsyncClient) -> Price:
    r = await client.get(PAGE_URL.format(ticker=ticker.lower()), headers=USER_AGENT, follow_redirects=True)
    r.raise_for_status()
    return parse_price(ticker, r.text)
