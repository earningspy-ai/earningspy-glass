"""Chart components for marimo: a dashboard is a list of cards, and every card can be explored.

Install with ``pip install "earningspy-glass[marimo]"``. A notebook says which charts it shows
and in what order (a :class:`Chart` per card); this module draws each one with its controls,
built from the data in hand, under a "Show controls" fold, with a Chart | Table switch::

    import marimo as mo
    from earningspy_glass import EarningSpy
    from earningspy_glass.ui import Chart, controls_for, grid

    peers = EarningSpy().peers("AMBA", tier="silver")
    cards = [Chart("value", "Value against quality", peers, "scatter", {"x": "pe", "y": "roic"}),
             Chart("grades", "Report card", peers, "grade_card")]
    ui = controls_for(cards)          # in its own cell: a change redraws, never fetches
    grid(cards, ui)                   # in the next cell

Change how a chart kind is controlled here and every chart of that kind changes, in every
notebook. Importing ``earningspy_glass`` never imports this module or marimo.
"""

import inspect
from dataclasses import dataclass, field, replace

import marimo as mo

from earningspy_glass import signals_charts as _signals
from earningspy_glass.calendar_charts import calendar_metrics
from earningspy_glass.client import Calendar, Peers, Sheet, Signals, Timeline
from earningspy_glass.errors import ChartError, EarningSpyError
from earningspy_glass.filters import Filter, earnings_week
from earningspy_glass.graph_client import available_metrics
from earningspy_glass.themes import resolve
from earningspy_glass.timeline_charts import _family as _scale

# The controls each chart kind offers, by what it draws from. A control named here is built from
# the payload; anything else a Chart passes stays fixed.
PEERS_CONTROLS = {
    "scatter": ("x", "y", "highlight"),
    "bar": ("metric", "top"),
    "bar_signed": ("metrics",),
    "bar_pctile": ("tickers", "metrics"),
    "radar": ("tickers", "metrics"),
    "donut": ("mode",),
    "treemap": ("color",),
    "grade_card": ("metrics",),
    "dumbbell": ("metrics",),
    "shift_scatter": ("metric",),
}
CALENDAR_CONTROLS = {
    "scatter": ("x", "y", "highlight", "sector", "sp500"),
    "bar_pctile": ("metric", "top", "sector", "sp500"),
    "change_scatter": ("metric", "sector", "sp500"),
    "bar_signed": ("metric", "top", "sector", "sp500"),
    "treemap": ("color", "sector", "sp500"),
    "donut": ("mode", "sector", "sp500"),
    "radar": ("tickers", "metrics", "sector", "sp500"),
}
TIMELINE_CONTROLS = {
    "bars": ("measures", "versus", "versus_as", "last"),
    "compare": ("measure", "last"),
    "radar": ("metrics", "quarters"),
}
# The range controls hide the rows outside them; a slider left at its full extent hides nothing.
_RANGE_CONTROLS = {"market_cap": "MARKET_CAP", "avg_volume": "AVG_VOLUME", "prev_close": "PREV_CLOSE",
                   "vix_pre_2w": "VIX_PRE_2W"}
_ROWS = ("sector", "sp500", "quarter", "week", "highlight", *_RANGE_CONTROLS)
SIGNALS_CONTROLS = {
    "scatter": ("x", "y", "color", "phase", "action", "generation", "source", *_ROWS),
    "outcome_by_action": ("outcome", "by", "phase", "action", "generation", "source", *_ROWS),
    "week_board": ("week", "action", "generation", "source", "sector", "sp500", "highlight", *_RANGE_CONTROLS),
    "picks": ("outcome", "phase", "action", *_ROWS),
}
SHEET_CONTROLS = {
    "picks": ("outcome", "phase", "action", *_ROWS),
    "scatter": ("x", "y", "color", "phase", "action", *_ROWS),
    "outcome_by_action": ("outcome", "by", "phase", "action", *_ROWS),
}
# A choice whose empty value means "all": the chart's argument is then left out.
_CHOICES = ("phase", "action", "generation", "source", "quarter", "week", "highlight", "versus")
_DONUT_MODES = {Peers: ["market_cap", "profitability"], Calendar: ["sector", "industry", "MARKET_CAP"]}
_LABELS = {"x": "X", "y": "Y", "metric": "Measure", "metrics": "Measures", "measure": "Measure",
           "measures": "Measures", "tickers": "Companies", "top": "How many", "mode": "Split by",
           "color": "Colour", "highlight": "Highlight", "sector": "Sector", "sp500": "S&P 500 only",
           "last": "Quarters", "quarters": "Quarters", "outcome": "Outcome", "by": "Split by", "phase": "Phase",
           "action": "Action", "generation": "Generation", "source": "Source", "quarter": "Quarter", "week": "Week",
           "market_cap": "Market cap", "avg_volume": "Avg volume", "prev_close": "Previous close",
           "vix_pre_2w": "VIX 2w before", "versus": "Beside the bars", "versus_as": "Drawn as"}
