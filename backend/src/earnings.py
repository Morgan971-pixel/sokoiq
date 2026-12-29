"""Loads the earnings table. Rows not yet checked against their source are left out."""
import json
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, computed_field, field_validator

from src.rating import change_pct

EARNINGS_PATH = Path(__file__).parent.parent / "data" / "earnings.json"


class Source(BaseModel):
    label: str
    url: str

    @field_validator("url")
    @classmethod
    def web_link(cls, v: str) -> str:
        if not v.startswith("https://"):
            raise ValueError("source links must start with https://")
        return v


class Earnings(BaseModel):
    ticker: str
    company: str
    period: str
    published: date
    revenue_label: str
    revenue_now: float
    revenue_prior: float
    profit_now: float
    profit_prior: float
    source_type: Literal["company", "news"]
    sources: list[Source] = Field(min_length=1)
    note: str = ""
    checked: bool

    @field_validator("revenue_prior", "profit_prior")
    @classmethod
    def not_zero(cls, v: float) -> float:
        if v == 0:
            raise ValueError("a change cannot be calculated from zero")
        return v

    @computed_field
    @property
    def revenue_change(self) -> float:
        return change_pct(self.revenue_now, self.revenue_prior)

    @computed_field
    @property
    def profit_change(self) -> float:
        return change_pct(self.profit_now, self.profit_prior)

    @computed_field
    @property
    def loss_making(self) -> bool:
        return self.profit_now < 0


def load_earnings(path: Path = EARNINGS_PATH) -> dict[str, Earnings]:
    rows = [Earnings(**r) for r in json.loads(path.read_text(encoding="utf-8"))["rows"]]
    tickers = [r.ticker for r in rows]
    if len(tickers) != len(set(tickers)):
        raise ValueError("a company appears twice in the earnings table")
    return {r.ticker: r for r in rows if r.checked}
