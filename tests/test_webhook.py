import base64
import hashlib
import hmac
import json
import os
import tempfile
from pathlib import Path

CHANNEL_SECRET = "test-channel-secret"
_tmp_dir = tempfile.mkdtemp()
os.environ["LINE_CHANNEL_SECRET"] = CHANNEL_SECRET
os.environ["LOG_FILE_PATH"] = str(Path(_tmp_dir) / "messages_log.xlsx")

from fastapi.testclient import TestClient  # noqa: E402
from openpyxl import load_workbook  # noqa: E402

from app import config  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)


def _sign(body: bytes) -> str:
    digest = hmac.new(CHANNEL_SECRET.encode("utf-8"), body, hashlib.sha256).digest()
    return base64.b64encode(digest).decode("utf-8")


def _post(payload: dict, signature: str | None = None):
    body = json.dumps(payload).encode("utf-8")
    sig = signature if signature is not None else _sign(body)
    return client.post(
        "/callback",
        content=body,
        headers={"X-Line-Signature": sig, "Content-Type": "application/json"},
    )


def _logged_rows():
    wb = load_workbook(config.LOG_FILE_PATH)
    return list(wb.active.iter_rows(min_row=2, values_only=True))


def test_valid_signature_returns_200_and_logs_text_message():
    payload = {
        "destination": "xxx",
        "events": [
            {
                "type": "message",
                "source": {"type": "user", "userId": "U1"},
                "message": {"id": "M1", "type": "text", "text": "hello"},
            }
        ],
    }

    resp = _post(payload)

    assert resp.status_code == 200
    assert any(r[4] == "M1" and r[6] == "hello" for r in _logged_rows())


def test_invalid_signature_returns_400_and_does_not_log():
    payload = {
        "events": [
            {
                "type": "message",
                "source": {"type": "user", "userId": "U2"},
                "message": {"id": "BAD", "type": "text", "text": "nope"},
            }
        ]
    }

    resp = _post(payload, signature="not-a-real-signature")

    assert resp.status_code == 400
    assert not any(r[4] == "BAD" for r in _logged_rows())


def test_missing_signature_header_returns_400():
    body = json.dumps({"events": []}).encode("utf-8")

    resp = client.post("/callback", content=body, headers={"Content-Type": "application/json"})

    assert resp.status_code == 400


def test_malformed_event_in_batch_does_not_break_other_events_or_response():
    payload = {
        "events": [
            {"type": "message", "source": None, "message": None},  # malformed on purpose
            {
                "type": "message",
                "source": {"type": "user", "userId": "U3"},
                "message": {"id": "M2", "type": "text", "text": "still logged"},
            },
        ]
    }

    resp = _post(payload)

    assert resp.status_code == 200
    assert any(r[4] == "M2" and r[6] == "still logged" for r in _logged_rows())


def test_follow_event_is_logged_without_message_fields():
    payload = {"events": [{"type": "follow", "source": {"type": "user", "userId": "U4"}}]}

    resp = _post(payload)

    assert resp.status_code == 200
    # openpyxl round-trips an empty-string cell as None, not "".
    assert any(r[1] == "follow" and r[3] == "U4" and not r[4] for r in _logged_rows())


def test_health_check():
    resp = client.get("/")
    assert resp.status_code == 200


def test_non_utf8_body_returns_400_not_500():
    # No valid signature is reachable for un-decodable bytes, so this must
    # be rejected before signature validation is even attempted.
    resp = client.post(
        "/callback",
        content=b"\xff\xfe\x00\x01not-utf8",
        headers={"X-Line-Signature": "irrelevant", "Content-Type": "application/json"},
    )
    assert resp.status_code == 400


def test_valid_signature_but_non_object_json_returns_400_not_500():
    body = b"null"
    sig = _sign(body)

    resp = client.post(
        "/callback",
        content=body,
        headers={"X-Line-Signature": sig, "Content-Type": "application/json"},
    )

    assert resp.status_code == 400


def test_batch_of_events_is_written_in_a_single_append_call(monkeypatch):
    calls = []
    monkeypatch.setattr(
        "app.main.store.append_rows",
        lambda rows: calls.append(rows),
    )

    payload = {
        "events": [
            {"type": "follow", "source": {"type": "user", "userId": "UB1"}},
            {"type": "follow", "source": {"type": "user", "userId": "UB2"}},
            {"type": "follow", "source": {"type": "user", "userId": "UB3"}},
        ]
    }

    resp = _post(payload)

    assert resp.status_code == 200
    assert len(calls) == 1
    assert len(calls[0]) == 3


def test_never_calls_reply_api():
    # Structural guarantee: no reply-capable messaging client is ever
    # imported or invoked anywhere in the webhook handler module.
    import app.main as main_module

    source = Path(main_module.__file__).read_text(encoding="utf-8")
    assert "MessagingApi" not in source
    assert "reply_message" not in source
