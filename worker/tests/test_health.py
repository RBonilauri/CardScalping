from datetime import UTC, datetime, timedelta

from cardscalping.health import HealthTracker
from cardscalping.http import BlockedError, SiteError
from cardscalping.models import EventType

T = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)


def test_site_down_on_fifth_failure():
    h = HealthTracker()
    results = [h.record_failure("a", SiteError("x"), T + timedelta(minutes=i)) for i in range(6)]
    assert results[:4] == [None] * 4
    assert results[4] is not None and results[4].type is EventType.SITE_DOWN and results[4].site_id == "a"
    assert results[5] is None


def test_backoff_doubles_and_caps():
    h = HealthTracker()
    h.record_failure("a", BlockedError(429), T)
    assert h.can_run("a", T + timedelta(seconds=59)) is False
    assert h.can_run("a", T + timedelta(seconds=61)) is True
    h.record_failure("a", BlockedError(429), T)  # n=2 → 2 min
    assert h.can_run("a", T + timedelta(seconds=119)) is False
    assert h.can_run("a", T + timedelta(seconds=121)) is True
    for _ in range(4):  # n=6 → 32 min plafonné à 15
        h.record_failure("a", BlockedError(429), T)
    assert h.can_run("a", T + timedelta(minutes=14, seconds=59)) is False
    assert h.can_run("a", T + timedelta(minutes=15, seconds=1)) is True


def test_non_5xx_site_error_no_backoff():
    h = HealthTracker()
    h.record_failure("a", SiteError("listing vide"), T)
    assert h.can_run("a", T) is True
    h.record_failure("b", SiteError("erreur", status=503), T)
    assert h.can_run("b", T + timedelta(seconds=30)) is False


def test_success_resets():
    h = HealthTracker()
    for _ in range(3):
        h.record_failure("a", BlockedError(403), T)
    h.record_success("a", T + timedelta(seconds=1))
    assert h.can_run("a", T + timedelta(seconds=2)) is True
    snap = h.snapshot("a")
    assert snap["consecutive_failures"] == 0
    assert snap["last_ok"] == T + timedelta(seconds=1)
    assert "403" in snap["last_error"]


def test_backoff_long_outage_does_not_overflow():
    h = HealthTracker()
    for _ in range(100):
        h.record_failure("a", BlockedError(429), T)
    assert h.can_run("a", T + timedelta(minutes=15, seconds=1)) is True
