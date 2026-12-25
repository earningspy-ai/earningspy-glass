"""Chart components for marimo: controls built from the data, a fold per card, chart or table."""

import html

import pytest

pytest.importorskip("marimo")

from earningspy_glass import ChartError, Filter, sample  # noqa: E402
from earningspy_glass.ui import Chart, card, controls, controls_for, figure, grid, table  # noqa: E402


def _text(element):
    return html.unescape(getattr(element, "text", "") or "")


@pytest.fixture
def peers():
    return sample("peers")


@pytest.fixture
def calendar():
    return sample("calendar")


@pytest.fixture
def timeline():
    return sample("timeline")


def test_a_scatter_offers_the_measures_the_payload_carries(peers):
    ui = controls(Chart("s", "Value", peers, "scatter", {"x": "pe", "y": "roic"}))
    assert set(ui.value) == {"view", "x", "y", "highlight"}
    assert (ui.value["x"], ui.value["y"]) == ("pe", "roic")
    assert ui.value["view"] == "Chart"


def test_the_readers_choice_is_the_chart_drawn(peers):
    chart = Chart("s", "Value", peers, "scatter", {"x": "pe", "y": "roic"})
    values = {**controls(chart).value, "y": "gross_margin"}
    assert "Gross" in figure(chart, values).layout.title.text


def test_a_peers_table_shows_the_charts_measures_with_their_standing(peers):
    chart = Chart("s", "Value", peers, "scatter", {"x": "pe", "y": "roic"})
    rows = table(chart, controls(chart).value).data
    assert len(rows) == len(peers.payload["points"])
    assert {"Ticker", "Company", "ROIC", "ROIC · industry percentile"} <= set(rows[0])


def test_a_calendar_table_keeps_the_cards_and_the_readers_filters(calendar):
    chart = Chart("c", "Tech", calendar, "scatter", {"x": "ep_quant", "y": "roic_quant"},
                  scope=Filter.sector("Technology"))
    rows = table(chart, {**controls(chart).value, "sp500": True}).data
    assert rows and all(r["Sector"] == "Technology" for r in rows)
    assert len(rows) < len(calendar.payload["data"])


def test_a_timeline_card_draws_its_own_method(timeline):
    for kind, params in (("bars", {"measures": "EPS"}), ("compare", {"measure": "EPS"}), ("radar", {})):
        chart = Chart(kind, kind, timeline, kind, params)
        assert figure(chart, controls(chart).value).layout.title.text


def test_a_timeline_bars_card_sets_a_measure_beside_the_bars_or_keeps_the_market(timeline):
    chart = Chart("b", "EPS", timeline, "bars", {"measures": "EPS"})
    values = controls(chart).value
    assert (values["versus"], values["versus_as"]) == ("", "line")
    assert any(tr.name == "VIX 2w pre-report" for tr in figure(chart, values).data)
    drawn = figure(chart, {**values, "versus": "ROIC", "versus_as": "bars"})
    assert [(tr.type, tr.yaxis) for tr in drawn.data if tr.name == "ROIC"] == [("bar", "y2")]


def test_every_card_has_its_fold_and_draws_its_chart(peers):
    chart = Chart("s", "Value against quality", peers, "scatter", {"x": "pe", "y": "roic"})
    shown = _text(card(chart, controls(chart)))
    assert "Value against quality" in shown and "Show controls" in shown and "marimo-plotly" in shown


def test_a_card_without_data_says_why(peers):
    shown = _text(card(Chart("s", "Shift", None, "dumbbell"), None))
    assert "No data for this chart." in shown


def test_a_card_takes_its_frame_and_fonts_from_the_theme(peers):
    from earningspy_glass import EARNINGSPY, LIGHT
    chart = Chart("s", "Value against quality", peers, "scatter", {"x": "pe", "y": "roic"})
    for theme in (LIGHT, EARNINGSPY):
        shown = _text(card(chart, controls(chart), theme=theme.name))
        assert f"background:{theme.bg}" in shown and f"border:1px solid {theme.grid}" in shown
        assert f"font-family:{theme.title_font}" in shown


