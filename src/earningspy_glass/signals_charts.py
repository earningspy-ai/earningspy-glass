"""Plotly figures from the gold signals and the trade sheet.

THE ONE RULE holds here too: no finance lives in this module. A pick is the service's own
``HOUSE_ACTION``, ``SHEET_ACTION`` or the sheet's ``TRADE_ACTION``; a rank in the week is the
service's ``BUY_WEEK_RANK`` / ``SELL_WEEK_RANK`` out of its ``_N``. These builders position
marks and read labels. They never pick, rank, cut, bucket or average a row.

Four views:

  scatter            an outcome against what was read before the report, a mark per name
  outcome_by_action  how an outcome spread out for each of the house's actions
  week_board         a week's names on their rank in the week, each side, as served
  picks              the sheet's picks through time, with the outcome of each

Every view takes the same controls, which only show or hide served rows: ``filter`` (a
:class:`~earningspy_glass.Filter`), ``phase``, ``action``, ``generation``, ``source``,
``quarter`` and ``ranges``. A row with no outcome is never drawn as zero: the chart says
how many are out, and why — not reported yet, or reported with the horizon not closed.
"""

import json

import plotly.graph_objects as go
from plotly.subplots import make_subplots

from earningspy_glass.filters import Filter, earnings_week
from earningspy_glass.graph_client import (
    ChartError,
    PrintedList,
    _empty,
    _layout,
    _outcome_label,
    _rgba,
    _theme,
    _top_legend,
    check_options,
    column_rows,
    format_value,
)

# --- the served columns, by what they are for ------------------------------------------------
#
# Presentation only: a label and a format per column. Nothing here says how a value is made.

#: What was read before the report: the x of a scatter.
PREDICTIONS = {
    "GOLD_CONVICTION": "Conviction",
    "GOLD_IS_ABNORMAL_PROB": "Abnormal-move probability",
    "SILVER_PCTL": "EarningSpy Rank",
    "QUALITY_SCORE": "Quality score",
    "QUALITY_SCORE_V1": "Quality score (V1)",
}
#: What happened after the report: the y of a scatter. Returns, served as fractions.
OUTCOMES = ("CAR_3", "CAR_30_CAL", "CAR_60_CAL", "CAR_30", "CAR_60", "1+3_RET", "1+30_CAL_RET",
            "1+60_CAL_RET", "1+30_RET", "1+60_RET", "SPX_30_CAL_RET", "SPX_60_CAL_RET")
#: Where a name stood in its earnings week.
STANDING = {"WEEK_POOL_N": "Names in the week", "BUY_WEEK_RANK": "BUY rank", "BUY_WEEK_N": "BUY ranked",
            "SELL_WEEK_RANK": "SELL rank", "SELL_WEEK_N": "SELL ranked"}
#: The market around the name, and its format.
MARKET = {"MARKET_CAP": ("Market cap", "currency"), "AVG_VOLUME": ("Avg volume", "count"),
          "PREV_CLOSE": ("Previous close", "currency_per_share"), "OPTIONABLE": ("Optionable", None),
          "VIX_PRE_2W": ("VIX 2w before", "ratio"), "VIX_AT_ENTRY": ("VIX at the pick", "ratio"),
          "EARNING_VIX": ("VIX at the report", "ratio")}
#: The picks, as the service made them.
PICKS = {"HOUSE_ACTION": "House action", "HOUSE_HARD_GATE": "Hard gate", "SHEET_ACTION": "Sheet action",
         "SHEET_RULE": "Sheet rule", "TRADE_ACTION": "Pick", "CONVICTION_TIER": "Tier", "PICKED_AT": "Picked"}
#: Where a row's reads come from.
PROVENANCE = {"PHASE": "Phase", "SCORE_SOURCE": "Source", "SCORE_GENERATION": "Generation",
              "RUN_DATE": "Read on", "GOLD_IS_ABNORMAL_VERSION": "Abnormal-move version",
              "SILVER_VERSION": "Rank version"}
#: The columns a chart can colour or split by.
COLOURS = ("HOUSE_ACTION", "SHEET_ACTION", "TRADE_ACTION", "SCORE_GENERATION", "SCORE_SOURCE")
#: The columns a range control can hide rows on.
RANGES = ("MARKET_CAP", "AVG_VOLUME", "PREV_CLOSE", "VIX_PRE_2W")

ACTIONS = ("BUY", "SELL", "NO_TRADE")
PHASES = ("history", "upcoming")
NOT_REPORTED = "not reported yet"
NOT_CLOSED = "horizon not closed"
_ACTION_COLUMNS = ("HOUSE_ACTION", "SHEET_ACTION", "TRADE_ACTION")
_NONE_LABEL = {"SHEET_ACTION": "not on the sheet", "TRADE_ACTION": "no pick"}
_RULES_SHOWN = 1500            # characters of the served rules describe() prints


