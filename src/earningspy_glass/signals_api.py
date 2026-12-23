"""Reach the EarningSpy gold signals and trade sheet, and hand back the rows as served.

Two views of the same weekly read, both on a gold key that also carries their own access:

- the **signals**: every candidate of every earnings week, one row per company and report,
  with what was read before the report, where the name stood in its week, the market around
  it, the house's pick and, once reported, what happened after;
- the **trade sheet**: the house's picks alone.

Same discipline as ``timeline_api.py``: this module asks for the rows, follows the pages and
tells a usable answer from a broken one. It knows nothing about what a row means, and it
never picks, ranks or filters a row itself: every filter here is sent to the service.
"""

import re

from earningspy_glass._http import (
    check_choice,
    clean_ticker,
    get_pages,
    resolve_api_key,
    resolve_base,
)
from earningspy_glass.errors import RequestError
from earningspy_glass.rows import _day

PHASES = ("history", "upcoming")
HOUSE_ACTIONS = ("BUY", "SELL", "NO_TRADE")
SHEET_ACTIONS = ("BUY", "SELL")
_QUARTER = re.compile(r"^\d{4}Q[1-4]$")


def _window(quarter, start, end):
    """The date filters as the service takes them: a quarter, or a start and an end."""
    if quarter is not None and (start or end):
        raise RequestError("pass quarter, or start and end — not both.")
    params = {"start": _day("start", start), "end": _day("end", end)}
    if quarter is not None:
        quarter = str(quarter).strip().upper()
        if not _QUARTER.match(quarter):
            raise RequestError(f"quarter must look like '2026Q3' — got {quarter!r}")
        params["quarter"] = quarter
    return params


def _fetch(path, params, what, *, base_url, api_key, timeout, session, limit):
    params = {k: v for k, v in {**params, "limit": limit}.items() if v is not None}
    url = f"{resolve_base(base_url)}/pre/gold/{path}"
    rows, envelope = get_pages(url, params, resolve_api_key(api_key), timeout=timeout, session=session,
                               what=what, tier="gold")
    asked = {k: v for k, v in params.items() if k != "limit"}
    return {**envelope, "data": rows, "count": len(rows), "view": path, "request": asked}


def fetch_signals(phase=None, quarter=None, start=None, end=None, ticker=None, house_action=None, *,
                  base_url=None, api_key=None, timeout=30, session=None, limit=1000):
    """Fetch the gold signals: every candidate of every earnings week, newest first.

    This is the raw call under :meth:`EarningSpy.signals`; most users go through that. It
    reads every page of the filters it is given and returns the rows as the service serves
    them, with the service's ``published_at`` and ``rules`` beside them, untouched.

    Args:
        phase: ``"history"`` (reported) or ``"upcoming"`` (still to report). Left out, both.
        quarter: the quarter of the report, e.g. ``"2026Q3"``. Not with ``start``/``end``.
        start, end: report dates, both days included, as a date or ``"YYYY-MM-DD"``.
        ticker: one company.
        house_action: only the rows the house marked ``"BUY"``, ``"SELL"`` or ``"NO_TRADE"``.
        limit: rows per page (the service's own cap applies).

    Returns:
        dict: the service's answer, every page's rows under ``"data"``, with ``"count"`` (rows),
        ``"pages"`` (pages read) and ``"request"`` (the filters sent).

    Raises:
        RequestError: a filter the service does not take, before any request is made.
        TierError: the key is not gold, or does not have the signals access.
        ServiceError: the signals are not published yet, or the service could not answer.

    Examples:
        >>> fetch_signals(phase="upcoming")["data"]
        >>> fetch_signals(quarter="2026Q3", house_action="BUY")["count"]
    """
    if phase is not None:
        check_choice("phase", phase, PHASES)
    if house_action is not None:
        check_choice("house_action", house_action, HOUSE_ACTIONS)
    params = {"phase": phase, "house_action": house_action, **_window(quarter, start, end),
              "ticker": clean_ticker(ticker) if ticker else None}
    return _fetch("signals", params, "the gold signals", base_url=base_url, api_key=api_key,
                  timeout=timeout, session=session, limit=limit)


def fetch_sheet(quarter=None, start=None, end=None, action=None, ticker=None, *,
                base_url=None, api_key=None, timeout=30, session=None, limit=1000):
    """Fetch the trade sheet: the house's picks, newest first.

    This is the raw call under :meth:`EarningSpy.sheet`; most users go through that. It reads
    every page of the filters it is given and returns the picks as the service serves them,
    with the service's ``published_at`` and ``selection`` beside them, untouched.

    Args:
        quarter: the quarter of the report, e.g. ``"2026Q3"``. Not with ``start``/``end``.
        start, end: report dates, both days included, as a date or ``"YYYY-MM-DD"``.
        action: only the ``"BUY"`` or the ``"SELL"`` picks.
        ticker: one company.
        limit: rows per page (the service's own cap applies).

    Returns:
        dict: the service's answer, every page's rows under ``"data"``, with ``"count"`` (rows),
        ``"pages"`` (pages read) and ``"request"`` (the filters sent).

    Raises:
        RequestError: a filter the service does not take, before any request is made.
        TierError: the key is not gold, or does not have the trade sheet access.
        ServiceError: the sheet is not published yet, or the service could not answer.

    Examples:
        >>> fetch_sheet()["data"]
        >>> fetch_sheet(quarter="2026Q3", action="SELL")["count"]
    """
    if action is not None:
        check_choice("action", action, SHEET_ACTIONS)
    params = {"action": action, **_window(quarter, start, end),
              "ticker": clean_ticker(ticker) if ticker else None}
    return _fetch("sheet", params, "the trade sheet", base_url=base_url, api_key=api_key,
                  timeout=timeout, session=session, limit=limit)
