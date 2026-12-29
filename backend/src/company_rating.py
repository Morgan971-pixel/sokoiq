"""One company's rating together with every input behind it."""
from datetime import date

from pydantic import BaseModel

from src.earnings import Earnings
from src.rating import Rating, fixed, rate

SECTORS = {
    "SCOM": ("Safaricom", "Telecoms"),
    "EQTY": ("Equity Group", "Banking"),
    "KCB": ("KCB Group", "Banking"),
    "EABL": ("East African Breweries", "Consumer goods"),
    "KEGN": ("KenGen", "Energy"),
    "COOP": ("Co-operative Bank", "Banking"),
    "BAT": ("BAT Kenya", "Consumer goods"),
    "KQ": ("Kenya Airways", "Aviation"),
    "JUB": ("Jubilee Holdings", "Insurance"),
    "KPLC": ("Kenya Power", "Energy"),
}


class Price(BaseModel):
    kes: float
    change_4w_pct: float | None
    trade_date: date
    source: str
    url: str


class Headline(BaseModel):
    text: str
    source: str
    url: str
    published: date
    score: int


class CompanyRating(BaseModel):
    ticker: str
    company: str
    sector: str
    rating: Rating
    earnings: Earnings | None
    price: Price | None
    headlines: list[Headline]
    summary: str


# One or two headlines are too few to move a third of the rating.
MIN_SCORED_HEADLINES = 3


def news_score(headlines: list[Headline]) -> int | None:
    """+1, 0 or -1 for the larger side, or 0 when fewer than three headlines take a side.

    None when there are no recent headlines at all.
    """
    if not headlines:
        return None
    if sum(h.score != 0 for h in headlines) < MIN_SCORED_HEADLINES:
        return 0
    balance = sum(h.score for h in headlines)
    return (balance > 0) - (balance < 0)


def _pct(x: float) -> str:
    return f"{fixed(x, 1)}%"


def moved(x: float, up: str = "rose", down: str = "fell") -> str:
    return "did not change" if float(fixed(x, 1)) == 0 else f"{up if x > 0 else down} {_pct(x)}"


def _profit_sentence(e: Earnings) -> str:
    if e.profit_now < 0 and e.profit_prior < 0:
        return f"its loss {'narrowed' if e.profit_change > 0 else 'widened'} {_pct(e.profit_change)}"
    if e.profit_now < 0:
        return "it moved from a profit to a loss"
    if e.profit_prior < 0:
        return "it moved from a loss to a profit"
    return f"profit after tax {moved(e.profit_change)}"


def describe_earnings(e: Earnings) -> str:
    return f"{e.revenue_label.lower()} {moved(e.revenue_change)} and {_profit_sentence(e)}"


def write_summary(company: str, r: Rating, e: Earnings | None, p: Price | None, headlines: list[Headline]) -> str:
    """The standard written brief, built only from the stored numbers."""
    out: list[str] = []
    if r.label == "NO_RATING":
        missing = [w for f, w in (("missing_earnings", "checked earnings"), ("missing_price", "its 4-week price change")) if f in r.flags]
        out.append(f"{company} has no rating because SokoIQ is missing {' and '.join(missing)}.")
    else:
        out.append(f"{company} is rated {r.label}.")
    if e:
        out.append(f"In its latest results, {describe_earnings(e)}.")
    if p is None:
        return " ".join(out)
    if p.change_4w_pct is not None:
        at = f" to KES {p.kes:,.2f}" if p.kes is not None else ""
        out.append(f"The share price {moved(p.change_4w_pct)} over 4 weeks{at}.")
    if r.news is None:
        out.append("No recent news was found, so any score uses earnings and price only.")
    else:
        up, down = sum(h.score > 0 for h in headlines), sum(h.score < 0 for h in headlines)
        out.append(f"Headlines from the last 90 days: {down} negative, {up} positive and {len(headlines) - up - down} neutral.")
        if 0 < up + down < MIN_SCORED_HEADLINES:
            out.append(f"News scores 0 because fewer than {MIN_SCORED_HEADLINES} headlines were positive or negative.")
    if "loss_cap" in r.flags:
        out.append("Its score is high enough for a BUY, but a company losing money is held at HOLD.")
    return " ".join(out)


def build_company_rating(ticker: str, earnings: Earnings | None, price: Price | None, headlines: list[Headline]) -> CompanyRating:
    company, sector = SECTORS[ticker]
    rating = rate(
        revenue_change=earnings.revenue_change if earnings else None,
        profit_change=earnings.profit_change if earnings else None,
        loss_making=earnings.loss_making if earnings else False,
        price_change=price.change_4w_pct if price else None,
        news_score=news_score(headlines),
    )
    return CompanyRating(
        ticker=ticker, company=company, sector=sector, rating=rating, earnings=earnings, price=price,
        headlines=headlines, summary=write_summary(company, rating, earnings, price, headlines),
    )
