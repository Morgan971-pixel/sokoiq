"""The SokoIQ rating formula. Pure: no network, no database, no AI.

Three parts, each limited to -1..+1, are averaged with equal weight:
  earnings  average of revenue change and profit change, where 60% is a full score
  price     4-week price change, where 10% is a full score
  news      +1, 0 or -1 from recent headlines, worked out in company_rating.news_score
"""
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from pydantic import BaseModel, Field

EARNINGS_FULL_SCORE = 60.0
PRICE_FULL_SCORE = 10.0
THRESHOLD = 0.5

Label = Literal["BUY", "HOLD", "SELL", "NO_RATING"]
Flag = Literal["missing_earnings", "missing_price", "no_recent_news", "loss_cap"]


class Rating(BaseModel):
    label: Label
    score: float | None
    earnings: float | None
    price: float | None
    news: int | None
    flags: list[Flag] = Field(default_factory=list)


def change_pct(now: float, prior: float) -> float:
    """Change measured against the size of last year's figure, so a growing loss is negative."""
    return (now - prior) / abs(prior) * 100


def fixed(x: float, digits: int) -> str:
    """The size of x with halves rounded up, matching how the site rounds."""
    return str(Decimal(abs(x)).quantize(Decimal(1).scaleb(-digits), ROUND_HALF_UP))


def score_text(x: float) -> str:
    """Two decimals. Just under 0.50 it is cut to three, so a HOLD never looks like it reached 0.50."""
    size = fixed(x, 2)
    if abs(x) < THRESHOLD and size == "0.50":
        size = f"{int(abs(x) * 1000) / 1000:.3f}"
    if float(size) == 0:
        return size
    return f"{'-' if x < 0 else '+'}{size}"


def _limit(x: float) -> float:
    return max(-1.0, min(1.0, x))


def rate(
    *,
    revenue_change: float | None,
    profit_change: float | None,
    loss_making: bool,
    price_change: float | None,
    news_score: int | None,
) -> Rating:
    flags: list[Flag] = []
    earnings = price = None
    if revenue_change is None or profit_change is None:
        flags.append("missing_earnings")
    else:
        earnings = _limit((revenue_change + profit_change) / 2 / EARNINGS_FULL_SCORE)
    if price_change is None:
        flags.append("missing_price")
    else:
        price = _limit(price_change / PRICE_FULL_SCORE)
    if news_score is None:
        flags.append("no_recent_news")

    if earnings is None or price is None:
        return Rating(label="NO_RATING", score=None, earnings=earnings, price=price, news=news_score, flags=flags)

    parts = [earnings, price] + ([] if news_score is None else [news_score])
    score = round(sum(parts) / len(parts), 9)  # removes floating-point dust at the thresholds
    label: Label = "BUY" if score >= THRESHOLD else "SELL" if score <= -THRESHOLD else "HOLD"
    if label == "BUY" and loss_making:
        label = "HOLD"
        flags.append("loss_cap")
    return Rating(label=label, score=score, earnings=earnings, price=price, news=news_score, flags=flags)
