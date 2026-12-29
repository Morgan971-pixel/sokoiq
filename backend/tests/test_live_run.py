import logging

import httpx
import pytest
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from src import graph, limits, live_news, record
from src.api import app
from src.explain import Explanation
from tests.test_ratings_api import headlines, kq

AGENTS = ["filing_analyst", "market_analyst", "news_analyst", "memo_writer"]


@pytest.fixture(autouse=True)
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(record, "DB_PATH", tmp_path / "t.db")
    monkeypatch.setattr(live_news, "_cache", {})
    monkeypatch.setattr(live_news, "_paused_until", 0.0)
    monkeypatch.setattr(limits, "_starts", {})
    news(monkeypatch, headlines(-1, -1, -1))


def news(monkeypatch, result):
    calls = []

    async def fetch(ticker, client, today):
        calls.append(ticker)
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(live_news, "fetch_headlines", fetch)
    return calls


def play(ws, options=None):
    ws.send_json(options or {})
    events = []
    while True:
        events.append(ws.receive_json())
        if events[-1]["type"] in ("result", "error"):
            return events


def run(options=None, ticker="KQ"):
    with TestClient(app).websocket_connect(f"/ws/run/{ticker}") as ws:
        return play(ws, options)


def test_a_run_without_a_key_uses_real_data_and_runs_the_agents_in_order():
    record.save(kq())
    events = run()
    done = [e["data"]["agent"] for e in events if e["type"] == "step" and e["data"]["status"] == "done"]
    assert done == AGENTS
    said = " ".join(e["data"]["message"] for e in events if e["type"] == "step")
    assert "loss widened 32.3%" in said and "KES 5.26" in said and "28 Dec 2026" in said and "3 negative" in said
    result = events[-1]["data"]
    assert result["rating"]["label"] == "HOLD"
    assert result["rating"]["score"] == pytest.approx(record.latest("KQ").rating.score)
    assert result["explanation"]["source"] == "standard"
    assert result["saved"]["trade_date"] == "2026-12-28"


def test_a_run_never_writes_to_the_record(monkeypatch):
    record.save(kq())
    before = record.latest("KQ")
    news(monkeypatch, headlines(1, 1, 1))
    assert run()[-1]["data"]["rating"]["news"] == 1
    assert record.latest("KQ") == before and len(record.history(["KQ"])) == 1


def test_two_visitors_on_one_company_never_see_each_others_updates(monkeypatch):
    record.save(kq())

    async def fake(c, key, workspace_id=None):
        return Explanation(text=f"for {key}", source="ai")

    monkeypatch.setattr(graph, "explain", fake)
    client = TestClient(app)
    with client.websocket_connect("/ws/run/KQ") as a, client.websocket_connect("/ws/run/KQ") as b:
        b_events = play(b, {"api_key": "visitor-b"})
        a_events = play(a, {"api_key": "visitor-a"})
    for events, mine, other in ((a_events, "visitor-a", "visitor-b"), (b_events, "visitor-b", "visitor-a")):
        assert len(events) == 9
        assert events[-1]["data"]["explanation"]["text"] == f"for {mine}"
        assert other not in str(events)


def test_many_runs_make_one_news_request(monkeypatch):
    record.save(kq())
    calls = news(monkeypatch, headlines(-1, -1, -1))
    for _ in range(3):
        run()
    assert calls == ["KQ"]


def test_headlines_are_fetched_again_when_the_copy_is_old(monkeypatch):
    record.save(kq())
    calls = news(monkeypatch, headlines(0))
    now = [1000.0]
    monkeypatch.setattr(live_news.time, "monotonic", lambda: now[0])
    run()
    now[0] += live_news.KEEP_SECONDS + 1
    run()
    assert calls == ["KQ", "KQ"]


def test_a_news_outage_uses_the_saved_headlines_says_so_and_waits_before_retrying(monkeypatch):
    record.save(kq())
    calls = news(monkeypatch, httpx.ConnectTimeout("down"))
    for _ in range(2):
        events = run()
        assert "using headlines from the 28 Dec 2026 rating" in str(events)
        assert events[-1]["data"]["rating"]["news"] == -1
    assert calls == ["KQ"]


def test_no_saved_price_means_no_rating_and_no_news_request(monkeypatch):
    calls = news(monkeypatch, headlines(1, 1, 1))
    result = run()[-1]["data"]
    assert result["rating"]["label"] == "NO_RATING" and result["saved"] is None
    assert calls == []


@pytest.mark.parametrize("ticker", ["NOPE", "SCOM"])
def test_unknown_or_unchecked_companies_are_refused(monkeypatch, ticker):
    from src.earnings import load_earnings
    only_kq = {"KQ": load_earnings()["KQ"]}
    monkeypatch.setattr("src.api.load_earnings", lambda: only_kq)
    with pytest.raises(WebSocketDisconnect) as e:
        run(ticker=ticker)
    assert e.value.code == 4004


