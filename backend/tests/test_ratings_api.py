from datetime import date

import pytest
from httpx import ASGITransport, AsyncClient

from src import record
from src.api import app
from src.company_rating import SECTORS, Headline, Price, build_company_rating, news_score
from src.earnings import load_earnings


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / "test.db"
    monkeypatch.setattr(record, "DB_PATH", path)
    return path


def headlines(*scores):
    return [Headline(text=f"Headline {i}", source="Test", url=f"https://example.com/{i}", published=date(2026, 12, 1), score=s) for i, s in enumerate(scores)]


def kq(day=date(2026, 12, 28), change=-1.13):
    return build_company_rating(
        "KQ", load_earnings().get("KQ"),
        Price(kes=5.26, change_4w_pct=change, trade_date=day, source="afx.kwayisi.org", url="https://afx.kwayisi.org/nse/kq/"),
        headlines(-1, -1, -1),
    )


async def get(path):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        return await c.get(path)


async def test_company_rating_carries_every_number_and_its_source(db):
    record.save(kq())
    r = await get("/ratings/kq")
    assert r.status_code == 200
    d = r.json()
    assert d["company"] == "Kenya Airways"
    assert d["rating"]["label"] == "HOLD"
    assert d["rating"]["score"] == pytest.approx(-0.435, abs=0.001)
    assert d["price"]["trade_date"] == "2026-12-28"
    assert d["earnings"]["profit_change"] == pytest.approx(-32.26, abs=0.01)
    assert d["earnings"]["sources"][0]["url"].startswith("https://")
    assert d["price"]["url"].startswith("https://")
    assert d["headlines"][0]["score"] == -1
    assert "loss widened" in d["summary"] and "HOLD" in d["summary"]


async def test_latest_trade_date_wins_and_a_repeat_adds_nothing(db):
    assert record.save(kq(date(2026, 12, 28))) is True
    assert record.save(kq(date(2026, 12, 24), change=5)) is True
    assert record.save(kq(date(2026, 12, 28), change=9)) is False
    d = (await get("/ratings/KQ")).json()
    assert d["price"]["trade_date"] == "2026-12-28"
    assert d["price"]["change_4w_pct"] == -1.13
    assert [r["ticker"] for r in (await get("/ratings")).json()].count("KQ") == 1
    assert len((await get("/record?ticker=KQ")).json()) == 2


async def test_unknown_or_unchecked_company_is_not_found(db, monkeypatch):
    monkeypatch.setattr("src.api.load_earnings", lambda: {"KQ": load_earnings()["KQ"]})
    assert (await get("/ratings/NOPE")).status_code == 404
    assert (await get("/ratings/SCOM")).status_code == 404


async def test_a_saved_rating_disappears_when_its_earnings_are_no_longer_checked(db, monkeypatch):
    record.save(kq())
    monkeypatch.setattr("src.api.load_earnings", lambda: {})
    assert (await get("/ratings")).json() == []
    assert (await get("/ratings/KQ")).status_code == 404


async def test_a_checked_company_without_any_price_has_no_rating_and_says_why(db, monkeypatch):
    monkeypatch.setattr("src.api.load_earnings", lambda: {"KQ": load_earnings()["KQ"]})
    d = (await get("/ratings/KQ")).json()
    assert d["rating"]["label"] == "NO_RATING" and d["price"] is None
    assert "4-week price change" in d["summary"] and "news" not in d["summary"]
    assert [r["ticker"] for r in (await get("/ratings")).json()] == ["KQ"]


@pytest.mark.parametrize("today, expected", [(date(2027, 1, 1), False), (date(2027, 1, 2), True)])
async def test_a_rating_is_out_of_date_after_four_days(db, monkeypatch, today, expected):
    monkeypatch.setattr("src.api.today_in_nairobi", lambda: today)
    record.save(kq(date(2026, 12, 28)))
    assert (await get("/ratings/KQ")).json()["out_of_date"] is expected


async def test_the_list_leaves_out_headlines(db):
    record.save(kq())
    assert "headlines" not in (await get("/ratings")).json()[0]


def test_summary_counts_headlines_instead_of_overstating_them():
    assert "3 negative, 0 positive and 0 neutral" in kq().summary


@pytest.mark.parametrize("scores, expected", [
    ((), None),
    ((0, 0, 0, 0), 0),
    ((1, 0, 0), 0),
    ((1, 1, 0), 0),
    ((1, 1, 1, 0), 1),
    ((-1, -1, 1), -1),
    ((1, 1, -1, -1), 0),
])
def test_news_counts_only_when_three_headlines_take_a_side(scores, expected):
    assert news_score(headlines(*scores)) == expected


def test_summary_says_when_too_few_headlines_took_a_side():
    e = load_earnings()["KQ"]
    price = Price(kes=5.26, change_4w_pct=-1.13, trade_date=date(2026, 12, 28), source="afx.kwayisi.org", url="https://afx.kwayisi.org/nse/kq.html")
    assert "fewer than 3" in build_company_rating("KQ", e, price, headlines(1, 0, 0)).summary
    assert "fewer than 3" not in build_company_rating("KQ", e, price, headlines(1, 1, 1)).summary
    assert "fewer than 3" not in build_company_rating("KQ", e, price, headlines(0, 0, 0)).summary


def test_kenya_power_replaces_bamburi():
    assert "KPLC" in SECTORS and "BAMB" not in SECTORS and len(SECTORS) == 10


def test_missing_price_change_gives_no_rating_and_says_why():
    c = kq(change=None)
    assert c.rating.label == "NO_RATING"
    assert "4-week price change" in c.summary


async def test_one_unreadable_saved_row_never_hides_the_others(db, caplog):
    import sqlite3
    record.save(kq(date(2026, 12, 24)))
    with sqlite3.connect(db) as conn:
        conn.execute("INSERT INTO ratings (ticker, trade_date, payload) VALUES ('KQ', '2026-12-28', '{\"broken\": null}')")
    assert (await get("/ratings/KQ")).json()["price"]["trade_date"] == "2026-12-24"
    assert [r["trade_date"] for r in (await get("/record")).json()] == ["2026-12-24"]
    assert "unreadable" in caplog.text


async def test_only_the_sokoiq_site_may_read_the_api_from_a_browser(db):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        ours = await c.get("/ratings", headers={"Origin": "https://sokoiq.vercel.app"})
        other = await c.get("/ratings", headers={"Origin": "https://evil.vercel.app"})
    assert ours.headers["access-control-allow-origin"] == "https://sokoiq.vercel.app"
    assert "access-control-allow-origin" not in other.headers and "access-control-allow-credentials" not in ours.headers
