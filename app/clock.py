"""Single source of time, so tests can move it (monkeypatch `app.clock.now`)."""

from datetime import datetime, timezone

FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def now():
    return datetime.now(timezone.utc)


def iso(moment=None):
    return (moment or now()).strftime(FORMAT)


def parse(value):
    return datetime.strptime(value, FORMAT).replace(tzinfo=timezone.utc)