def label(column):
    """A column's reader-facing name."""
    for table in (PREDICTIONS, STANDING, PICKS, PROVENANCE):
        if column in table:
            return table[column]
    if column in MARKET:
        return MARKET[column][0]
    if column in OUTCOMES:
        return _outcome_label(column)
    return column.replace("_", " ").title()


# --- reading the rows ----------------------------------------------------------------------------

def _rows(payload):
    return payload.get("data") or []


def served(payload):
    """The columns the payload's rows carry, in the order first seen."""
    return list(dict.fromkeys(k for row in _rows(payload) for k in row))


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value:
        return None
    return value


def _date(row):
    return str(row.get("EARNINGS_DATE") or "")[:10]


def quarter_of(row):
    """The quarter of the row's report (\"2026Q3\"), or None."""
    day = _date(row)
    return f"{day[:4]}Q{(int(day[5:7]) - 1) // 3 + 1}" if day[:4].isdigit() and day[5:7].isdigit() else None


def action_column(payload):
    """The column that holds the pick: the house's on the signals, the pick itself on the sheet."""
    columns = served(payload)
    return next((c for c in _ACTION_COLUMNS if c in columns), "HOUSE_ACTION")


def phase_of(payload, row):
    """``"history"`` or ``"upcoming"``: the row's served ``PHASE``. The sheet serves none, so a
    pick dated on or after the sheet's publication is the one still to report; None when the
    payload says neither."""
    if row.get("PHASE") in PHASES:
        return row["PHASE"]
    published = str(payload.get("published_at") or "")[:10]
    if not published or not _date(row):
        return None
    return "upcoming" if _date(row) >= published else "history"


def missing_reason(payload, row):
    """Why a row has no outcome: it is not reported yet, or the horizon has not closed."""
    return NOT_REPORTED if phase_of(payload, row) == "upcoming" else NOT_CLOSED


def _count(value):
    return "n.m." if _number(value) is None else f"{value:,.0f}"


def _gate(value):
    if value is None:
        return "not stated"
    return "passes" if value in (True, 1, "1", "true", "True") else "fails"


def _show(payload, row, column):
    """One value as the hover prints it. A missing outcome says why; any other gap is n.m."""
    value = row.get(column)
    if column in OUTCOMES:
        return format_value(value, "percent") if _number(value) is not None else missing_reason(payload, row)
    if column == "HOUSE_HARD_GATE":
        return _gate(value)
    if column == "OPTIONABLE":
        return "n.m." if value is None else ("yes" if value in (True, 1, "1") else "no")
    if column in MARKET:
        return format_value(_number(value), MARKET[column][1])
    if column in ("BUY_WEEK_RANK", "SELL_WEEK_RANK"):
        return "not ranked" if _number(value) is None else f"{value:.0f} of {_count(row.get(column[:-4] + 'N'))}"
    if value is None:
        return "n.m."
    if isinstance(value, str):
        return value[:10] if column in ("PICKED_AT", "RUN_DATE") else value
    return format_value(value, None)


def _present(payload, columns):
    """The columns of a hover the payload serves, once each, in order. Read once per chart."""
    have = set(served(payload))
    return [c for c in dict.fromkeys(columns) if c and c in have]


def _hover(payload, row, columns):
    """Who the mark is, then ``columns`` (from :func:`_present`): the chart's own, then where the
    reads come from."""
    head = (f"<b>{row.get('TICKER')}</b> {row.get('COMPANY') or ''}<br>"
            f"{row.get('INDUSTRY') or row.get('SECTOR') or ''} · report {_date(row)}")
    cells = [f"{label(c)}: {_show(payload, row, c)}" for c in columns]
    return (f"{head}<br><span style='font-family:monospace;font-size:11px'>"
            f"{'<br>'.join(column_rows(cells, 2))}</span>")


_ABOUT = ("SCORE_GENERATION", "SCORE_SOURCE", "HOUSE_ACTION", "SHEET_ACTION", "TRADE_ACTION", "SHEET_RULE")


# --- which rows to draw --------------------------------------------------------------------------

def _check(name, value, allowed):
    if value is not None and value not in allowed:
        raise ChartError(f"{name} must be one of {', '.join(allowed)} — got {value!r}.")


