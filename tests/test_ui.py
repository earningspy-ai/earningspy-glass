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


def test_every_card_has_its_fold_and_draws_its_chart(peers):
    chart = Chart("s", "Value against quality", peers, "scatter", {"x": "pe", "y": "roic"})
    shown = _text(card(chart, controls(chart)))
    assert "Value against quality" in shown and "Show controls" in shown and "marimo-plotly" in shown


def test_a_card_without_data_says_why(peers):
    shown = _text(card(Chart("s", "Shift", None, "dumbbell"), None))
    assert "No data for this chart." in shown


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
