"""Suivi de santé par site : échecs consécutifs, backoff exponentiel, alerte SITE_DOWN."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from .http import BlockedError, SiteError
from .models import Event, EventType

FAILURES_BEFORE_DOWN = 5
BACKOFF_START = timedelta(minutes=1)
BACKOFF_MAX = timedelta(minutes=15)


@dataclass
class _SiteHealth:
    consecutive_failures: int = 0
    last_ok: datetime | None = None
    last_error: str | None = None
    last_error_at: datetime | None = None
    retry_after: datetime | None = None


def _triggers_backoff(error: Exception) -> bool:
    if isinstance(error, BlockedError):
        return True
    return isinstance(error, SiteError) and error.status is not None and 500 <= error.status < 600


class HealthTracker:
    def __init__(self) -> None:
        self._sites: dict[str, _SiteHealth] = {}

    def _get(self, site_id: str) -> _SiteHealth:
        return self._sites.setdefault(site_id, _SiteHealth())

    def can_run(self, site_id: str, now: datetime) -> bool:
        h = self._get(site_id)
        return h.retry_after is None or now >= h.retry_after

    def record_success(self, site_id: str, now: datetime) -> None:
        h = self._get(site_id)
        h.consecutive_failures = 0
        h.last_ok = now
        h.retry_after = None

    def record_failure(self, site_id: str, error: Exception, now: datetime) -> Event | None:
        h = self._get(site_id)
        h.consecutive_failures += 1
        h.last_error = f"{type(error).__name__}: {error}"
        h.last_error_at = now
        n = h.consecutive_failures
        if _triggers_backoff(error):
            # Exposant borné : au-delà de quelques doublements on est de toute façon au plafond.
            h.retry_after = now + min(BACKOFF_START * 2 ** min(n - 1, 10), BACKOFF_MAX)
        else:
            h.retry_after = None
        if n == FAILURES_BEFORE_DOWN:
            return Event(
                type=EventType.SITE_DOWN,
                site_id=site_id,
                created_at=now,
                message=f"{n} échecs consécutifs — dernier : {h.last_error}",
            )
        return None

    def snapshot(self, site_id: str) -> dict:
        h = self._get(site_id)
        return {
            "last_ok": h.last_ok,
            "last_error": h.last_error,
            "last_error_at": h.last_error_at,
            "consecutive_failures": h.consecutive_failures,
        }