def select(payload, *, filter=None, phase=None, action=None, generation=None, source=None, quarter=None,
           ranges=None, week=None):
    """The served rows a chart draws, and how many the controls hid.

    Every control only hides rows, in the order served; none adds, reorders or changes one.
    ``ranges`` is ``{column: (low, high)}``, both ends kept; a row with no value in a ranged
    column is hidden, since it cannot be said to be inside the range.

    Returns:
        tuple: (the rows kept, the number hidden).

    Raises:
        ChartError: a control outside the values it takes.
    """
    _check("phase", phase, PHASES)
    _check("action", action, ACTIONS)
    for column in ranges or {}:
        _check("a range", column, RANGES)
    if isinstance(filter, dict):
        filter = Filter.from_dict(filter)
    if week is not None:
        filter = Filter.week(week) if filter is None else filter & Filter.week(week)
    picks = action_column(payload)
    rows = _rows(payload)
    kept = []
    for row in rows:
        if filter is not None and not filter.matches(row):
            continue
        if phase is not None and phase_of(payload, row) != phase:
            continue
        if action is not None and row.get(picks) != action:
            continue
        if generation is not None and row.get("SCORE_GENERATION") != generation:
            continue
        if source is not None and row.get("SCORE_SOURCE") != source:
            continue
        if quarter is not None and quarter_of(row) != str(quarter).upper():
            continue
        if not all(_number(row.get(c)) is not None and lo <= row[c] <= hi for c, (lo, hi) in (ranges or {}).items()):
            continue
        kept.append(row)
    return kept, len(rows) - len(kept)


def _require(payload, name, column, allowed, what):
    """The column, upper-cased, when the payload serves it among ``allowed``; else a ChartError
    that lists what it does serve."""
    column = str(column or "").upper()
    choices = [c for c in allowed if c in served(payload)]
    if column not in choices:
        raise ChartError(f"{name}={column!r} is not {what} this payload serves; it serves: "
                         f"{', '.join(choices) or 'none'}. describe() lists them.")
    return column


def _members(highlight):
    if not highlight:
        return set()
    return {str(t).strip().upper() for t in ([highlight] if isinstance(highlight, str) else highlight)}


def _generations(rows):
    return sorted({str(r["SCORE_GENERATION"]) for r in rows if r.get("SCORE_GENERATION") is not None})


def _subtitle(payload, shown, hidden=0, out=None, rows=(), extra=()):
    """What is drawn, what is out and why, and whether the generations are mixed."""
    bits = [f"{shown} shown"]
    if hidden:
        bits.append(f"{hidden} hidden by the controls")
    for reason, n in (out or {}).items():
        if n:
            bits.append(f"{n} {reason}")
    bits.extend(extra)
    generations = _generations(rows)
    if len(generations) > 1:
        bits.append(f"mixes score generations {' and '.join(generations)}")
    if payload.get("published_at"):
        bits.append(f"published {str(payload['published_at'])[:10]}")
    return " · ".join(bits)


# --- colours -------------------------------------------------------------------------------------

def _categories(rows, column):
    """The values of ``column`` among ``rows``: the actions in their own order, the rest sorted, a
    missing value last."""
    found = {r.get(column) for r in rows}
    known = [a for a in ACTIONS if a in found] if column in _ACTION_COLUMNS else []
    rest = sorted((v for v in found if v is not None and v not in known), key=str)
    return known + rest + ([None] if None in found else [])


def _category_label(column, value):
    if value is None:
        return _NONE_LABEL.get(column, "not stated")
    return str(value).replace("_", " ") if column in _ACTION_COLUMNS else str(value)


def _hue(t, column, value, order):
    if value is None:
        return t["line"]
    if column in _ACTION_COLUMNS and value in ACTIONS:
        # No trade steps back: the theme's quiet grey where it has one, else the muted ink.
        return {"BUY": t["diverging"][-1][1], "SELL": t["diverging"][0][1],
                "NO_TRADE": t["weak"] or t["muted"]}[value]
    return t["donut"][order.index(value) % len(t["donut"])]


# The shape repeats the action's colour, so BUY and SELL read apart without colour.
_ACTION_SHAPE = {"BUY": "triangle-up", "SELL": "triangle-down", "NO_TRADE": "circle"}


def _shape(column, value, open_=False):
    # An action the service did not state is a hollow circle: missing, never mistaken for no trade.
    if column in _ACTION_COLUMNS and value is None:
        return "circle-open"
    shape = _ACTION_SHAPE.get(value, "circle") if column in _ACTION_COLUMNS else "circle"
    return shape + ("-open" if open_ else "")