def test_a_card_says_whether_its_data_is_sample_or_live(peers):
    from earningspy_glass import EARNINGSPY, Peers
    sample_card = _text(card(Chart("s", "V", peers, "bar_pctile"), controls(Chart("s", "V", peers, "bar_pctile")),
                             theme="earningspy"))
    assert ">Sample</span>" in sample_card and f"background:{EARNINGSPY.chip}" in sample_card
    live = Peers({k: v for k, v in peers.payload.items() if k != "sample"})
    assert ">Live</span>" in _text(card(Chart("s", "V", live, "bar_pctile"), controls(Chart("s", "V", live, "bar_pctile"))))


def test_a_glass_error_is_one_line_not_a_crash(peers):
    chart = Chart("d", "Shift", peers, "dumbbell")             # needs the before-and-after view
    shown = _text(card(chart, controls(chart)))
    assert "This chart can't be drawn." in shown and "Traceback" not in shown


def test_one_card_per_row_the_rest_load_as_they_scroll_into_view(peers, calendar):
    cards = [Chart("a", "A", peers, "scatter", {"x": "pe", "y": "roic"}),
             [Chart("b", "B", peers, "bar", {"metric": "roic"}), Chart("c", "C", calendar, "donut")]]
    shown = _text(grid(cards, controls_for(cards)))
    assert shown.count("marimo-lazy") >= 2 and "widths" not in shown


def test_tables_have_no_download_button_unless_asked(peers):
    chart = Chart("s", "Value", peers, "scatter", {"x": "pe", "y": "roic"})
    assert table(chart, controls(chart).value)._component_args["show-download"] is False
    assert table(chart, controls(chart).value, downloads=True)._component_args["show-download"] is True


def test_an_unknown_control_is_refused(peers):
    with pytest.raises(ChartError, match="no control named 'colour'"):
        controls(Chart("s", "Value", peers, "scatter", controls=("colour",)))


# --- the gold signals and the trade sheet ---------------------------------------------------------

@pytest.fixture
def signals():
    return sample("signals")


@pytest.fixture
def sheet():
    return sample("sheet")


SIGNAL_KINDS = ("scatter", "outcome_by_action", "week_board", "picks")
SHEET_KINDS = ("picks", "scatter", "outcome_by_action")


def test_every_signals_and_sheet_control_is_built_from_the_payload(signals, sheet):
    from earningspy_glass.ui import SHEET_CONTROLS, SIGNALS_CONTROLS
    for source, table_, kinds in ((signals, SIGNALS_CONTROLS, SIGNAL_KINDS), (sheet, SHEET_CONTROLS, SHEET_KINDS)):
        for kind in kinds:
            chart = Chart(kind, kind, source, kind)
            ui = controls(chart)
            assert set(ui.value) == {"view", *table_[kind]}
            assert figure(chart, ui.value).data and table(chart, ui.value).data is not None


def test_the_axes_offer_served_predictions_and_outcomes_only(signals):
    ui = controls(Chart("s", "S", signals, "scatter"))
    assert (ui.value["x"], ui.value["y"], ui.value["color"]) == ("GOLD_CONVICTION", "CAR_30_CAL", "HOUSE_ACTION")
    assert set(ui["x"].options.values()) == {"GOLD_CONVICTION", "GOLD_IS_ABNORMAL_PROB", "SILVER_PCTL",
                                             "QUALITY_SCORE", "QUALITY_SCORE_V1"}
    assert "CAR_60_CAL" in ui["y"].options.values() and "MARKET_CAP" not in ui["y"].options.values()
    assert set(ui["color"].options.values()) == {"HOUSE_ACTION", "SHEET_ACTION", "SCORE_GENERATION", "SCORE_SOURCE"}


