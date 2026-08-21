"""LINE webhook listener that only logs incoming events.

This service NEVER calls the LINE Messaging (Reply) API. No client
capable of sending a message is imported anywhere in this module -
that is a structural guarantee, not just a runtime check.
"""
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.background import BackgroundTasks
from fastapi.responses import PlainTextResponse
from linebot.v3.webhook import SignatureValidator

from . import config
from .event_row import event_to_row
from .excel_store import ExcelStore

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("spy_linebot")

if not config.LINE_CHANNEL_SECRET:
    raise RuntimeError(
        "LINE_CHANNEL_SECRET is not set. Copy .env.example to .env and fill it in."
    )

validator = SignatureValidator(config.LINE_CHANNEL_SECRET)
store = ExcelStore(Path(config.LOG_FILE_PATH))

app = FastAPI(title="spy_linebot", description="LINE webhook listener (no-reply logger)")


def _log_events(events: list, received_at: datetime) -> None:
    rows = []
    for event in events:
        try:
            rows.append(event_to_row(event, received_at))
        except Exception:
            # A single malformed event must never take down logging for
            # the rest of the batch.
            logger.exception("Failed to build log row for event: %s", event)

    if rows:
        # One lock/load/save cycle for the whole batch, not one per row.
        store.append_rows(rows)
        logger.info("Logged %d event(s)", len(rows))


@app.get("/")
def health_check():
    return {"status": "ok", "service": "spy_linebot"}


@app.post("/callback")
async def callback(
    request: Request,
    background_tasks: BackgroundTasks,
    x_line_signature: Optional[str] = Header(default=None, alias="X-Line-Signature"),
):
    body_bytes = await request.body()
    try:
        body_text = body_bytes.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="Body is not valid UTF-8")

    if not x_line_signature or not validator.validate(body_text, x_line_signature):
        raise HTTPException(status_code=400, detail="Invalid signature")

    try:
        payload = json.loads(body_text)
        if not isinstance(payload, dict):
            raise ValueError("Webhook body must be a JSON object")
        events = payload.get("events", [])
    except (json.JSONDecodeError, ValueError):
        raise HTTPException(status_code=400, detail="Invalid JSON body")

    # Logging happens after the response is sent, so LINE always gets an
    # immediate 200 and never retries due to slow file I/O.
    received_at = datetime.now()
    background_tasks.add_task(_log_events, events, received_at)

    return PlainTextResponse("OK", status_code=200)