def _mark_highlight(fig, payload, rows, members, xof, yof, columns, t, **where):
    """Draw the highlighted names over the rest, labelled with their ticker."""
    chosen = [r for r in rows if str(r.get("TICKER") or "").upper() in members]
    if not chosen:
        return
    fig.add_trace(go.Scatter(
        x=[xof(r) for r in chosen], y=[yof(r) for r in chosen], mode="markers+text", name="highlighted",
        text=[r.get("TICKER") for r in chosen], textposition="top center",
        textfont=dict(color=t["anchor"], size=11),
        marker=dict(size=14, color=t["anchor"], line=dict(width=1.5, color=t["bg"])),
        hovertext=[_hover(payload, r, columns) for r in chosen], hovertemplate="%{hovertext}<extra></extra>",
        showlegend=False), **where)


# --- scatter -------------------------------------------------------------------------------------

def scatter(payload, x="GOLD_CONVICTION", y="CAR_30_CAL", color=None, highlight=None, filter=None, phase=None,
            action=None, generation=None, source=None, quarter=None, week=None, ranges=None, theme="light",
            title=None, **_):
    """See what happened after each report against what was read before it.

    One mark per name and report. Put a prediction on ``x`` (``"GOLD_CONVICTION"``,
    ``"SILVER_PCTL"``, ``"GOLD_IS_ABNORMAL_PROB"``, ``"QUALITY_SCORE"``) and an outcome on ``y``
    (``"CAR_30_CAL"``, ``"1+30_CAL_RET"``, …), and colour the marks by the house's action
    (the default), the sheet's, the score generation or its source. A name still to report,
    or one whose horizon has not closed, has no outcome: it is not drawn, and the subtitle
    counts it with its reason.

    Examples:
        >>> signals.plot("scatter", x="SILVER_PCTL", y="CAR_60_CAL", color="SCORE_GENERATION")
        >>> signals.plot("scatter", phase="history", action="BUY", highlight="ZZAB")
    """
    t = _theme(theme)
    if not _rows(payload):
        return _empty("no rows in this payload", t, title)
    x = _require(payload, "x", x, PREDICTIONS, "a prediction")
    y = _require(payload, "y", y, OUTCOMES, "an outcome")
    color = _require(payload, "color", color or action_column(payload), COLOURS, "a column to colour by")
    rows, hidden = select(payload, filter=filter, phase=phase, action=action, generation=generation,
                          source=source, quarter=quarter, ranges=ranges, week=week)
    out, drawn = {NOT_REPORTED: 0, NOT_CLOSED: 0, f"without {label(x)}": 0}, []
    for row in rows:
        if _number(row.get(y)) is None:
            out[missing_reason(payload, row)] += 1
        elif _number(row.get(x)) is None:
            out[f"without {label(x)}"] += 1
        else:
            drawn.append(row)
    if not drawn:
        return _empty(f"no row here has both {label(x)} and {label(y)} "
                      f"({', '.join(f'{n} {k}' for k, n in out.items() if n) or 'nothing left after the controls'})",
                      t, title)
    columns = _present(payload, [x, y, *_ABOUT])
    fig = go.Figure()
    order = _categories(drawn, color)
    for value in order:
        members = [r for r in drawn if r.get(color) == value]
        fig.add_trace(go.Scatter(
            x=[r[x] for r in members], y=[r[y] for r in members], mode="markers",
            name=f"{_category_label(color, value)} · {len(members)}",
            marker=dict(size=9, symbol=_shape(color, value), color=_hue(t, color, value, order), opacity=0.78,
                        line=dict(width=0.6, color=t["bg"])),
            hovertext=[_hover(payload, r, columns) for r in members], hovertemplate="%{hovertext}<extra></extra>"))
    _mark_highlight(fig, payload, drawn, _members(highlight), lambda r: r[x], lambda r: r[y], columns, t)
    _layout(fig, t, title or f"{label(y)} against {label(x)}",
            _subtitle(payload, len(drawn), hidden, out, drawn, extra=[f"colour: {label(color)}"]))
    _top_legend(fig, t)
    fig.update_xaxes(title=label(x))
    fig.update_yaxes(title=label(y), tickformat=".0%", zeroline=True, zerolinewidth=1.4)
    return fig


# --- outcome by action ---------------------------------------------------------------------------