_ALL_SECTORS = "All sectors"


@dataclass(eq=False)
class Chart:
    """One card: a title, the object it draws from, the Glass chart kind and its arguments.

    Args:
        key: a name for the card, unique in the dashboard.
        title: the card's title.
        source: the fetched ``Peers``, ``Calendar``, ``Timeline``, ``Signals`` or ``Sheet``; None when it
            could not be fetched, with ``notice`` saying why.
        kind: the chart kind (``"scatter"``, ``"bars"``, ...).
        params: the chart's arguments, as for ``plot()`` or the timeline's own method.
        note: a line under the chart.
        controls: overrides the kind's controls; an empty tuple shows none.
        scope: a ``Filter`` always applied (a calendar's window), under any the reader picks.
        notice: what the card shows when ``source`` is None.
    """

    key: str
    title: str
    source: object
    kind: str
    params: dict = field(default_factory=dict)
    note: str = None
    controls: tuple = None
    scope: object = None
    notice: object = None


def notice(headline: str, error: Exception = None, kind: str = "warn"):
    """A one-line message for a card or a dashboard: the headline, Glass's own reason, and the
    request id to quote to support."""
    lines = [f"**{headline}**"]
    if error is not None and str(error):
        lines.append(str(error))
    request_id = getattr(error, "request_id", None)
    if request_id:
        lines.append(f"<small>Request id: {request_id}</small>")
    return mo.callout(mo.md("\n\n".join(lines)), kind=kind)


def draw(make):
    """What ``make()`` returns, as marimo shows it: a figure as marimo's own plotly element (it
    renders inside layouts), a table as is, a Glass error as a one-line notice."""
    try:
        shown = make()
    except EarningSpyError as error:
        return notice("This chart can't be drawn.", error)
    return mo.ui.plotly(shown) if hasattr(shown, "to_plotly_json") else shown


# --- what the payload offers --------------------------------------------------------------------

def _family(source):
    return next((cls for cls in (Peers, Calendar, Timeline, Signals, Sheet) if isinstance(source, cls)), None)


def _control_names(chart):
    if chart.controls is not None:
        return tuple(chart.controls)
    table = {Peers: PEERS_CONTROLS, Calendar: CALENDAR_CONTROLS, Timeline: TIMELINE_CONTROLS,
             Signals: SIGNALS_CONTROLS, Sheet: SHEET_CONTROLS}
    return table.get(_family(chart.source), {}).get(chart.kind, ())


def _measures(source, percentiles_only=False):
    """{label: key} of what the source can chart, from its own metrics table."""
    family = _family(source)
    if family is Peers:
        rows = [(r[0], r[1]) for r in available_metrics(source.payload)]
    elif family is Calendar:
        rows = [(r[0], r[1]) for r in calendar_metrics(source.payload)]
    else:
        rows = [(k, m.get("label", k)) for k, m in (source.payload.get("metrics") or {}).items()]
        if percentiles_only:
            rows = [r for r in rows if r[0].upper().endswith("_QUANT")]
    options, seen = {}, set()
    for key, label in rows:
        name = label if label not in seen else f"{label} ({key})"
        seen.add(name)
        options[name] = key
    return options


def _companies(source):
    """{ticker: ticker} of the companies in the source, the largest first."""
    if _family(source) is Peers:
        points = sorted(source.payload.get("points") or [],
                        key=lambda p: -((p.get("values") or {}).get("market_cap") or 0))
        tickers = [p["ticker"] for p in points if p.get("ticker")]
    else:
        rows = sorted(source.payload.get("data") or [], key=lambda r: -(r.get("MARKET_CAP") or 0))
        tickers = [r["TICKER"] for r in rows if r.get("TICKER")]
    return {t: t for t in tickers}


