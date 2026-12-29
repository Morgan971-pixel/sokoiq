"""Saves one Kenya Airways rating for local page work. The headlines are samples.

Usage: DB_PATH=/tmp/sokoiq-dev.db uv run python -m scripts.seed_dev
"""
import os
import sys
from datetime import date

from src import record
from src.company_rating import Headline, Price, build_company_rating
from src.earnings import load_earnings

if os.environ.get("FLY_APP_NAME") or "DB_PATH" not in os.environ:
    sys.exit("Local use only: set DB_PATH to a throwaway file.")

day = date(2026, 12, 28)
sample = [Headline(text=f"Sample headline {i}, for page work only", source="Sample", url="https://example.com", published=day, score=s) for i, s in ((1, -1), (2, -1), (3, 0))]
price = Price(kes=5.26, change_4w_pct=-1.13, trade_date=day, source="afx.kwayisi.org", url="https://afx.kwayisi.org/nse/kq/")
print("saved" if record.save(build_company_rating("KQ", load_earnings().get("KQ"), price, sample)) else "already there")