def outcome_by_action(payload, outcome="CAR_30_CAL", by=None, highlight=None, filter=None, phase=None,
                      action=None, generation=None, source=None, quarter=None, week=None, ranges=None,
                      theme="light", title=None, **_):
    """See how an outcome spread out for each of the house's actions.

    One box per action (``by`` splits by another column: the sheet's action, the score
    generation or its source), every reported name drawn beside it. Plotly draws the box
    from the marks shown. Names with no outcome yet are counted in the subtitle, with why.

    Examples:
        >>> signals.plot("outcome_by_action", outcome="CAR_60_CAL")
        >>> signals.plot("outcome_by_action", by="SCORE_GENERATION")
    """
    t = _theme(theme)
    if not _rows(payload):
        return _empty("no rows in this payload", t, title)
    outcome = _require(payload, "outcome", outcome, OUTCOMES, "an outcome")
    by = _require(payload, "by", by or action_column(payload), COLOURS, "a column to split by")
    rows, hidden = select(payload, filter=filter, phase=phase, action=action, generation=generation,
                          source=source, quarter=quarter, ranges=ranges, week=week)
    out, drawn = {NOT_REPORTED: 0, NOT_CLOSED: 0}, []
    for row in rows:
        if _number(row.get(outcome)) is None:
            out[missing_reason(payload, row)] += 1
        else:
            drawn.append(row)
    if not drawn:
        return _empty(f"no row here has {label(outcome)} yet "
                      f"({', '.join(f'{n} {k}' for k, n in out.items() if n) or 'nothing left after the controls'})",
                      t, title)
    columns = _present(payload, [outcome, *_ABOUT])
    fig = go.Figure()
    order = _categories(drawn, by)
    for value in order:
        members = [r for r in drawn if r.get(by) == value]
        hue = _hue(t, by, value, order)
        fig.add_trace(go.Box(
            y=[r[outcome] for r in members], name=f"{_category_label(by, value)} · {len(members)}",
            boxpoints="all", jitter=0.4, pointpos=0, marker=dict(size=6, color=hue, opacity=0.7),
            line=dict(color=hue, width=1.4), fillcolor=_rgba(hue, 0.12),
            hovertext=[_hover(payload, r, columns) for r in members], hovertemplate="%{hovertext}<extra></extra>"))
    members = _members(highlight)
    if members:
        names = {value: f"{_category_label(by, value)} · {sum(r.get(by) == value for r in drawn)}" for value in order}
        _mark_highlight(fig, payload, drawn, members, lambda r: names[r.get(by)], lambda r: r[outcome], columns, t)
    _layout(fig, t, title or f"{label(outcome)} by {label(by).lower()}",
            _subtitle(payload, len(drawn), hidden, out, drawn))
    fig.update_xaxes(title=None)
    fig.update_yaxes(title=label(outcome), tickformat=".0%", zeroline=True, zerolinewidth=1.4)
    return fig


# --- the week board ------------------------------------------------------------------------------

# A failed hard gate is an x whatever the action; a gate not stated draws the action's shape open.
_GATE_SYMBOL = {"passes": "circle", "fails": "x", "not stated": "circle-open"}


def _board_symbol(value, gate):
    return "x" if gate == "fails" else _shape("HOUSE_ACTION", value, open_=gate == "not stated")
_BOARD_COLUMNS = ("BUY_WEEK_RANK", "SELL_WEEK_RANK", "WEEK_POOL_N", "HOUSE_ACTION", "HOUSE_HARD_GATE",
                  "SHEET_ACTION", *MARKET, "SCORE_GENERATION", "SCORE_SOURCE")


