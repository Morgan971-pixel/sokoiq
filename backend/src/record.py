"""The dated rating record: at most one rating per company per trade date, never overwritten."""
import logging
import os
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

from pydantic import BaseModel, ValidationError

from src.company_rating import CompanyRating
from src.rating import Label

logger = logging.getLogger(__name__)

DB_PATH = Path(os.environ.get("DB_PATH", str(Path(__file__).parent.parent / "sokoiq.db")))


class RecordRow(BaseModel):
    ticker: str
    company: str
    trade_date: date
    saved_at: str
    label: Label
    score: float | None
    earnings: float | None
    price: float | None
    news: int | None
    kes: float | None


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """CREATE TABLE IF NOT EXISTS ratings (
               ticker     TEXT NOT NULL,
               trade_date TEXT NOT NULL,
               saved_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
               payload    TEXT NOT NULL,
               PRIMARY KEY (ticker, trade_date)
           )"""
    )
    return conn


def save(rating: CompanyRating) -> bool:
    """Returns False when that company already has a rating for that trade date."""
    if rating.price is None:
        raise ValueError("a rating without a price has no trade date")
    with closing(_connect()) as conn, conn:
        cur = conn.execute(
            "INSERT OR IGNORE INTO ratings (ticker, trade_date, payload) VALUES (?, ?, ?)",
            (rating.ticker, rating.price.trade_date.isoformat(), rating.model_dump_json()),
        )
        return cur.rowcount == 1


def _read(payload: str) -> CompanyRating | None:
    """None for an unreadable row, so one bad row cannot hide every other rating."""
    try:
        return CompanyRating.model_validate_json(payload)
    except ValidationError:
        logger.error("Skipped an unreadable saved rating")
        return None


def latest(ticker: str) -> CompanyRating | None:
    with closing(_connect()) as conn:
        rows = conn.execute("SELECT payload FROM ratings WHERE ticker = ? ORDER BY trade_date DESC", (ticker,))
        return next((c for (payload,) in rows if (c := _read(payload))), None)


def has(ticker: str, trade_date: date) -> bool:
    with closing(_connect()) as conn:
        return conn.execute("SELECT 1 FROM ratings WHERE ticker = ? AND trade_date = ?", (ticker, trade_date.isoformat())).fetchone() is not None


def history(tickers: list[str], limit: int = 500) -> list[RecordRow]:
    """Dated ratings for these companies, newest first."""
    marks = ",".join("?" * len(tickers))
    with closing(_connect()) as conn:
        rows = conn.execute(
            f"SELECT saved_at, payload FROM ratings WHERE ticker IN ({marks}) ORDER BY trade_date DESC, ticker LIMIT ?", (*tickers, limit)
        ).fetchall()
    out = []
    for saved_at, payload in rows:
        c = _read(payload)
        if c is None:
            continue
        r, p = c.rating, c.price
        out.append(RecordRow(
            ticker=c.ticker, company=c.company, trade_date=p.trade_date, saved_at=saved_at, label=r.label, score=r.score,
            earnings=r.earnings, price=r.price, news=r.news, kes=p.kes,
        ))
    return out
