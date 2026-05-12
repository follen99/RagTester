"""
In-memory log ring buffer.

Attaches a Python logging Handler to the root logger so qualsiasi
logger.info/warning/error dell'app finisce nel buffer e viene
esposto via /api/logs endpoint.

Usage:
    from .log_buffer import setup_log_buffer, get_recent_logs
    setup_log_buffer(max_entries=500)
"""
from __future__ import annotations

import collections
import logging
import threading
import time
from typing import TypedDict


class LogEntry(TypedDict):
    ts: float          # Unix timestamp
    ts_str: str        # HH:MM:SS
    level: str         # DEBUG / INFO / WARNING / ERROR
    logger: str        # logger name (last component)
    msg: str


_buffer: collections.deque[LogEntry] = collections.deque(maxlen=500)
_lock = threading.Lock()
_seq = 0  # monotonic sequence number for "since" filtering


class _BufferHandler(logging.Handler):
    """Appends formatted records to the ring buffer."""

    # Loggers whose messages are too noisy for the UI terminal
    _MUTED_PREFIXES = (
        "httpcore.",
        "httpx",
        "werkzeug",
    )

    def emit(self, record: logging.LogRecord) -> None:
        global _seq
        name = record.name
        if any(name.startswith(p) for p in self._MUTED_PREFIXES):
            return

        # Keep only the last component of the logger name for readability
        short_name = name.split(".")[-1] if "." in name else name

        ts = record.created
        ts_str = time.strftime("%H:%M:%S", time.localtime(ts)) + f".{int(record.msecs):03d}"

        try:
            msg = self.format(record)
            # Strip the prefix added by the Formatter (timestamp, level, logger)
            # since we store those separately — keep only the message part.
            msg = record.getMessage()
            if record.exc_info:
                msg += "\n" + self.formatException(record.exc_info)
        except Exception:
            msg = str(record.msg)

        entry: LogEntry = {
            "seq": _seq,
            "ts": ts,
            "ts_str": ts_str,
            "level": record.levelname,
            "logger": short_name,
            "msg": msg,
        }

        with _lock:
            _seq += 1
            entry["seq"] = _seq
            _buffer.append(entry)


def setup_log_buffer(max_entries: int = 500) -> None:
    """Call once at app startup to attach the buffer handler."""
    global _buffer
    _buffer = collections.deque(maxlen=max_entries)

    handler = _BufferHandler()
    handler.setLevel(logging.DEBUG)

    root = logging.getLogger()
    # Avoid adding twice on Flask reloader restarts
    if not any(isinstance(h, _BufferHandler) for h in root.handlers):
        root.addHandler(handler)


def get_recent_logs(since_seq: int = 0, limit: int = 200) -> list[LogEntry]:
    """Return log entries with seq > since_seq, up to `limit`."""
    with _lock:
        entries = list(_buffer)
    filtered = [e for e in entries if e.get("seq", 0) > since_seq]
    return filtered[-limit:]


def get_last_seq() -> int:
    with _lock:
        if _buffer:
            return _buffer[-1].get("seq", 0)
        return 0