def week_board(payload, week=None, highlight=None, filter=None, action=None, generation=None, source=None,
               ranges=None, theme="light", title=None, **_):
    """See where each name stands in its earnings week, on both sides, and which the house picked.

    The upcoming names (or those of ``week``, any date in it: ``week="2026-11-02"``) on their
    rank in the week, as served — one panel for the BUY side, one for the SELL side, the
    faint line running to the number ranked that week. A mark's colour is the house's
    action; an ``x`` marks a name whose hard gate fails. The hover carries the gate and the
    market around the name.

    Examples:
        >>> signals.plot("week_board")                       # the upcoming weeks
        >>> signals.plot("week_board", week="2026-11-02")    # one week, reported or not
    """
    t = _theme(theme)
    have = served(payload)
    missing = [c for c in ("BUY_WEEK_RANK", "BUY_WEEK_N", "SELL_WEEK_RANK", "SELL_WEEK_N") if c not in have]
    if _rows(payload) and missing:
        raise ChartError(f"the week board reads each name's rank in its week ({', '.join(missing)}), which "
                         f"the signals serve and this payload does not.")
    # The board's own scope (the upcoming names, or the week) is not the reader's: only what the
    # controls hide inside it is counted as hidden.
    scope = {"phase": None if week else "upcoming", "week": week}
    rows, _ = select(payload, filter=filter, action=action, generation=generation, source=source, ranges=ranges,
                     **scope)
    hidden = len(select(payload, **scope)[0]) - len(rows)
    if not rows:
        return _empty(f"no names {'in the week of ' + str(week) if week else 'still to report'} here"
                      + ("" if week else " — pass week= for a reported week"), t, title)
    fig = make_subplots(rows=1, cols=2, horizontal_spacing=0.16)
    order = _categories(rows, "HOUSE_ACTION")
    board = _present(payload, _BOARD_COLUMNS)
    legend, unranked, most = set(), {}, 0
    for col, side in enumerate(("BUY", "SELL"), start=1):
        rank, count = f"{side}_WEEK_RANK", f"{side}_WEEK_N"
        ranked = sorted((r for r in rows if _number(r.get(rank)) is not None),
                        key=lambda r: (str(earnings_week(r.get("EARNINGS_DATE"))), r[rank]))
        unranked[side] = len(rows) - len(ranked)
        most = max(most, len(ranked))
        names = [f"{r.get('TICKER')} · {_date(r)[5:]}" for r in ranked]
        spans = [v for r, name in zip(ranked, names) for v in ((1, name), (_number(r.get(count)) or r[rank], name),
                                                                (None, None))]
        fig.add_trace(go.Scatter(x=[s[0] for s in spans], y=[s[1] for s in spans], mode="lines",
                                 line=dict(color=t["grid"], width=5), hoverinfo="skip", showlegend=False),
                      row=1, col=col)
        for value in order:
            for gate in _GATE_SYMBOL:
                members = [(r, n) for r, n in zip(ranked, names)
                           if r.get("HOUSE_ACTION") == value and _gate(r.get("HOUSE_HARD_GATE")) == gate]
                if not members:
                    continue
                name = _category_label("HOUSE_ACTION", value) + ("" if gate == "passes" else f" · hard gate {gate}")
                fig.add_trace(go.Scatter(
                    x=[r[rank] for r, _ in members], y=[n for _, n in members], mode="markers", name=name,
                    legendgroup=name, showlegend=name not in legend,
                    marker=dict(size=11, symbol=_board_symbol(value, gate), color=_hue(t, "HOUSE_ACTION", value, order),
                                line=dict(width=1.6, color=_hue(t, "HOUSE_ACTION", value, order))),
                    hovertext=[_hover(payload, r, board) for r, _ in members],
                    hovertemplate="%{hovertext}<extra></extra>"), row=1, col=col)
                legend.add(name)
        chosen = [(r, n) for r, n in zip(ranked, names) if str(r.get("TICKER") or "").upper() in _members(highlight)]
        if chosen:
            fig.add_trace(go.Scatter(x=[r[rank] for r, _ in chosen], y=[n for _, n in chosen], mode="markers",
                                     marker=dict(size=19, symbol="circle-open", color=t["anchor"], line=dict(width=2.5)),
                                     hoverinfo="skip", showlegend=False), row=1, col=col)
        shown = _with_week_heads(ranked, names, t)
        fig.update_yaxes(categoryorder="array", categoryarray=shown[::-1], automargin=True,
                         tickfont=dict(size=10 if len(names) > 40 else 11), row=1, col=col)
        most = max(most, len(shown))
        fig.update_xaxes(title=f"{side} side · rank in the week (1 leads)", rangemode="tozero", row=1, col=col)
    pools = {}
    for r in rows:
        pools.setdefault(str(earnings_week(r.get("EARNINGS_DATE"))), set()).add(r.get("WEEK_POOL_N"))
    weeks = [f"week of {w}: {' / '.join(_count(n) for n in sorted(ns, key=str))} in the week"
             for w, ns in sorted(pools.items())]
    extra = weeks + [f"{n} not ranked on the {side} side" for side, n in unranked.items() if n]
    height = max(420, 170 + 17 * most)
    _layout(fig, t, title or ("The week board" if week else "The upcoming weeks"),
            _subtitle(payload, len(rows), hidden, rows=rows, extra=extra), height=height)
    _top_legend(fig, t)
    return fig


def _with_week_heads(ranked, names, t):
    """The panel's rows top to bottom, a heading row opening each earnings week: its date and size."""
    weeks = [str(earnings_week(r.get("EARNINGS_DATE"))) for r in ranked]
    rows = []
    for i, (week, name) in enumerate(zip(weeks, names)):
        if not i or weeks[i - 1] != week:
            size = weeks.count(week)
            rows.append(f"<span style='color:{t['muted']};font-size:10px'><b>WEEK OF {week} · {size} "
                        f"{'NAME' if size == 1 else 'NAMES'}</b></span>")
        rows.append(name)
    return rows


# --- picks ---------------------------------------------------------------------------------------

def _pick_column(payload):
    column = next((c for c in ("TRADE_ACTION", "SHEET_ACTION") if c in served(payload)), None)
    if column is None:
        raise ChartError("the picks chart reads the sheet's pick (TRADE_ACTION, or SHEET_ACTION on the signals), "
                         "which this payload does not serve.")
    return column


