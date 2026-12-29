"""Compares the two Haiku models on the same saved ratings. Costs a few cents at most.

Usage: DB_PATH=/path/to/ratings.db ANTHROPIC_API_KEY=... uv run python -m scripts.compare_models results.md
Set WORKSPACE_ID as well if the key needs one.
"""
import asyncio
import os
import statistics
import sys
import time
from pathlib import Path

import anthropic

from src import record
from src.company_rating import SECTORS
from src.explain import OPTIONS, render, write

RUNS = 3
PRICE_PER_MILLION = {"claude-haiku-4-5": (1.00, 5.00), "claude-haiku-5-5": (0.10, 0.50)}


async def one(c, client, model, limit):
    async with limit:
        start = time.monotonic()
        try:
            replies, text, problem = await write(c, client, model)
        except anthropic.APIError as e:
            return {"model": model, "ticker": c.ticker, "seconds": 0, "cost": 0, "problem": f"API error: {type(e).__name__}", "text": "", "tries": 0}
    into, out = PRICE_PER_MILLION[model]
    return {
        "model": model, "ticker": c.ticker, "seconds": time.monotonic() - start, "text": text if problem else render(text, c),
        "cost": sum(m.usage.input_tokens * into + m.usage.output_tokens * out for m in replies) / 1e6,
        "problem": problem, "tries": len(replies),
    }


async def main(out: Path) -> None:
    rated = [c for t in SECTORS if (c := record.latest(t)) and c.rating.score is not None]
    limit = asyncio.Semaphore(8)
    workspace = os.environ.get("WORKSPACE_ID")
    headers = {"anthropic-workspace-id": workspace} if workspace else None
    async with anthropic.AsyncAnthropic(timeout=60, default_headers=headers) as client:
        rows = await asyncio.gather(*(one(c, client, m, limit) for m in OPTIONS for c in rated for _ in range(RUNS)))
    lines = ["# Haiku comparison", "", f"{len(rated)} companies, {RUNS} runs each, same facts and prompt.", "",
             "| Model | Shown to visitors | Right first time | Median seconds | Cost per 1,000 explanations |", "|---|---|---|---|---|"]
    for m in OPTIONS:
        mine = [r for r in rows if r["model"] == m]
        passed = sum(r["problem"] is None for r in mine)
        first = sum(r["problem"] is None and r["tries"] == 1 for r in mine)
        lines.append(f"| {m} | {passed} of {len(mine)} | {first} | {statistics.median(r['seconds'] for r in mine):.1f} | ${statistics.mean(r['cost'] for r in mine) * 1000:.2f} |")
    for r in rows:
        lines += ["", f"**{r['ticker']}, {r['model']}:** {'shown' if r['problem'] is None else 'rejected, ' + r['problem']}", "", r["text"]]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:9]))


if __name__ == "__main__":
    if len(sys.argv) != 2 or "ANTHROPIC_API_KEY" not in os.environ or "DB_PATH" not in os.environ:
        sys.exit(__doc__)
    asyncio.run(main(Path(sys.argv[1])))
