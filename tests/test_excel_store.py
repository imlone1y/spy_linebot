import threading

from openpyxl import load_workbook

from app.event_row import HEADERS
from app.excel_store import ExcelStore


def test_creates_file_with_headers_when_missing(tmp_path):
    path = tmp_path / "messages_log.xlsx"
    store = ExcelStore(path)

    store.append_row(["2026-08-21 12:00:00", "message", "user", "U1", "M1", "text", "hi"])

    assert path.exists()
    wb = load_workbook(path)
    ws = wb.active
    assert [c.value for c in ws[1]] == HEADERS
    assert [c.value for c in ws[2]] == ["2026-08-21 12:00:00", "message", "user", "U1", "M1", "text", "hi"]


def test_appends_without_overwriting_existing_rows(tmp_path):
    path = tmp_path / "messages_log.xlsx"
    store = ExcelStore(path)

    store.append_row(["t1", "message", "user", "U1", "M1", "text", "first"])
    store.append_row(["t2", "message", "user", "U1", "M2", "text", "second"])

    wb = load_workbook(path)
    ws = wb.active
    assert ws.max_row == 3  # header + 2 rows
    assert ws[2][6].value == "first"
    assert ws[3][6].value == "second"


def test_append_rows_writes_a_batch_in_one_load_save_cycle(tmp_path):
    path = tmp_path / "messages_log.xlsx"
    store = ExcelStore(path)

    store.append_rows(
        [
            ["t1", "message", "user", "U1", "M1", "text", "first"],
            ["t2", "message", "user", "U1", "M2", "text", "second"],
        ]
    )

    wb = load_workbook(path)
    ws = wb.active
    assert ws.max_row == 3  # header + 2 rows
    assert ws[2][6].value == "first"
    assert ws[3][6].value == "second"


def test_append_rows_with_empty_list_is_a_no_op(tmp_path):
    path = tmp_path / "messages_log.xlsx"
    store = ExcelStore(path)

    store.append_rows([])

    assert not path.exists()


def test_concurrent_appends_do_not_corrupt_or_drop_rows(tmp_path):
    path = tmp_path / "messages_log.xlsx"
    store = ExcelStore(path)
    n_threads = 8

    def write(i):
        store.append_row([f"t{i}", "message", "user", "U1", f"M{i}", "text", f"msg{i}"])

    threads = [threading.Thread(target=write, args=(i,)) for i in range(n_threads)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    wb = load_workbook(path)
    ws = wb.active
    assert ws.max_row == 1 + n_threads

    logged_ids = {row[4].value for row in ws.iter_rows(min_row=2)}
    assert logged_ids == {f"M{i}" for i in range(n_threads)}