def picks(payload, outcome="CAR_30_CAL", highlight=None, filter=None, phase=None, action=None, quarter=None,
          week=None, ranges=None, theme="light", title=None, **_):
    """Follow the sheet's picks through time, with what happened after each.

    One mark per pick on its report date, at its ``outcome``, coloured by the pick. Picks with
    no outcome yet sit in the lane below the chart, by reason: not reported yet (the upcoming
    picks), or reported with the horizon not closed. None of them is drawn at zero.

    Examples:
        >>> sheet.plot("picks")
        >>> sheet.plot("picks", outcome="CAR_60_CAL", action="SELL")
    """
    t = _theme(theme)
    if not _rows(payload):
        return _empty("no picks in this payload", t, title)
    outcome = _require(payload, "outcome", outcome, OUTCOMES, "an outcome")
    column = _pick_column(payload)
    rows, hidden = select(payload, filter=filter, phase=phase, action=action, quarter=quarter, ranges=ranges, week=week)
    rows = [r for r in rows if r.get(column) in ("BUY", "SELL")]
    if not rows:
        return _empty("no picks left after the controls", t, title)
    reported = [r for r in rows if _number(r.get(outcome)) is not None]
    waiting = [r for r in rows if _number(r.get(outcome)) is None]
    columns = _present(payload, [outcome, column, "PICKED_AT", "CONVICTION_TIER", *PREDICTIONS, "SCORE_GENERATION",
                                 "SCORE_SOURCE"])
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.82, 0.18], vertical_spacing=0.05)
    order = _categories(rows, column)
    for value in order:
        hue = _hue(t, column, value, order)
        members = [r for r in reported if r.get(column) == value]
        fig.add_trace(go.Scatter(
            x=[_date(r) for r in members], y=[r[outcome] for r in members], mode="markers",
            name=f"{_category_label(column, value)} · {len(members)} reported", legendgroup=str(value),
            marker=dict(size=10, symbol=_shape(column, value), color=hue, opacity=0.85,
                        line=dict(width=0.6, color=t["bg"])),
            hovertext=[_hover(payload, r, columns) for r in members], hovertemplate="%{hovertext}<extra></extra>"),
            row=1, col=1)
        later = [r for r in waiting if r.get(column) == value]
        fig.add_trace(go.Scatter(
            x=[_date(r) for r in later], y=[missing_reason(payload, r) for r in later], mode="markers",
            name=f"{_category_label(column, value)} · {len(later)} without {label(outcome)}", legendgroup=str(value),
            marker=dict(size=10, symbol=_shape(column, value, open_=True), color=hue, line=dict(width=1.8)),
            hovertext=[_hover(payload, r, columns) for r in later], hovertemplate="%{hovertext}<extra></extra>"),
            row=2, col=1)
    _mark_highlight(fig, payload, reported, _members(highlight), _date, lambda r: r[outcome], columns, t, row=1, col=1)
    out = {NOT_REPORTED: sum(missing_reason(payload, r) == NOT_REPORTED for r in waiting),
           NOT_CLOSED: sum(missing_reason(payload, r) == NOT_CLOSED for r in waiting)}
    _layout(fig, t, title or f"The picks · {label(outcome)}",
            _subtitle(payload, len(reported), hidden, out, rows, extra=[f"{len(rows)} picks"]), height=640)
    _top_legend(fig, t)
    fig.update_yaxes(title=label(outcome), tickformat=".0%", zeroline=True, zerolinewidth=1.4, row=1, col=1)
    fig.update_yaxes(type="category", categoryorder="array", categoryarray=[NOT_CLOSED, NOT_REPORTED],
                     automargin=True, row=2, col=1)
    fig.update_xaxes(type="date", row=2, col=1)
    return fig


# --- dispatch ------------------------------------------------------------------------------------

_REGISTRY = {"scatter": scatter, "outcome_by_action": outcome_by_action, "week_board": week_board, "picks": picks}
KINDS = tuple(_REGISTRY)


def plot_function(kind):
    """The builder that draws ``kind``, e.g. to read its defaults.

    Raises:
        ChartError: an unknown kind.
    """
    builder = _REGISTRY.get(kind)
    if builder is None:
        raise ChartError(f"there is no {kind!r} signals chart — choose one of: {', '.join(KINDS)}.")
    return builder


def plot(payload, kind, **kwargs):
    """Draw one chart from the signals or the trade sheet.

    ``kind`` picks the chart; the keywords pick what it shows. ``help`` on each builder
    explains it, e.g. ``help(earningspy_glass.signals_charts.scatter)``.

    Raises:
        ChartError: an unknown kind or option, or a column the payload does not serve.
    """
    builder = plot_function(kind)
    check_options(builder, f"signals {kind}", kwargs)
    return builder(payload, **kwargs)


