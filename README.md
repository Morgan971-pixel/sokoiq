# SokoIQ

SokoIQ rates 10 stocks on the Nairobi Securities Exchange as BUY, HOLD or SELL, and shows the source behind every number. A fixed formula sets each rating. Visitors can also run the four-agent pipeline live.

Live at [sokoiq.vercel.app](https://sokoiq.vercel.app). The site's "How it works" page has the plain-language version of this file.

## The formula

Each company gets three scores, limited to the range -1 to +1. The rating is their plain average.

| Score | How it is worked out | Full score at |
|---|---|---|
| Earnings | Average of revenue change and profit-after-tax change, year on year, divided by 60 | 60% |
| Price | 4-week share price change divided by 10 | 10% |
| News | +1 or -1 for whichever side has more headlines in the last 90 days, and 0 for a tie or fewer than 3 scored headlines | n/a |

BUY starts at +0.50 and SELL at -0.50; anything between is HOLD. Four rules cover the awkward cases:

- A company losing money is never rated BUY.
- Missing earnings or a missing 4-week price change means "No rating".
- With no recent news, the score averages earnings and price, and says so.
- A rating is marked "out of date" once its price is more than 4 days old.

### Worked example: Kenya Airways

Results for the half year to 30 June 2026, with prices and headlines fetched on 28 December 2026.

| Score | Inputs | Working | Result |
|---|---|---|---|
| Earnings | Total income +9.06%, loss 32.26% bigger | (9.06 - 32.26) / 2 / 60 | -0.193 |
| Price | -1.13% over 4 weeks | -1.13 / 10 | -0.113 |
| News | 1 positive, 18 negative | more negative | -1.000 |
| **Average** | | (-0.193 - 0.113 - 1.000) / 3 | **-0.435, HOLD** |

The code is in [`backend/src/rating.py`](backend/src/rating.py), a pure function with no network or database access.

## How it runs

```
GitHub Actions, weekdays 19:30 Nairobi
        |  POST /refresh
        v
FastAPI on Fly.io  <---- prices:    afx.kwayisi.org
        |          <---- headlines: Google News RSS
        |          <---- earnings:  backend/data/earnings.json (from company results)
        v
SQLite: one rating per company per trading day, never overwritten
        |
        v
Next.js on Vercel
```

The refresh handles one company at a time, a minute apart, as the price site's robots.txt asks. It takes about 10 minutes. If a source fails, that company keeps its last rating and the others carry on. It saves a price only once the trading day is over.

Visitors can also watch a live run on any company page. It is a LangGraph pipeline with four agents that run in order and stream their progress over a WebSocket:

1. **Filing analyst** reads the checked earnings table.
2. **Market analyst** reads the latest saved price.
3. **News analyst** fetches headlines and scores them with fixed word rules.
4. **Memo writer** applies the formula and writes the summary.

The formula sets every rating. With a visitor's own Anthropic API key, the memo writer also adds an explanation from Claude. The model writes sentences with placeholders, and the code fills in the rating, every figure and every rise or fall. Text that adds its own numbers, ratings or advice is rejected and retried once, then replaced by the standard summary. The key is used for that one run and is never saved or logged. Live runs are not added to the record, and each visitor gets 10 every 10 minutes.

## Scope and assumptions

- **Weights:** the three scores count equally, and the 60% and 10% scales are design choices. They have not been backtested.
- **News:** scores are +1, 0 or -1, so news often decides whether a company crosses the BUY or SELL line. A strong profit report can raise both the earnings and news scores.
- **Headlines:** fixed word rules can miss context. Each outlet covering an event counts, and Google News returns about 100 headlines per search.
- **Earnings:** figures come from each company's published results and are added after each release. Corrections apply from the next trading day, because saved ratings are never edited.
- **Prices:** closing prices come from one source, afx.kwayisi.org.
- **Coverage:** debt, dividends and valuation are outside the ratings' scope.

## Run it locally

You need Python 3.11.5 or newer, [uv](https://docs.astral.sh/uv/), and Node 22.18 or newer. No API key is required.

Start the backend with one saved Kenya Airways rating (its headlines are samples):

```bash
cd backend
uv sync
export DB_PATH=/tmp/sokoiq-dev.db
uv run python -m scripts.seed_dev
uv run uvicorn src.api:app --port 8000
```

Then start the site in a second terminal and open http://localhost:3000:

```bash
cd frontend
npm install
npm run dev
```

To collect real prices and headlines, start the backend with `REFRESH_TOKEN=local` set, then run:

```bash
curl -N -X POST -H "Authorization: Bearer local" http://localhost:8000/refresh
```

### Settings

| Name | Where | Purpose |
|---|---|---|
| `DB_PATH` | backend | SQLite file. Defaults to `backend/sokoiq.db` |
| `REFRESH_TOKEN` | backend and GitHub secret | Protects `/refresh`, which stays off until this is set |
| `NEXT_PUBLIC_API_URL` | frontend | Backend address. Defaults to `http://localhost:8000` |

### Checks

```bash
cd backend && uv run pytest
cd frontend && npm test && npm run build && npx tsc --noEmit
```

GitHub Actions runs the same checks on every push.

## API

| Route | Returns |
|---|---|
| `GET /ratings` | Latest rating for each published company |
| `GET /ratings/{ticker}` | One rating with its earnings, price, headlines and sources |
| `GET /record?ticker=KQ` | Dated ratings, newest first |
| `POST /refresh` | Collects new data; needs the refresh token |
| `WS /ws/run/{ticker}` | A live run of the four agents |

## Where things are

```
backend/
  data/earnings.json      Earnings figures, each with its source
  src/rating.py           The formula
  src/company_rating.py   Turns inputs into a rating and a written summary
  src/headlines.py        Fetches and scores headlines
  src/prices.py           Reads prices
  src/refresh.py          Daily update
  src/record.py           Saved ratings
  src/graph.py            The four agents
  src/explain.py          Optional Claude explanation and its checks
  src/limits.py           Limits on live runs
  src/api.py              Routes
frontend/
  app/(site)/             Home, company, record and "How it works" pages
  components/site/        Score line, score bars, live run
  lib/                    API calls, label placement, worked example
```

Companies covered: Safaricom, Equity Group, KCB Group, Co-operative Bank, East African Breweries, BAT Kenya, KenGen, Kenya Power, Kenya Airways and Jubilee Holdings.

For information only. Not investment advice.
