from datetime import datetime

from app.event_row import HEADERS, event_to_row

RECEIVED_AT = datetime(2026, 8, 21, 12, 30, 45)


def test_headers_match_spec_fields():
    assert HEADERS == [
        "Timestamp",
        "Event Type",
        "Source Type",
        "Source ID",
        "Message ID",
        "Message Type",
        "Message Content",
    ]


def test_text_message_from_user():
    event = {
        "type": "message",
        "source": {"type": "user", "userId": "U123"},
        "message": {"id": "M1", "type": "text", "text": "hello"},
    }

    row = event_to_row(event, RECEIVED_AT)

    assert row == [
        "2026-08-21 12:30:45",
        "message",
        "user",
        "U123",
        "M1",
        "text",
        "hello",
    ]


def test_sticker_message_records_package_and_sticker_id():
    event = {
        "type": "message",
        "source": {"type": "group", "groupId": "G1", "userId": "U1"},
        "message": {"id": "M2", "type": "sticker", "packageId": "11537", "stickerId": "52002734"},
    }

    row = event_to_row(event, RECEIVED_AT)

    assert row[2] == "group"
    assert row[3] == "G1"
    assert row[5] == "sticker"
    assert "11537" in row[6]
    assert "52002734" in row[6]


def test_room_source_uses_room_id():
    event = {
        "type": "message",
        "source": {"type": "room", "roomId": "R1"},
        "message": {"id": "M3", "type": "text", "text": "hi"},
    }

    row = event_to_row(event, RECEIVED_AT)

    assert row[2] == "room"
    assert row[3] == "R1"


def test_image_message_has_no_text_content_but_keeps_metadata():
    event = {
        "type": "message",
        "source": {"type": "user", "userId": "U1"},
        "message": {"id": "M4", "type": "image"},
    }

    row = event_to_row(event, RECEIVED_AT)

    assert row[4] == "M4"
    assert row[5] == "image"


def test_non_message_event_leaves_message_fields_blank():
    event = {
        "type": "follow",
        "source": {"type": "user", "userId": "U1"},
    }

    row = event_to_row(event, RECEIVED_AT)

    assert row == [
        "2026-08-21 12:30:45",
        "follow",
        "user",
        "U1",
        "",
        "",
        "",
    ]


def test_missing_source_does_not_raise():
    event = {"type": "unsend"}

    row = event_to_row(event, RECEIVED_AT)

    assert row[2] == ""
    assert row[3] == ""