def shown_rows(payload, kind, filter=None, phase=None, action=None, generation=None, source=None, quarter=None,
               week=None, ranges=None, **_):
    """The rows a chart of ``kind`` reads with these controls, the ones with no outcome included:
    what its table lists.

    Raises:
        ChartError: an unknown kind, or a control outside the values it takes.
    """
    plot_function(kind)
    if kind == "week_board" and week is None:
        phase = "upcoming"
    rows, _ = select(payload, filter=filter, phase=phase, action=action, generation=generation, source=source,
                     quarter=quarter, week=week, ranges=ranges)
    if kind == "picks":
        column = _pick_column(payload)
        rows = [r for r in rows if r.get(column) in ("BUY", "SELL")]
    return rows


def cell(payload, row, column):
    """A row's value for a table: as served, or why an outcome is missing."""
    value = row.get(column)
    if column in OUTCOMES and _number(value) is None:
        return missing_reason(payload, row)
    return value


# --- what the payload says -----------------------------------------------------------------------

def notes(payload):
    """What to know before reading a chart, as the payload says it: when it was published, how
    many rows and pages, the rows with no outcome and why, and mixed score generations.

    Returns:
        list: ``{"code", "detail"}`` dicts, the service's own notes first.
    """
    found = [w for w in payload.get("warnings") or [] if isinstance(w, dict)]
    rows = _rows(payload)
    found.append({"code": "published", "detail": f"published {payload.get('published_at') or 'at no stated time'}"})
    asked = ", ".join(f"{k}={v}" for k, v in (payload.get("request") or {}).items()) or "none"
    pages = payload.get("pages")
    found.append({"code": "rows", "detail": f"{len(rows)} rows" + (f" over {pages} page{'s' * (pages != 1)}"
                                                                   if pages else "") + f" · filters: {asked}"})
    have = served(payload)
    upcoming = [r for r in rows if phase_of(payload, r) == "upcoming"]
    if upcoming:
        found.append({"code": "not_reported", "detail": f"{len(upcoming)} rows are {NOT_REPORTED}: they have no outcome."})
    for column in (c for c in OUTCOMES if c in have):
        n = sum(_number(r.get(column)) is None and phase_of(payload, r) != "upcoming" for r in rows)
        if n:
            found.append({"code": "horizon_not_closed",
                          "detail": f"{label(column)}: no value yet on {n} reported row{'s' * (n != 1)} ({NOT_CLOSED})."})
    generations = _generations(rows)
    if len(generations) > 1:
        found.append({"code": "generations", "detail": f"the rows mix score generations {', '.join(generations)}: "
                                                       f"read them apart (colour or generation= on any chart)."})
    return found


def describe(payload):
    """Print what this payload offers and return its columns as ``(column, label, role)`` rows.

    The header (rows, pages, publication), the phases, generations and sources it holds, the
    chart kinds, the columns to pass as ``x``, ``y``, ``color`` and ``ranges``, and the
    service's own ``rules`` or ``selection`` as served.
    """
    rows, have = _rows(payload), served(payload)
    name = "Trade sheet" if payload.get("view") == "sheet" else "Gold signals"
    pages = payload.get("pages")
    header = (f"{name} · {len(rows)} rows" + (f" · {pages} page{'s' * (pages != 1)}" if pages else "")
              + f" · published {payload.get('published_at') or 'n.m.'}")
    print(header)
    print("=" * max(len(header), 60))
    for column in ("PHASE", "SCORE_GENERATION", "SCORE_SOURCE", action_column(payload)):
        if column in have:
            counts = {}
            for r in rows:
                counts[r.get(column)] = counts.get(r.get(column), 0) + 1
            print(f"{label(column):<18}" + " · ".join(f"{_category_label(column, v)} {n}" for v, n in counts.items()))
    print(f"\nCHART KINDS  (.plot('<kind>', ...))\n  {', '.join(KINDS)}")
    roles = [("x — read before the report", list(PREDICTIONS)), ("y / outcome — what happened after", OUTCOMES),
             ("color / by", COLOURS), ("ranges — hide rows outside", RANGES)]
    listed = []
    for heading, columns in roles:
        present = [c for c in columns if c in have]
        if present:
            print(f"\n{heading}:")
            for c in present:
                print(f"  {c:<26}→ {label(c)}")
                listed.append((c, label(c), heading.split(" ")[0]))
    served_rules = payload.get("rules", payload.get("selection"))
    if served_rules is not None:
        text = json.dumps(served_rules, ensure_ascii=False, default=str)
        print(f"\n{'RULES' if 'rules' in payload else 'SELECTION'} (as served)\n  "
              + (text if len(text) <= _RULES_SHOWN else text[:_RULES_SHOWN] + " …  (the payload holds it whole)"))
    return PrintedList(listed, "columns")

