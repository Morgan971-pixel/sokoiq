from datetime import date, datetime

import httpx
import pytest

from src import earnings, record
from src.refresh import refresh_company

NOW = datetime(2026, 12, 28, 19, 30)
TITLES = ("Kenya Airways losses widen", "Kenya Airways issues profit warning", "Kenya Airways revenue falls")
FEED = "<rss><channel>" + "".join(
    f"<item><title>{t} - Test</title><link>https://news.google.com/{i}</link><pubDate>Tue, 01 Dec 2026 08:00:00 GMT</pubDate><source url='https://t.co.ke'>Test</source></item>"
    for i, t in enumerate(TITLES)
) + "</channel></rss>"


def page(day):
    return f"<table><tr><th>1WK<th>4WK<th>3MO<tr><td>+1%<td>-1.13%<td>+2%</table><table><tr><th>Date<th>Volume<th>Close<tr><td>{day}<td>10<td>5.26</table>"


@pytest.fixture(autouse=True)
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(record, "DB_PATH", tmp_path / "t.db")


def client(price=lambda: httpx.Response(200, text=page("2026-12-28")), news=lambda: httpx.Response(200, text=FEED)):
    return httpx.AsyncClient(transport=httpx.MockTransport(lambda r: price() if "kwayisi" in r.url.host else news()))


def timeout():
    raise httpx.ConnectTimeout("timed out")


async def test_a_refresh_saves_one_dated_rating_and_a_repeat_adds_nothing():
    async with client() as c:
        assert await refresh_company("KQ", c, NOW) == "saved"
        assert await refresh_company("KQ", c, NOW) == "unchanged"
    saved = record.latest("KQ")
    assert saved.price.trade_date == date(2026, 12, 28)
    assert saved.rating.news == -1


@pytest.mark.parametrize("broken", [
    {"price": timeout},
    {"news": timeout},
    {"news": lambda: httpx.Response(429)},
    {"price": lambda: httpx.Response(200, text="<html>Down</html>")},
])
async def test_an_outage_keeps_the_last_rating_and_its_date(broken):
    async with client(price=lambda: httpx.Response(200, text=page("2026-12-24"))) as c:
        await refresh_company("KQ", c, NOW)
    before = record.latest("KQ")
    async with client(**broken) as c:
        assert (await refresh_company("KQ", c, NOW)).startswith("failed")
    assert record.latest("KQ") == before


async def test_a_saved_trade_date_makes_no_news_request():
    async with client() as c:
        await refresh_company("KQ", c, NOW)
    async with client(news=timeout) as c:
        assert await refresh_company("KQ", c, NOW) == "unchanged"


async def test_a_company_without_checked_earnings_is_skipped_without_any_request(monkeypatch):
    monkeypatch.setattr("src.refresh.load_earnings", lambda: {})
    async with client(price=timeout, news=timeout) as c:
        assert await refresh_company("KQ", c, NOW) == "skipped: earnings not checked"
    assert record.latest("KQ") is None


async def test_a_price_is_not_saved_until_the_trading_day_is_over():
    async with client() as c:
        assert await refresh_company("KQ", c, NOW.replace(hour=11)) == "skipped: trading day not finished"
        assert record.latest("KQ") is None
        assert await refresh_company("KQ", c, NOW) == "saved"


async def test_a_trade_date_in_the_future_is_refused():
    async with client(price=lambda: httpx.Response(200, text=page("2030-01-02"))) as c:
        assert await refresh_company("KQ", c, NOW) == "failed: ValueError"
    assert record.latest("KQ") is None
