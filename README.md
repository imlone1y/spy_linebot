# spy_linebot

A LINE bot webhook server that only *listens* — it never calls the Reply
API. Every incoming webhook event (messages, follow/unfollow, join/leave,
etc.) is appended as a row to a local Excel log file.

## How it works

- `POST /callback` verifies the `X-Line-Signature` header against
  `LINE_CHANNEL_SECRET` (HMAC-SHA256, via `line-bot-sdk`'s
  `SignatureValidator`), then returns `200 OK` immediately.
- Logging to Excel happens in a FastAPI background task *after* the
  response is sent, so slow disk I/O never risks a LINE webhook timeout
  / retry.
- Each event is appended to `messages_log.xlsx` (path configurable via
  `LOG_FILE_PATH`), guarded by a `filelock`-based file lock so concurrent
  requests can't corrupt or drop rows.
- No LINE Messaging API client is imported anywhere in `app/main.py` —
  there is no code path that could send a reply.

## Log columns

`Timestamp | Event Type | Source Type | Source ID | Message ID | Message Type | Message Content`

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# edit .env: set LINE_CHANNEL_SECRET (and LINE_CHANNEL_ACCESS_TOKEN, unused but kept for completeness)
```

## Run locally with ngrok

```bash
# terminal 1
uvicorn app.main:app --reload --port 8000

# terminal 2
ngrok http 8000
```

Take the `https://<random>.ngrok-free.app` URL from ngrok, and in the
[LINE Developers console](https://developers.line.biz/console/) set the
channel's **Webhook URL** to `https://<random>.ngrok-free.app/callback`,
click **Verify**, and make sure **Use webhook** is enabled. Also turn off
**Auto-reply messages** / **Greeting messages** in the channel's Messaging
API settings so LINE's own auto-responses don't fire.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
mypy app
```