def _pick(options, wanted):
    """The option label whose key matches ``wanted`` (case aside), or None."""
    if wanted is None:
        return None
    return next((label for label, key in options.items() if str(key).lower() == str(wanted).lower()), None)


def _served_values(payload, column):
    """The values of a column the rows carry, in their order of first appearance."""
    return list(dict.fromkeys(r.get(column) for r in payload.get("data") or [] if r.get(column) is not None))


def _extent(payload, column):
    """The served values of a column, smallest first: the stops of its range slider."""
    return sorted({r[column] for r in payload.get("data") or []
                   if isinstance(r.get(column), (int, float)) and not isinstance(r.get(column), bool)})


def _ends(stops):
    return [stops[0], stops[-1]] if stops else []


def _choice(options, current, label):
    """A dropdown whose first option means "all"; a value the card asks for is kept even if absent."""
    if current and current not in options.values():
        options[str(current)] = current
    return mo.ui.dropdown(options, value=_pick(options, current) or next(iter(options)), label=label)


def _signals_control(chart, name):
    """A Signals or Sheet control, built from the rows in hand. None for a control the families share."""
    payload, params, label = chart.source.payload, chart.params, _LABELS.get(name, name)
    have = _signals.served(payload)
    columns = {"x": list(_signals.PREDICTIONS), "y": _signals.OUTCOMES, "outcome": _signals.OUTCOMES,
               "color": _signals.COLOURS, "by": _signals.COLOURS}
    if name in columns:
        options = {_signals.label(c): c for c in columns[name] if c in have}
        builder = inspect.signature(_signals.plot_function(chart.kind)).parameters.get(name)
        default = params.get(name) or (builder.default if builder is not None else None) \
            or (_signals.action_column(payload) if name in ("color", "by") else None)
        return mo.ui.dropdown(options, value=_pick(options, default) or next(iter(options), None), label=label,
                              searchable=True)
    if name == "phase":
        return _choice({"Both": "", "History": "history", "Upcoming": "upcoming"}, params.get(name), label)
    if name == "action":
        values = _served_values(payload, _signals.action_column(payload))
        return _choice({"All": "", **{a.replace("_", " "): a for a in _signals.ACTIONS if a in values}},
                       params.get(name), label)
    if name in ("generation", "source"):
        values = sorted(_served_values(payload, "SCORE_GENERATION" if name == "generation" else "SCORE_SOURCE"), key=str)
        return _choice({"All": "", **{str(v): v for v in values}}, params.get(name), label)
    if name == "quarter":
        quarters = sorted({q for q in map(_signals.quarter_of, payload.get("data") or []) if q}, reverse=True)
        return _choice({"All quarters": "", **{q: q for q in quarters}}, params.get(name), label)
    if name == "week":
        mondays = sorted({str(m) for m in (earnings_week(r.get("EARNINGS_DATE")) for r in payload.get("data") or [])
                          if m}, reverse=True)
        first = "Upcoming" if chart.kind == "week_board" else "All weeks"
        return _choice({first: "", **{f"Week of {m}": m for m in mondays}}, params.get(name), label)
    if name == "highlight":
        tickers = sorted({str(r["TICKER"]) for r in payload.get("data") or [] if r.get("TICKER")})
        current = params.get(name)
        return _choice({"Nobody": "", **{t: t for t in tickers}},
                       current[0] if isinstance(current, list) and current else current, label)
    if name in _RANGE_CONTROLS:
        stops = _extent(payload, _RANGE_CONTROLS[name])
        if len(stops) < 2:
            return mo.ui.range_slider(0, 1, value=[0, 1], label=f"{label} (not served)", disabled=True)
        held = params.get(name)
        start = list(held) if held and len(held) == 2 and all(v in stops for v in held) else _ends(stops)
        return mo.ui.range_slider(steps=stops, value=start, label=label, show_value=True)
    return None


# --- controls -----------------------------------------------------------------------------------

def _same_scale(source, options, picked):
    """The measures that share a scale with the picked ones, all of them while none is picked: the
    timeline's bars refuse to group measures that do not."""
    scales = {_scale(source.payload, key) for key in picked}
    if len(scales) != 1:
        return options
    return {label: key for label, key in options.items() if _scale(source.payload, key) in scales}


_NO_VERSUS = "-"   # the bars alone: neither the market nor a measure beside them; never a measure's key


