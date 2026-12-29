import asyncio
import hmac
import json
import logging
import os
import re
from datetime import date, datetime, timedelta, timezone

from fastapi import FastAPI, Header, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, SecretStr, ValidationError, field_validator

from src import limits, record, refresh
from src.company_rating import SECTORS, CompanyRating, build_company_rating
from src.earnings import load_earnings
from src.graph import Visit, live_run

logger = logging.getLogger(__name__)

# At debug level the web server logs every socket message, which would include a visitor's key.
for _name in ("uvicorn.error", "websockets", "websockets.server"):
    logging.getLogger(_name).addFilter(lambda entry: entry.levelno > logging.DEBUG)

app = FastAPI(title="SokoIQ API", version="1.0.0")

SITES = ["https://sokoiq.vercel.app", "http://localhost:3000", "http://localhost:3001"]

app.add_middleware(CORSMiddleware, allow_origins=SITES, allow_methods=["GET"])


@app.get("/health")
async def health():
    return {"status": "ok"}


OUT_OF_DATE_AFTER = timedelta(days=4)


class PublicRating(CompanyRating):
    out_of_date: bool


def now_in_nairobi() -> datetime:
    return datetime.now(timezone(timedelta(hours=3)))


def today_in_nairobi() -> date:
    return now_in_nairobi().date()


def _public_rating(ticker: str) -> PublicRating | None:
    """The saved rating, or "No rating" when no price was ever collected. None if earnings are unchecked."""
    earnings = load_earnings().get(ticker)
    if earnings is None:
        return None
    found = record.latest(ticker) or build_company_rating(ticker, earnings, None, [])
    old = found.price is not None and today_in_nairobi() - found.price.trade_date > OUT_OF_DATE_AFTER
    return PublicRating(**found.model_dump(), out_of_date=old)


@app.get("/ratings", response_model_exclude={"__all__": {"headlines"}})
def list_ratings() -> list[PublicRating]:
    return [r for t in SECTORS if (r := _public_rating(t))]


@app.get("/ratings/{ticker}")
def get_rating(ticker: str) -> PublicRating:
    found = _public_rating(ticker.upper())
    if found is None:
        raise HTTPException(status_code=404, detail="No rating for this company.")
    return found


@app.get("/record")
def list_record(ticker: str | None = None) -> list[record.RecordRow]:
    checked = load_earnings()
    if ticker is None:
        return record.history(list(checked))
    if ticker.upper() not in checked:
        raise HTTPException(status_code=404, detail="No record for this company.")
    return record.history([ticker.upper()])


@app.post("/refresh")
async def refresh_ratings(authorization: str = Header(default="")) -> StreamingResponse:
    """Sends one line per company as it finishes, so a slow run never looks like a dead connection."""
    secret = os.environ.get("REFRESH_TOKEN")
    if not secret:
        raise HTTPException(status_code=503, detail="Refresh is switched off.")
    if not hmac.compare_digest(authorization.encode(), f"Bearer {secret}".encode()):
        raise HTTPException(status_code=401, detail="Wrong or missing refresh secret.")
    if refresh.running.locked():
        raise HTTPException(status_code=409, detail="A refresh is already running.")

    async def lines():
        async for done in refresh.refresh_all(now_in_nairobi()):
            # A space keeps the connection open and changes nothing in the JSON line that follows.
            yield json.dumps({"ticker": done[0], "result": done[1]}) + "\n" if done else " "

    return StreamingResponse(lines(), media_type="application/x-ndjson")


class RunOptions(BaseModel):
    """The visitor's first message. Both fields are optional and neither is ever stored."""
    api_key: SecretStr | None = Field(default=None, max_length=300)
    workspace_id: str | None = Field(default=None, max_length=100, pattern=r"^wrkspc_[A-Za-z0-9_]+$")

    @field_validator("api_key")
    @classmethod
    def printable(cls, v: SecretStr | None) -> SecretStr | None:
        if v is not None and not re.fullmatch(r"[!-~]*", v.get_secret_value()):
            raise ValueError("not a key")
        return v if v and v.get_secret_value() else None


@app.websocket("/ws/run/{ticker}")
async def run_live(websocket: WebSocket, ticker: str) -> None:
    """One socket, one visitor, one run."""
    await websocket.accept()
    # Browsers always send an origin, so this stops other websites from starting runs.
    if websocket.headers.get("origin", SITES[0]) not in SITES:
        await websocket.close(code=4403)
        return
    # Fly sets this header itself. Without it, every visitor would share the proxy's address.
    visitor = websocket.headers.get("fly-client-ip") or (websocket.client.host if websocket.client else "")
    with limits.run_slot(visitor) as allowed:
        if allowed:
            await _run(websocket, ticker.upper())
        else:
            await websocket.close(code=4429)


async def _run(websocket: WebSocket, ticker: str) -> None:
    if ticker not in load_earnings():
        await websocket.close(code=4004)
        return
    try:
        options = RunOptions.model_validate_json(await asyncio.wait_for(websocket.receive_text(), timeout=10))
    except WebSocketDisconnect:
        return
    except (ValidationError, asyncio.TimeoutError, KeyError):  # KeyError: the message was not text
        await websocket.close(code=4400)
        return
    try:
        visit = Visit(today=today_in_nairobi(), api_key=options.api_key, workspace_id=options.workspace_id)
        async for event in live_run(ticker, visit):
            await websocket.send_json(event)
        await websocket.close()
    except WebSocketDisconnect:
        pass
    except Exception as e:
        # Type only: an error message could carry the visitor's key.
        logger.error("Live run failed for %s: %s", ticker, type(e).__name__)
        await websocket.send_json({"type": "error", "data": {"message": "The run stopped early. Please try again."}})
        await websocket.close()
