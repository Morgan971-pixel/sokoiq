"""The live run: four agents in a fixed order, each reporting to one visitor.

  filing analyst -> market analyst -> news analyst -> memo writer

Only the memo writer can use an AI model, and only when the visitor supplies a key. Nothing here
writes to the rating record.
"""
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import date
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from pydantic import SecretStr

from src import record
from src.company_rating import SECTORS, CompanyRating, Headline, Price, build_company_rating, describe_earnings
from src.earnings import Earnings, load_earnings
from src.explain import explain
from src.live_news import recent_headlines
from src.rating import fixed, score_text


@dataclass(frozen=True)
class Visit:
    """One visitor's run. The key lives here, outside the pipeline state, and never prints."""
    today: date
    api_key: SecretStr | None = None
    workspace_id: str | None = None


class State(TypedDict, total=False):
    ticker: str
    earnings: Earnings | None
    saved: CompanyRating | None
    price: Price | None
    headlines: list[Headline]


def _step(runtime: Runtime[Visit], agent: str, status: str, message: str) -> None:
    runtime.stream_writer({"type": "step", "data": {"agent": agent, "status": status, "message": message}})


def _day(d: date) -> str:
    return f"{d:%-d %b %Y}"


async def filing_analyst(state: State, runtime: Runtime[Visit]) -> State:
    _step(runtime, "filing_analyst", "running", "Reading the latest checked results")
    e = load_earnings().get(state["ticker"])
    _step(runtime, "filing_analyst", "done", f"{e.period}: {describe_earnings(e)}." if e else "No checked results.")
    return {"earnings": e}


async def market_analyst(state: State, runtime: Runtime[Visit]) -> State:
    _step(runtime, "market_analyst", "running", "Reading the latest saved price")
    saved = record.latest(state["ticker"])
    p = saved.price if saved else None
    if p is None:
        text = "No price has been saved yet."
    else:
        change = "4-week change not available" if p.change_4w_pct is None else f"{'-' if p.change_4w_pct < 0 else '+'}{fixed(p.change_4w_pct, 1)}% over 4 weeks"
        text = f"KES {p.kes:,.2f} on {_day(p.trade_date)}, {change}."
    _step(runtime, "market_analyst", "done", text)
    return {"saved": saved, "price": p}


async def news_analyst(state: State, runtime: Runtime[Visit]) -> State:
    saved = state["saved"]
    if saved is None:
        _step(runtime, "news_analyst", "done", "Skipped, because a rating needs a price.")
        return {"headlines": []}
    _step(runtime, "news_analyst", "running", "Scoring headlines from the last 90 days")
    found = await recent_headlines(state["ticker"], runtime.context.today)
    headlines = saved.headlines if found is None else found
    up, down = sum(h.score > 0 for h in headlines), sum(h.score < 0 for h in headlines)
    text = f"{up} positive, {down} negative, {len(headlines) - up - down} neutral." if headlines else "No recent headlines name the company."
    if found is None:
        text = f"The news source did not answer. Using the headlines saved with the {_day(saved.price.trade_date)} rating: {text}"
    _step(runtime, "news_analyst", "done", text)
    return {"headlines": headlines}


async def memo_writer(state: State, runtime: Runtime[Visit]) -> State:
    key = runtime.context.api_key
    _step(runtime, "memo_writer", "running", "Applying the formula and asking Claude to explain it" if key else "Applying the formula and writing the summary")
    c = build_company_rating(state["ticker"], state["earnings"], state["price"], state["headlines"])
    text = await explain(c, key.get_secret_value() if key else None, runtime.context.workspace_id)
    r, saved = c.rating, state["saved"]
    _step(runtime, "memo_writer", "done", "No rating." if r.score is None else f"{r.label}, score {score_text(r.score)}.")
    runtime.stream_writer({"type": "result", "data": {
        "rating": r.model_dump(),
        "saved": {**saved.rating.model_dump(include={"label", "score", "earnings", "news"}), "trade_date": saved.price.trade_date.isoformat()} if saved else None,
        "explanation": text.model_dump(),
    }})
    return {}


def _build():
    graph = StateGraph(State, context_schema=Visit)
    graph.add_sequence([filing_analyst, market_analyst, news_analyst, memo_writer])
    graph.add_edge(START, "filing_analyst")
    graph.add_edge("memo_writer", END)
    return graph.compile()


PIPELINE = _build()


async def live_run(ticker: str, visit: Visit) -> AsyncIterator[dict]:
    """Yields this visitor's events as each agent works."""
    if ticker not in SECTORS:
        raise ValueError("unknown company")
    async for event in PIPELINE.astream({"ticker": ticker}, context=visit, stream_mode="custom"):
        yield event