def _control(chart, name, on_pick=None):
    source, params = chart.source, chart.params
    label = _LABELS.get(name, name)
    if _family(source) in (Signals, Sheet):
        widget = _signals_control(chart, name)
        if widget is not None:
            return widget
    if name in ("x", "y", "metric", "measure", "color"):
        options = _measures(source)
        return mo.ui.dropdown(options, value=_pick(options, params.get(name)) or next(iter(options), None),
                              label=label, searchable=True)
    if name in ("metrics", "measures"):
        options = _measures(source, percentiles_only=chart.kind == "radar")
        wanted = params.get(name) or []
        wanted = [wanted] if isinstance(wanted, str) else wanted
        picked = [options[v] for v in (_pick(options, w) for w in wanted) if v]
        if on_pick is None or _family(source) is not Timeline or chart.kind != "bars":
            return mo.ui.multiselect(options, value=[_pick(options, k) for k in picked], label=label)
        # The list follows the pick: once a measure is in, only those sharing its scale are offered.
        shown = _same_scale(source, options, picked)

        def follow(now):
            if set(_same_scale(source, options, now).values()) != set(shown.values()):
                on_pick(name, now)
        return mo.ui.multiselect(shown, value=[_pick(shown, k) for k in picked], label=label, on_change=follow)
    if name == "tickers":
        options = _companies(source)
        return mo.ui.multiselect(options, value=[t for t in (params.get("tickers") or []) if t in options],
                                 label=label, max_selections=3 if chart.kind == "radar" else None)
    if name == "highlight":
        if _family(source) is Peers:
            options = {"Nobody": "", **_companies(source)}
        else:
            options = {"Nobody": "", "S&P 500": "sp500", "Newly cheap": "newly_cheap"}
        current = params.get("highlight")
        current = current[0] if isinstance(current, list) and current else current
        if isinstance(current, str) and current and current not in options.values():
            options[current] = current
        return mo.ui.dropdown(options, value=_pick(options, current) or "Nobody", label=label)
    if name == "top":
        return mo.ui.slider(5, 50, step=5, value=params.get("top") or 25, label=label)
    if name == "mode":
        modes = _DONUT_MODES.get(_family(source), [])
        return mo.ui.dropdown(modes, value=params.get("mode") if params.get("mode") in modes else modes[0],
                              label=label)
    if name == "sector":
        rows = source.payload.get("data") or []
        sectors = [_ALL_SECTORS, *sorted({r["SECTOR"] for r in rows if r.get("SECTOR")})]
        return mo.ui.dropdown(sectors, value=params.get(name) if params.get(name) in sectors else _ALL_SECTORS,
                              label=label)
    if name == "sp500":
        return mo.ui.checkbox(value=bool(params.get(name)), label=label)
    if name == "versus":                  # empty: the market regime keeps the right axis
        options = {"The market (VIX)": "", "Nothing": _NO_VERSUS, **_measures(source)}
        return mo.ui.dropdown(options, value=_pick(options, params.get(name)) or "The market (VIX)", label=label,
                              searchable=True)
    if name == "versus_as":
        options = {"Line": "line", "Bars": "bars"}
        return mo.ui.radio(options, value=_pick(options, params.get(name)) or "Line", label=label, inline=True)
    if name in ("last", "quarters"):
        return mo.ui.slider(2, 10, value=params.get(name) or (5 if name == "last" else 3), label=label)
    raise ChartError(f"no control named {name!r}; the controls are {', '.join(_LABELS)}.")


def _offers(widget, held):
    """Whether a widget can show the reader's earlier pick, read from what it offers (its options,
    its stops, its bounds), never from its value: marimo forbids reading that in the cell that built it."""
    options = getattr(widget, "options", None)
    if isinstance(options, dict):
        offered = list(options.values())
        return all(h in offered for h in held) if isinstance(held, (list, tuple)) else held in offered
    if isinstance(widget, mo.ui.range_slider):
        return isinstance(held, (list, tuple)) and len(held) == 2 and all(h in widget.steps for h in held)
    if isinstance(widget, mo.ui.checkbox):
        return isinstance(held, bool)
    if isinstance(widget, mo.ui.slider):
        return isinstance(held, (int, float)) and widget.start <= held <= widget.stop
    return False


def _seeded(chart, name, held, on_pick=None):
    """The widget for ``name`` at the reader's earlier pick, or at its default where the data no
    longer offers that pick (a sector the new rows lack, a measure this view does not serve)."""
    if not _offers(_control(chart, name), held):
        return _control(chart, name, on_pick)
    return _control(replace(chart, params={**chart.params, name: held}), name, on_pick)


