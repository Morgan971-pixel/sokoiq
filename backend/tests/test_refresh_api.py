import json
from datetime import date

import httpx
import pytest
from httpx import ASGITransport, AsyncClient

from src import api, record, refresh
from src.company_rating import SECTORS
from src.earnings import load_earnings
from tests.test_refresh import FEED, page

TOKEN = "test-token"
AUTH = {"Authorization": f"Bearer {TOKEN}"}


@pytest.fixture(autouse=True)
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(record, "DB_PATH", tmp_path / "t.db")
    monkeypatch.setenv("REFRESH_TOKEN", TOKEN)
    monkeypatch.setattr(refresh, "PAUSE_SECONDS", 0)
    everyone = {t: load_earnings()["KQ"].model_copy(update={"ticker": t}) for t in SECTORS}
    monkeypatch.setattr(refresh, "load_earnings", lambda: everyone)
    monkeypatch.setattr(api, "load_earnings", lambda: everyone)


def sources(monkeypatch, broken=(), error=None, day="2026-12-28"):
    calls = []

    def reply(request):
        calls.append(str(request.url))
        if "kwayisi" not in request.url.host:
            return httpx.Response(200, text=FEED)
        if request.url.path.split("/")[-1].removesuffix(".html").upper() in broken:
            raise error or httpx.ConnectTimeout("timed out")
        return httpx.Response(200, text=page(day))

    monkeypatch.setattr(refresh, "new_client", lambda: httpx.AsyncClient(transport=httpx.MockTransport(reply)))
    return calls


async def call(method, path, headers=None):
    async with AsyncClient(transport=ASGITransport(app=api.app), base_url="http://test") as c:
        return await c.request(method, path, headers=headers)


def results(response):
    return {r["ticker"]: r["result"] for r in map(json.loads, response.text.splitlines())}


async def test_one_refresh_saves_every_company_and_a_second_adds_nothing(monkeypatch):
    sources(monkeypatch)
    first = await call("POST", "/refresh", AUTH)
    assert first.status_code == 200
    assert results(first) == {t: "saved" for t in SECTORS}
    assert results(await call("POST", "/refresh", AUTH)) == {t: "unchanged" for t in SECTORS}
    assert len((await call("GET", "/record")).json()) == 10


@pytest.mark.parametrize("error", [httpx.ConnectTimeout("timed out"), RuntimeError("a bug")])
async def test_one_company_failing_does_not_stop_the_other_nine(monkeypatch, error):
    sources(monkeypatch, broken=("KCB",), error=error)
    got = results(await call("POST", "/refresh", AUTH))
    assert got.pop("KCB") == f"failed: {type(error).__name__}"
    assert len(got) == 9 and set(got.values()) == {"saved"}


@pytest.mark.parametrize("headers", [None, {"Authorization": "Bearer wrong"}, {"Authorization": TOKEN}, {"Authorization": "Bearer "}, {"Authorization": "Bearer \u00e9".encode("latin-1").decode("latin-1")}])
async def test_refresh_needs_the_secret(monkeypatch, headers):
    calls = sources(monkeypatch)
    raw = {k: v.encode("latin-1") for k, v in headers.items()} if headers else None
    assert (await call("POST", "/refresh", raw)).status_code == 401
    assert calls == []


@pytest.mark.parametrize("value", [None, ""])
async def test_refresh_is_off_when_no_secret_is_set(monkeypatch, value):
    calls = sources(monkeypatch)
    monkeypatch.delenv("REFRESH_TOKEN") if value is None else monkeypatch.setenv("REFRESH_TOKEN", value)
    assert (await call("POST", "/refresh", {"Authorization": "Bearer "})).status_code == 503
    assert calls == []


async def test_a_second_refresh_is_refused_while_one_is_running(monkeypatch):
    calls = sources(monkeypatch)
    async with refresh.running:
        assert (await call("POST", "/refresh", AUTH)).status_code == 409
    assert calls == []


async def test_price_pages_are_a_minute_apart_and_the_connection_never_goes_quiet(monkeypatch):
    sources(monkeypatch)
    waits = []

    async def sleep(seconds):
        waits.append(seconds)

    monkeypatch.setattr(refresh, "PAUSE_SECONDS", 60)
    monkeypatch.setattr(refresh.asyncio, "sleep", sleep)
    r = await call("POST", "/refresh", AUTH)
    assert waits == [20] * 27
    assert r.text.count(" {") == 9 and len(r.text.splitlines()) == 10
    assert results(r) == {t: "saved" for t in SECTORS}


async def test_the_record_lists_dated_ratings_newest_first_and_filters(monkeypatch):
    for day in ("2026-12-24", "2026-12-28"):
        sources(monkeypatch, day=day)
        await call("POST", "/refresh", AUTH)
    everything = (await call("GET", "/record")).json()
    assert len(everything) == 20
    assert [r["trade_date"] for r in everything] == ["2026-12-28"] * 10 + ["2026-12-24"] * 10
    kq = (await call("GET", "/record?ticker=kq")).json()
    assert [(r["ticker"], r["trade_date"]) for r in kq] == [("KQ", "2026-12-28"), ("KQ", "2026-12-24")]
    assert {"company", "label", "score", "earnings", "price", "news", "kes", "saved_at"} <= kq[0].keys()


async def test_the_record_hides_unchecked_companies(monkeypatch):
    sources(monkeypatch)
    await call("POST", "/refresh", AUTH)
    monkeypatch.setattr(api, "load_earnings", lambda: {"KQ": load_earnings()["KQ"]})
    assert [r["ticker"] for r in (await call("GET", "/record")).json()] == ["KQ"]
    assert (await call("GET", "/record?ticker=SCOM")).status_code == 404
    assert (await call("GET", "/record?ticker=NOPE")).status_code == 404
