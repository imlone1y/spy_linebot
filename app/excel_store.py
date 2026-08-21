"""Append-only Excel log store, safe for concurrent writers.

Each append does a full lock -> load -> append -> save cycle, guarded by
an inter-process file lock (``filelock``), so concurrent writers can
never interleave and corrupt the workbook. A row can still be dropped
(and logged as an error) if the lock can't be acquired within
``lock_timeout`` - callers that log a batch should use ``append_rows``
so one lock/load/save cycle covers the whole batch instead of one per
row, keeping lock-hold time low.
"""
import logging
from pathlib import Path

from filelock import FileLock, Timeout
from openpyxl import Workbook, load_workbook

from .event_row import HEADERS

logger = logging.getLogger(__name__)

SHEET_NAME = "messages"


class ExcelStore:
    def __init__(self, path: Path | str, lock_timeout: float = 10.0):
        self.path = Path(path)
        self._lock = FileLock(str(self.path) + ".lock", timeout=lock_timeout)

    def _ensure_workbook(self) -> None:
        if self.path.exists():
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        wb = Workbook()
        ws = wb.active
        ws.title = SHEET_NAME
        ws.append(HEADERS)
        wb.save(self.path)

    def append_rows(self, rows: list[list]) -> None:
        if not rows:
            return
        try:
            with self._lock:
                self._ensure_workbook()
                wb = load_workbook(self.path)
                ws = wb[SHEET_NAME] if SHEET_NAME in wb.sheetnames else wb.active
                for row in rows:
                    ws.append(row)
                wb.save(self.path)
        except Timeout:
            logger.error(
                "Timed out waiting for file lock on %s; %d row(s) dropped", self.path, len(rows)
            )
        except Exception:
            logger.exception("Failed to append %d row(s) to %s", len(rows), self.path)

    def append_row(self, row: list) -> None:
        self.append_rows([row])