def controls(chart: Chart, values: dict = None):
    """The card's widgets, as a marimo dictionary: Chart | Table, and the kind's own controls.

    Args:
        chart: the card.
        values: the card's earlier picks (``controls_for(...)[chart.key].value``): each widget starts
            at its pick instead of its default, and at its default where the data no longer offers
            that pick. None: every widget at its default.
    """
    return _controls(chart, values)


def _controls(chart, values, on_reset=None, on_pick=None):
    """:func:`controls`, with the card's «Reset» when ``on_reset`` is given, and a measures list that
    follows the pick when ``on_pick`` is (both need the notebook to rebuild the widgets)."""
    values = values or {}
    view = values.get("view") if values.get("view") in ("Chart", "Table") else "Chart"
    widgets = {"view": mo.ui.radio(["Chart", "Table"], value=view, inline=True)}
    if chart.source is not None:
        for name in _control_names(chart):
            widgets[name] = (_seeded(chart, name, values[name], on_pick) if name in values
                             else _control(chart, name, on_pick))
        if on_reset is not None:
            widgets[_RESET] = mo.ui.button(value=0, on_click=lambda presses: presses + 1, label="↺ Reset",
                                           kind="neutral", tooltip="Put this chart's controls back",
                                           on_change=lambda _: on_reset())
    return mo.ui.dictionary(widgets)


_RESET = "reset"   # the card's Reset button, among its widgets: never an argument of its chart


def _picks(values):
    """A card's picks without its Reset button's count of presses."""
    return {name: value for name, value in (values or {}).items() if name != _RESET}


def controls_for(charts: list, values: dict = None, reset=None):
    """Every card's widgets in one marimo dictionary, keyed by the card.

    Bind it to a name in its own cell and draw the cards in another: a reader's change then
    redraws the dashboard without fetching again. ``charts`` may group cards in lists.

    ``values`` (keyed by card, as ``controls_for(...).value``) starts each card where the reader
    left it. ``reset`` is the pair ``mo.state({}, allow_self_loops=True)`` returns. With it, each card
    with data has a «Reset» beside its controls that puts them back to their defaults and leaves
    every other card as the reader set it; a Reset on a card already at its defaults does nothing.
    With it too, the measures of a timeline's bars follow the pick: once one is in, the list offers
    only those that share its scale, and all of them again once none is. A marimo widget cannot
    change in place, so both build every card again, each at its ``values``::

        # cell 1: what asks for a rebuild, and the picks kept between rebuilds
        get_reset, set_reset = mo.state({}, allow_self_loops=True)
        held = {}

        # cell 2: the controls, rebuilt only when a Reset or a new scale asks for it
        ui = controls_for(cards, values=held, reset=(get_reset, set_reset))

        # cell 3: keep what the reader picked, and draw the cards
        held.update(ui.value)
        grid(cards, ui)

    Raises:
        ChartError: the state lets no cell rerun itself; the rebuild would never happen.
    """
    values = values if values is not None else {}
    cards = list(_cards(charts))
    if reset is None:
        return mo.ui.dictionary({chart.key: _controls(chart, _picks(values.get(chart.key))) for chart in cards})
    get_reset, set_reset = reset
    if getattr(get_reset, "allow_self_loops", True) is False:
        # The rebuild is asked from a widget of this cell, and marimo reruns no cell for its own asking.
        raise ChartError("controls_for needs mo.state({}, allow_self_loops=True) to rebuild the cards; "
                         "create the state that way.")
    asked = get_reset()
    # Emptied in place, without asking again: a later rebuild for another reason resets nothing.
    pressed = asked.pop(_RESET, None) if isinstance(asked, dict) else None
    # Each card's widgets at their defaults, read only when a Reset is pressed: outside this cell,
    # where marimo lets a widget's value be read.
    defaults = {chart.key: controls(chart) for chart in cards if chart.source is not None}

    def hooks(key):
        def on_reset():
            # ``values`` is the notebook's own dict, kept current by the drawing cell: the picks as
            # the reader sees them. A card already at its defaults has nothing to put back.
            picks = _picks(values.get(key))
            if picks and picks != defaults[key].value:
                set_reset({_RESET: key})

        def on_pick(name, now):
            values[key] = {**(values.get(key) or {}), name: now}     # the rebuild may come before the drawing cell
            set_reset({})
        return on_reset, on_pick

    return mo.ui.dictionary({chart.key: _controls(chart, None if chart.key == pressed else _picks(values.get(chart.key)),
                                                  *(hooks(chart.key) if chart.source is not None else ()))
                             for chart in cards})