def test_the_choices_come_from_the_rows(signals):
    ui = controls(Chart("s", "S", signals, "scatter"))
    assert set(ui["generation"].options.values()) == {"", "V1", "V3"}
    assert set(ui["source"].options.values()) == {"", "oos", "snapshot", "live"}
    assert set(ui["action"].options.values()) == {"", "BUY", "SELL", "NO_TRADE"}
    assert set(ui["phase"].options.values()) == {"", "history", "upcoming"}
    assert "2026Q2" in ui["quarter"].options.values() and "2026-06-29" in ui["week"].options.values()
    assert "ZZOD" in ui["highlight"].options.values()
    stops = ui["market_cap"].steps
    assert stops == sorted({r["MARKET_CAP"] for r in signals.payload["data"]}) and ui.value["market_cap"] == [stops[0], stops[-1]]


def test_a_card_asks_for_its_own_starting_choices(signals):
    chart = Chart("s", "S", signals, "scatter", {"x": "SILVER_PCTL", "phase": "history", "highlight": ["ZZOD"]})
    ui = controls(chart)
    assert (ui.value["x"], ui.value["phase"], ui.value["highlight"]) == ("SILVER_PCTL", "history", "ZZOD")


def test_the_sheet_has_no_columns_it_does_not_serve(sheet):
    ui = controls(Chart("p", "P", sheet, "picks"))
    assert set(ui["action"].options.values()) == {"", "BUY", "SELL"}
    assert ui["avg_volume"]._component_args["disabled"] is True and "not served" in ui["avg_volume"].text


def test_a_control_change_redraws_and_never_fetches(signals, monkeypatch):
    from earningspy_glass import _http

    def refuse(*a, **k):
        raise AssertionError("a control fetched")
    monkeypatch.setattr(_http, "get_json", refuse)
    chart = Chart("s", "S", signals, "scatter", {"x": "SILVER_PCTL"})
    ui = controls(chart)
    before = figure(chart, ui.value)
    caps = ui["market_cap"].steps
    after = figure(chart, {**ui.value, "action": "BUY", "generation": "V3", "market_cap": [caps[0], caps[len(caps) // 2]]})
    assert "hidden by the controls" in after.layout.title.text and "hidden" not in before.layout.title.text
    assert sum(len(t.x) for t in after.data) < sum(len(t.x) for t in before.data)


def test_a_slider_at_its_full_extent_hides_nothing(signals):
    from earningspy_glass.ui import _arguments
    chart = Chart("s", "S", signals, "scatter")
    values = controls(chart).value
    assert "ranges" not in _arguments(chart, values)
    caps = controls(chart)["market_cap"].steps
    assert _arguments(chart, {**values, "market_cap": [caps[1], caps[-1]]})["ranges"] == {"MARKET_CAP": (caps[1], caps[-1])}


def test_the_sector_and_sp500_controls_narrow_the_signals(signals):
    chart = Chart("s", "S", signals, "scatter", {"x": "SILVER_PCTL"})
    rows = table(chart, {**controls(chart).value, "sector": "Technology", "sp500": True}).data
    assert rows and len(rows) < len(signals.payload["data"])
    assert {r["Ticker"] for r in rows} <= {r["TICKER"] for r in signals.payload["data"]
                                         if r["SECTOR"] == "Technology" and r["IS_S&P500"] == 1}


def test_a_signals_table_shows_why_an_outcome_is_missing_and_has_no_download(signals):
    chart = Chart("s", "S", signals, "scatter")
    shown = table(chart, controls(chart).value)
    assert shown._component_args["show-download"] is False
    rows = shown.data
    assert len(rows) == len(signals.payload["data"])
    assert {"Ticker", "Company", "Report", "Conviction", "CAR 30d", "House action", "Generation", "Source"} <= set(rows[0])
    assert {"not reported yet", "horizon not closed"} <= {r["CAR 30d"] for r in rows}
    assert 0 not in [r["CAR 30d"] for r in rows if isinstance(r["CAR 30d"], str)]


def test_the_board_table_lists_the_boards_rows(signals):
    chart = Chart("w", "W", signals, "week_board")
    assert len(table(chart, controls(chart).value).data) == sum(r["PHASE"] == "upcoming" for r in signals.payload["data"])


def test_a_signals_card_draws_with_its_fold(signals):
    chart = Chart("w", "The week", signals, "week_board")
    shown = _text(card(chart, controls(chart)))
    assert "The week" in shown and "Show controls" in shown and "marimo-plotly" in shown
