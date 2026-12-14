from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings

from .exceptions import DomainError


def tz():
    return ZoneInfo(settings.TIME_ZONE)


def local_dt(d, t=time(0, 0)):
    return datetime.combine(d, t, tzinfo=tz())


def parse_date(value, default=None):
    if not value:
        return default
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise DomainError("Dates must look like 2026-03-31.")


def date_range(request, default_from, default_to):
    """Returns (from_date, to_date, start_dt, end_dt); end_dt is exclusive."""
    f = parse_date(request.query_params.get("from"), default_from)
    t = parse_date(request.query_params.get("to"), default_to)
    if t < f:
        raise DomainError("The end date is before the start date.")
    return f, t, local_dt(f), local_dt(t + timedelta(days=1))