# --- drawing ------------------------------------------------------------------------------------

def _arguments(chart, values):
    """The Glass call's arguments: the card's, then what the reader picked."""
    args = dict(chart.params)
    names = _control_names(chart)
    for name in names:
        value = values.get(name)
        if name in ("metrics", "measures", "tickers"):
            if value:
                args[name] = list(value)
        elif name == "versus" and value == _NO_VERSUS:
            args.pop(name, None)
            args["regime"] = False
        elif name in _CHOICES:
            if value:
                args[name] = value
            else:
                args.pop(name, None)
        elif name not in ("sector", "sp500", *_RANGE_CONTROLS) and value is not None:
            args[name] = value
    # A slider at its full extent, or one for a column the rows do not serve, hides nothing.
    ranges = {column: tuple(values[name]) for name, column in _RANGE_CONTROLS.items()
              if name in names and values.get(name) and len(_extent(chart.source.payload, column)) > 1
              and list(values[name]) != _ends(_extent(chart.source.payload, column))}
    if ranges:
        args["ranges"] = {**(args.get("ranges") or {}), **ranges}
    scope = chart.scope
    if values.get("sector") not in (None, _ALL_SECTORS):
        scope = Filter.sector(values["sector"]) if scope is None else scope & Filter.sector(values["sector"])
    if values.get("sp500"):
        scope = Filter.sp500() if scope is None else scope & Filter.sp500()
    if scope is not None:
        args["filter"] = scope
    return args


def figure(chart: Chart, values: dict, theme="light"):
    """The card's chart, drawn by Glass with the reader's choices.

    Raises:
        EarningSpyError: as the chart itself does (``draw`` turns it into a notice).
    """
    args = {**_arguments(chart, values), "theme": theme}
    if _family(chart.source) is Timeline:
        if chart.kind == "bars":
            return chart.source.bars(args.pop("measures"), **args)
        if chart.kind == "compare":
            return chart.source.compare(args.pop("measure"), **args)
        return chart.source.radar(**args)
    return chart.source.plot(chart.kind, **args)


def _label(payload, key):
    """A measure's own label from the payload's metrics table, as the charts print it."""
    metrics = payload.get("metrics") or {}
    meta = metrics.get(key) or next((m for k, m in metrics.items() if k.lower() == str(key).lower()), {})
    return meta.get("label") or key


def _columns(args):
    """The measures a chart uses, for its table."""
    keys = [args[n] for n in ("x", "y", "metric", "measure", "outcome", "color", "by", "size")
            if isinstance(args.get(n), str)]
    for name in ("metrics", "measures"):
        value = args.get(name)
        keys += [value] if isinstance(value, str) else list(value or [])
    return list(dict.fromkeys(keys))


def _round(value):
    return round(value, 4) if isinstance(value, float) else value


def table(chart: Chart, values: dict, downloads: bool = False):
    """The card's data as a marimo table: each company (or quarter) and the measures its chart
    uses, labelled as the chart labels them. ``downloads`` shows the table's download button."""
    args = _arguments(chart, values)
    keys = _columns(args)
    family, payload = _family(chart.source), chart.source.payload
    if family is Peers:
        rows = []
        for point in payload.get("points") or []:
            row = {"Ticker": point.get("ticker"), "Company": point.get("company")}
            standing = (point.get("percentiles") or {}).get("industry") or {}
            for key in keys or ["market_cap", "pe", "roic"]:
                name = _label(payload, key)
                row[name] = _round((point.get("values") or {}).get(key))
                row[f"{name} · industry percentile"] = _round(standing.get(key))
            rows.append(row)
    elif family in (Signals, Sheet):
        keys = keys or ["GOLD_CONVICTION", "CAR_30_CAL"]
        have = _signals.served(payload)
        about = [c for c in (_signals.action_column(payload), "SCORE_GENERATION", "SCORE_SOURCE") if c in have]
        rows = [{"Ticker": r.get("TICKER"), "Company": r.get("COMPANY"), "Report": str(r.get("EARNINGS_DATE") or "")[:10],
                 **{_signals.label(k): _round(_signals.cell(payload, r, k)) for k in dict.fromkeys([*keys, *about])
                    if k in have}}
                for r in _signals.shown_rows(payload, chart.kind, **args)]
    elif family is Calendar:
        data = payload.get("data") or []
        if args.get("filter") is not None:
            data = args["filter"].keep(data)
        columns = {k.upper(): k for row in data[:1] for k in row}
        keys = [columns.get(k.upper(), k) for k in (keys or ["ROIC_QUANT", "EP_QUANT"])]
        rows = [{"Ticker": r.get("TICKER"), "Company": r.get("COMPANY"), "Sector": r.get("SECTOR"),
                 "Report": str(r.get("EARNINGS_DATE") or "")[:10],
                 **{_label(payload, k): _round(r.get(k)) for k in keys}} for r in data]
    else:
        rows = [{"Report": str(r.get("EARNINGS_DATE") or "")[:10],
                 **{_label(payload, k): _round(r.get(k)) for k in keys or ["EPS"]}}
                for r in payload.get("data") or []]
    return mo.ui.table(rows, selection=None, page_size=10, show_download=downloads)


