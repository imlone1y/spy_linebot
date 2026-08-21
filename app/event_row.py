"""Pure functions that turn a raw LINE webhook event dict into a log row.

Deliberately works on the raw JSON dict (not the SDK's typed/validated
models) so a single unusual or future event shape can never raise and
abort logging for the whole batch.
"""
from datetime import datetime

HEADERS = [
    "Timestamp",
    "Event Type",
    "Source Type",
    "Source ID",
    "Message ID",
    "Message Type",
    "Message Content",
]


def _source_info(source: dict | None) -> tuple[str, str]:
    source = source or {}
    source_type = source.get("type", "")
    # Group/room sources also carry the sending member's userId, so the
    # source's own declared type must decide which id is "the" source id.
    id_key = {"user": "userId", "group": "groupId", "room": "roomId"}.get(source_type)
    source_id = source.get(id_key, "") if id_key else ""
    return source_type, source_id


def _message_info(message: dict | None) -> tuple[str, str, str]:
    message = message or {}
    msg_id = message.get("id", "")
    msg_type = message.get("type", "")

    if msg_type == "text":
        content = message.get("text", "")
    elif msg_type == "sticker":
        content = f"packageId={message.get('packageId', '')}, stickerId={message.get('stickerId', '')}"
    elif msg_type == "location":
        content = (
            f"title={message.get('title', '')}, address={message.get('address', '')}, "
            f"lat={message.get('latitude', '')}, lng={message.get('longitude', '')}"
        )
    elif msg_type in ("image", "video", "audio", "file"):
        content = f"[{msg_type} message, binary content not downloaded]"
    else:
        content = ""

    return msg_id, msg_type, content


def event_to_row(event: dict, received_at: datetime) -> list[str]:
    """Build one log row for a raw LINE webhook event dict.

    ``received_at`` is the server's receive time (spec calls for the
    receive timestamp, not the event's own ``timestamp`` field).
    """
    timestamp_str = received_at.strftime("%Y-%m-%d %H:%M:%S")
    event_type = event.get("type", "unknown")
    source_type, source_id = _source_info(event.get("source"))

    msg_id, msg_type, content = "", "", ""
    if event_type == "message":
        msg_id, msg_type, content = _message_info(event.get("message"))

    return [timestamp_str, event_type, source_type, source_id, msg_id, msg_type, content]