@pytest.mark.parametrize("options", [{"api_key": "x" * 500}, {"api_key": "sk\nbad"}, {"workspace_id": "bad id\r\n"}, {"workspace_id": "wrkspc_\u00e9"}, ["not", "an object"]])
def test_malformed_options_are_refused(options, caplog):
    with pytest.raises(WebSocketDisconnect) as e:
        run(options)
    assert e.value.code == 4400
    assert "x" * 50 not in caplog.text


def refused(headers=None, ticker="KQ"):
    with pytest.raises(WebSocketDisconnect) as e:
        with TestClient(app).websocket_connect(f"/ws/run/{ticker}", headers=headers or {}) as ws:
            play(ws)
    return e.value.code


def test_a_message_that_is_not_text_is_refused():
    with TestClient(app).websocket_connect("/ws/run/KQ") as ws:
        ws.send_bytes(b"x")
        with pytest.raises(WebSocketDisconnect) as e:
            ws.receive_json()
    assert e.value.code == 4400


def test_another_website_cannot_start_a_run():
    assert refused({"Origin": "https://evil.vercel.app"}) == 4403


def test_one_visitor_is_limited_without_blocking_another(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(limits.time, "monotonic", lambda: now[0])
    for _ in range(limits.RUNS_PER_VISITOR):
        with limits.run_slot("a") as ok:
            assert ok
    assert refused({"Fly-Client-IP": "a"}) == 4429
    with limits.run_slot("b") as ok:
        assert ok
    now[0] += limits.WINDOW_SECONDS + 1
    with limits.run_slot("a") as ok:
        assert ok


def test_only_so_many_runs_happen_at_once_and_finished_runs_free_their_place(monkeypatch):
    monkeypatch.setattr(limits, "RUNS_AT_ONCE", 1)
    with limits.run_slot("a"):
        assert refused() == 4429
    assert limits._active == 0
    assert run()[-1]["type"] == "result"


async def test_a_source_that_hangs_costs_one_short_wait_then_every_company_moves_on(monkeypatch):
    import asyncio
    from datetime import date

    calls = []

    async def hang(ticker, client, today):
        calls.append(ticker)
        await asyncio.sleep(60)

    monkeypatch.setattr(live_news, "fetch_headlines", hang)
    monkeypatch.setattr(live_news, "FETCH_SECONDS", 0.05)
    got = await asyncio.gather(*(live_news.recent_headlines(t, date(2026, 12, 28)) for t in ("KQ", "EABL", "JUB")))
    assert got == [None, None, None] and calls == ["KQ"]


def test_the_key_is_never_logged_stored_or_echoed(monkeypatch, caplog, tmp_path):
    record.save(kq())
    key = "sk-ant-very-secret"
    caplog.set_level(logging.DEBUG)

    async def broken(c, k, workspace_id=None):
        assert k == key
        raise RuntimeError(f"unexpected failure with {k}")

    monkeypatch.setattr(graph, "explain", broken)
    events = run({"api_key": key})
    assert events[-1]["type"] == "error"
    assert key not in str(events)
    assert key not in caplog.text
    assert all(key.encode() not in f.read_bytes() for f in tmp_path.iterdir())


def test_a_real_server_at_debug_level_does_not_log_the_key(tmp_path):
    """Runs the actual web server, because its own debug log prints raw socket messages."""
    import os
    import socket
    import subprocess
    import sys
    import time

    from websockets.exceptions import ConnectionClosed
    from websockets.sync.client import connect

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    log = tmp_path / "server.log"
    env = {**os.environ, "DB_PATH": str(tmp_path / "s.db"), "PYTHONUNBUFFERED": "1"}
    with log.open("w") as out:
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "src.api:app", "--ws-max-size", "4096", "--port", str(port), "--log-level", "debug"], stdout=out, stderr=out, env=env
        )
        try:
            for _ in range(100):
                try:
                    ws = connect(f"ws://127.0.0.1:{port}/ws/run/KQ")
                    break
                except OSError:
                    time.sleep(0.1)
            with ws:
                ws.send('{"api_key": "sk-ant-very-secret"}')
                assert any('"result"' in m for m in ws)
            with connect(f"ws://127.0.0.1:{port}/ws/run/KQ") as big:
                big.send("very-secret" * 1000)
                with pytest.raises(ConnectionClosed) as closed:
                    big.recv()
                assert closed.value.rcvd.code == 1009  # too big
        finally:
            server.terminate()
            server.wait(10)
    text = log.read_text()
    assert "/ws/run/KQ" in text
    assert "very-secret" not in text