def _badge(chart, t):
    """"Sample" on a card drawn from invented data, "Live" on one drawn from the service."""
    if chart.source is None:
        return ""
    if (getattr(chart.source, "payload", None) or {}).get("sample"):
        look = f"background:{t.chip};color:{t.ink}" if t.chip else f"border:1px solid {t.line};color:{t.muted}"
        return f'<span class="glass-badge" style="{look};{_BADGE}">Sample</span>'
    return f'<span class="glass-badge" style="border:1px solid {t.grid};color:{t.muted};{_BADGE}">Live</span>'


_BADGE = "font-size:11px;font-weight:600;letter-spacing:.04em;padding:2px 8px;border-radius:4px;margin-left:10px"


def card(chart: Chart, ui, theme="light", downloads: bool = False):
    """A card: its title, the "Show controls" fold, then the chart (or its table) and its note.

    ``ui`` is the card's own widgets (``controls_for(...)[chart.key]``). The fold stays open
    while a reader changes the controls inside it; the card's «Reset», when it has one, closes the
    row of controls (see :func:`controls_for`). The card takes its colours and fonts from
    ``theme``, as its chart does; the page around it is the notebook's.
    """
    t = resolve(theme)
    title = mo.md(f'<div class="glass-card-title" style="font-family:{t.title_font};font-size:16px;'
                  f'font-weight:{t.title_weight};color:{t.ink}">{chart.title}{_badge(chart, t)}</div>')
    if chart.source is None:
        return _framed(mo.vstack([title, chart.notice or notice("No data for this chart.")], gap=0.25), t)
    values = ui.value
    row = mo.hstack([ui["view"], *(ui[name] for name in _control_names(chart))], justify="start", wrap=True, gap=1)
    if _RESET in values:
        row = mo.hstack([row, ui[_RESET]], justify="space-between", align="start", widths=[1, 0], gap=1)
    fold = mo.accordion({"Show controls": row})
    shown = (draw(lambda: table(chart, values, downloads)) if values["view"] == "Table"
             else draw(lambda: figure(chart, values, theme)))
    parts = [title, fold, shown]
    if chart.note:
        parts.append(mo.md(f'<div class="glass-card-note" style="font-size:12.5px;color:{t.muted}">{chart.note}</div>'))
    return _framed(mo.vstack(parts, gap=0.25), t)


def _framed(content, t):
    """The card's frame: the chart's own ground, a hairline border and rounded corners."""
    return content.style({"background": t.bg, "border": f"1px solid {t.grid}", "border-radius": "16px",
                          "padding": "16px 20px", "color": t.ink, "font-family": t.body_font})


def _cards(charts):
    """The cards in order; a list inside groups cards that read together."""
    for item in charts:
        yield from (item if isinstance(item, list) else [item])


def grid(charts: list, ui, theme="light", downloads: bool = False):
    """The dashboard: one card per row, each the full width of the page.

    The first card draws at once; each card below it loads when it scrolls into view, so a long
    dashboard stays under marimo's output limit and its top appears first. ``ui`` is
    ``controls_for(charts)``.
    """
    out = []
    for i, chart in enumerate(_cards(charts)):
        shown = card(chart, ui[chart.key], theme, downloads)
        out.append(shown if i == 0 else mo.lazy(shown, show_loading_indicator=True))
    return mo.vstack(out, gap=2.5)
