"""The signals and trade sheet charts, read from the sample: what each draws, what it says is out
and why, and what it refuses. No network, no clock."""
import copy

import pytest

from earningspy_glass import ChartError, Filter, Sheet, Signals, sample
from earningspy_glass import signals_charts as sc


@pytest.fixture
def signals():
    return sample("signals")


@pytest.fixture
def sheet():
    return sample("sheet")


def _title(fig):
    return fig.layout.title.text


def _hover(fig):
    """Every hover on the figure, as a reader sees it (its columns are padded with non-breaking spaces)."""
    return " ".join(h for trace in fig.data for h in (trace.hovertext or ())).replace("&nbsp;", " ")


def _drawn(fig):
    return sum(len(trace.x or ()) for trace in fig.data if trace.type in ("scatter", "box") and trace.mode != "lines"
               and trace.name != "highlighted")


class TestScatter:
    def test_an_outcome_against_a_prediction_one_trace_per_house_action(self, signals):
        fig = signals.plot("scatter")
        assert "CAR 30d against Conviction" in _title(fig)
        assert [t.name.split(" · ")[0] for t in fig.data] == ["BUY", "SELL", "NO TRADE"]
        assert fig.layout.xaxis.title.text == "Conviction" and fig.layout.yaxis.title.text == "CAR 30d"
        assert fig.layout.yaxis.tickformat == ".0%"
        assert [t.marker.symbol for t in fig.data] == ["triangle-up", "triangle-down", "circle"]

    def test_no_trade_steps_back_in_the_theme_s_grey_and_an_unstated_action_is_hollow(self, signals):
        payload = copy.deepcopy(signals.payload)
        drawn = next(r for r in payload["data"] if r.get("CAR_30_CAL") is not None and r.get("GOLD_CONVICTION") is not None)
        drawn["HOUSE_ACTION"] = None
        fig = Signals(payload).plot("scatter", theme="earningspy")
        by_name = {t.name.split(" · ")[0]: t.marker for t in fig.data}
        assert by_name["NO TRADE"].color == "#91a1ab" and by_name["NO TRADE"].symbol == "circle"
        assert [m.symbol for name, m in by_name.items() if name not in ("BUY", "SELL", "NO TRADE")] == ["circle-open"]

    def test_a_column_that_is_not_an_action_draws_circles(self, signals):
        fig = signals.plot("scatter", x="SILVER_PCTL", y="CAR_30_CAL", color="SCORE_GENERATION")
        assert {t.marker.symbol for t in fig.data} == {"circle"}

    def test_the_hover_says_who_when_and_where_the_reads_come_from(self, signals):
        hover = _hover(signals.plot("scatter"))
        for words in ("<b>ZZ", "report 2026-", "Generation:", "Source:", "House action:", "Sheet action:",
                      "Conviction:", "CAR 30d:", "Sample Labs"):
            assert words in hover, words

    def test_rows_without_an_outcome_are_counted_with_their_reason_never_drawn_at_zero(self, signals):
        rows = signals.payload["data"]
        fig = signals.plot("scatter", x="SILVER_PCTL", y="CAR_60_CAL")
        upcoming = sum(r["PHASE"] == "upcoming" for r in rows)
        open_ = sum(r["PHASE"] == "history" and r["CAR_60_CAL"] is None for r in rows)
        subtitle = _title(fig).split("<br>")[1]
        assert f"{upcoming} not reported yet" in subtitle and f"{open_} horizon not closed" in subtitle
        assert _drawn(fig) == len(rows) - upcoming - open_
        assert None not in [y for t in fig.data for y in t.y]

    def test_rows_without_the_prediction_are_counted_too(self, signals):
        rows = signals.payload["data"]
        fig = signals.plot("scatter")
        missing = sum(r["CAR_30_CAL"] is not None and r["GOLD_CONVICTION"] is None for r in rows)
        assert f"{missing} without Conviction" in _title(fig)

    def test_mixed_generations_are_said_in_the_subtitle(self, signals):
        assert "mixes score generations V1 and V3" in _title(signals.plot("scatter", x="SILVER_PCTL"))
        assert "mixes" not in _title(signals.plot("scatter", x="SILVER_PCTL", generation="V3"))

    def test_colour_by_generation_or_source(self, signals):
        names = [t.name.split(" · ")[0] for t in signals.plot("scatter", x="SILVER_PCTL", color="score_generation").data]
        assert names == ["V1", "V3"]
        names = [t.name.split(" · ")[0] for t in signals.plot("scatter", x="SILVER_PCTL", color="SCORE_SOURCE").data]
        assert names == ["oos", "snapshot"]          # the live rows have no outcome yet

    def test_colour_by_the_sheet_names_the_rows_it_did_not_pick(self, signals):
        names = [t.name.split(" · ")[0] for t in signals.plot("scatter", color="SHEET_ACTION").data]
        assert names[-1] == "not on the sheet"

    def test_a_highlighted_name_is_labelled_over_the_rest(self, signals):
        fig = signals.plot("scatter", x="SILVER_PCTL", highlight="zzod")
        marked = [t for t in fig.data if t.name == "highlighted"][0]
        assert set(marked.text) == {"ZZOD"} and len(marked.x) > 1

    @pytest.mark.parametrize("kw,words", [
        ({"x": "CAR_30_CAL"}, "x='CAR_30_CAL' is not a prediction"), ({"y": "GOLD_CONVICTION"}, "is not an outcome"),
        ({"color": "SECTOR"}, "not a column to colour by"), ({"phase": "past"}, "phase must be one of"),
        ({"action": "HOLD"}, "action must be one of"), ({"ranges": {"ROIC": (0, 1)}}, "a range must be one of"),
    ])
    def test_a_column_or_control_it_does_not_take_is_refused(self, signals, kw, words):
        with pytest.raises(ChartError, match=words):
            signals.plot("scatter", **kw)

    def test_an_unknown_option_is_refused(self, signals):
        with pytest.raises(ChartError, match="no 'colour' option"):
            signals.plot("scatter", colour="HOUSE_ACTION")

    def test_nothing_left_says_why(self, signals):
        fig = signals.plot("scatter", phase="upcoming")
        assert "Nothing to plot" in _title(fig)
        assert "21 not reported yet" in fig.layout.annotations[0].text


class TestControlsOnlyHideRows:
    def test_each_control_hides_and_counts(self, signals):
        rows = signals.payload["data"]
        kept, hidden = sc.select(signals.payload, action="BUY", generation="V3", source="snapshot", quarter="2026q2")
        assert kept and len(kept) + hidden == len(rows)
        assert all(r["HOUSE_ACTION"] == "BUY" and r["SCORE_GENERATION"] == "V3" and r["SCORE_SOURCE"] == "snapshot"
                   and r["EARNINGS_DATE"][:7] in ("2026-04", "2026-05", "2026-06") for r in kept)
        assert kept == [r for r in rows if r in kept]          # in the order served

    def test_a_range_keeps_both_ends_and_hides_a_row_without_a_value(self, signals):
        payload = copy.deepcopy(signals.payload)
        payload["data"][0]["MARKET_CAP"] = None
        caps = sorted(r["MARKET_CAP"] for r in payload["data"][1:])
        kept, _ = sc.select(payload, ranges={"MARKET_CAP": (caps[10], caps[20])})
        assert len(kept) == 11 and payload["data"][0] not in kept

    def test_sector_and_sp500_reuse_the_filters(self, signals):
        kept, _ = sc.select(signals.payload, filter=Filter.sector("Technology") & Filter.sp500())
        assert kept and all(r["SECTOR"] == "Technology" and r["IS_S&P500"] == 1 for r in kept)
        assert sc.select(signals.payload, filter={"sector": "Technology"})[0] == \
            sc.select(signals.payload, filter=Filter.sector("Technology"))[0]

    def test_a_week(self, signals):
        kept, _ = sc.select(signals.payload, week="2026-05-27")
        assert {r["EARNINGS_DATE"][:10] for r in kept} <= {f"2026-05-{d}" for d in range(25, 32)}

    def test_the_payload_is_never_changed(self, signals):
        before = copy.deepcopy(signals.payload)
        for kind in sc.KINDS:
            signals.plot(kind, action="BUY")
        assert signals.payload == before


class TestOutcomeByAction:
    def test_one_box_per_action_plotly_draws_the_spread(self, signals):
        fig = signals.plot("outcome_by_action")
        assert [t.type for t in fig.data] == ["box"] * 3
        assert [t.name.split(" · ")[0] for t in fig.data] == ["BUY", "SELL", "NO TRADE"]
        assert all(t.boxpoints == "all" for t in fig.data)
        assert "CAR 30d by house action" in _title(fig) and "21 not reported yet" in _title(fig)

    def test_each_box_holds_the_served_values_only(self, signals):
        rows = signals.payload["data"]
        buy = [t for t in signals.plot("outcome_by_action", outcome="CAR_3").data if t.name.startswith("BUY")][0]
        assert sorted(buy.y) == sorted(r["CAR_3"] for r in rows if r["HOUSE_ACTION"] == "BUY" and r["CAR_3"] is not None)

    def test_split_by_generation_and_highlight(self, signals):
        fig = signals.plot("outcome_by_action", by="SCORE_GENERATION", highlight=["ZZOD"])
        assert [t.name.split(" · ")[0] for t in fig.data if t.type == "box"] == ["V1", "V3"]
        assert [t for t in fig.data if t.name == "highlighted"]

    def test_no_outcome_yet_says_why(self, signals):
        fig = signals.plot("outcome_by_action", phase="upcoming")
        assert "21 not reported yet" in fig.layout.annotations[0].text


class TestWeekBoard:
    def test_the_upcoming_names_on_their_served_rank_both_sides(self, signals):
        rows = [r for r in signals.payload["data"] if r["PHASE"] == "upcoming"]
        fig = signals.plot("week_board")
        assert "The upcoming weeks" in _title(fig)
        marks = [t for t in fig.data if t.mode == "markers" and t.hovertext]
        buy = sorted(x for t in marks if t.xaxis == "x" for x in t.x)
        assert buy == sorted(r["BUY_WEEK_RANK"] for r in rows)
        assert fig.layout.xaxis.title.text.startswith("BUY side") and fig.layout.xaxis2.title.text.startswith("SELL side")

    def test_each_week_says_how_many_names_it_held(self, signals):
        subtitle = _title(signals.plot("week_board")).split("<br>")[1]
        assert "week of 2026-06-29: 12 in the week" in subtitle and "week of 2026-07-06: 9 in the week" in subtitle
        assert "hidden by the controls" not in subtitle

    def test_a_thin_week(self, signals):
        subtitle = _title(signals.plot("week_board", week="2026-03-31")).split("<br>")[1]
        assert "week of 2026-03-30: 3 in the week" in subtitle and "3 shown" in subtitle

    def test_a_failed_hard_gate_is_marked_and_in_the_hover(self, signals):
        fig = signals.plot("week_board", week="2026-05-25")
        failed = [t for t in fig.data if t.name and "hard gate fails" in t.name]
        assert failed and all(t.marker.symbol == "x" for t in failed)
        assert "Hard gate: fails" in _hover(fig) and "Market cap:" in _hover(fig) and "VIX 2w before:" in _hover(fig)
        assert "BUY rank: 1 of 9" in _hover(fig)

    def test_each_week_opens_with_a_heading_row(self, signals):
        rows = list(signals.plot("week_board").layout.yaxis.categoryarray)[::-1]     # top to bottom
        heads = [r for r in rows if "WEEK OF" in r]
        assert len(heads) == 2 and "WEEK OF 2026-06-29 · 12 NAMES" in rows[0]
        assert "WEEK OF 2026-07-06 · 9 NAMES" in rows[13]

    def test_the_shape_repeats_the_action(self, signals):
        shapes = {t.name.split(" · ")[0]: t.marker.symbol for t in signals.plot("week_board").data
                  if t.name and "hard gate" not in t.name}
        assert shapes == {"BUY": "triangle-up", "SELL": "triangle-down", "NO TRADE": "circle"}

    def test_a_v1_week_has_no_buy_rank_and_says_so(self, signals):
        subtitle = _title(signals.plot("week_board", week="2026-01-05")).split("<br>")[1]
        n = sum(r["EARNINGS_DATE"][:10] <= "2026-01-11" and r["EARNINGS_DATE"][:10] >= "2026-01-05"
                for r in signals.payload["data"])
        assert f"{n} not ranked on the BUY side" in subtitle

    def test_controls_inside_the_board_are_counted(self, signals):
        assert "hidden by the controls" in _title(signals.plot("week_board", action="NO_TRADE"))

    def test_the_sheet_cannot_draw_a_board(self, sheet):
        with pytest.raises(ChartError, match="rank in its week"):
            sheet.plot("week_board")

    def test_nothing_upcoming_points_to_a_week(self, signals):
        payload = {**signals.payload, "data": [r for r in signals.payload["data"] if r["PHASE"] == "history"]}
        fig = Signals(payload).plot("week_board")
        assert "pass week=" in fig.layout.annotations[0].text


class TestPicks:
    def test_reported_picks_in_the_chart_the_rest_in_their_lane(self, sheet):
        rows = sheet.payload["data"]
        fig = sheet.plot("picks")
        lanes = [t for t in fig.data if t.yaxis == "y2"]
        waiting = [y for t in lanes for y in t.y]
        assert set(waiting) <= {"not reported yet", "horizon not closed"}
        assert len(waiting) == sum(r["CAR_30_CAL"] is None for r in rows)
        assert _drawn(fig) == len(rows)
        assert "40 picks" in _title(fig)

    def test_a_sheet_row_dated_after_publication_is_not_reported_yet(self, sheet):
        upcoming = [r for r in sheet.payload["data"] if r["EARNINGS_DATE"][:10] >= "2026-06-29"]
        fig = sheet.plot("picks")
        lane = [y for t in fig.data if t.yaxis == "y2" for y in t.y]
        assert lane.count("not reported yet") == len(upcoming) > 0

    def test_without_a_publication_date_the_sheet_says_horizon_not_closed(self, sheet):
        payload = {**sheet.payload, "published_at": None}
        assert sc.missing_reason(payload, payload["data"][0]) == "horizon not closed"
        assert sc.phase_of(payload, payload["data"][0]) is None

    def test_the_signals_draw_the_sheets_picks_among_them(self, signals):
        fig = signals.plot("picks", action="SELL")
        assert _drawn(fig) == sum(r["SHEET_ACTION"] == "SELL" for r in signals.payload["data"])

    def test_the_hover_carries_when_it_was_picked(self, sheet):
        assert "Picked: 2026-" in _hover(sheet.plot("picks"))

    def test_without_a_pick_column(self, signals):
        payload = {**signals.payload, "data": [{k: v for k, v in r.items() if k != "SHEET_ACTION"}
                                              for r in signals.payload["data"]]}
        with pytest.raises(ChartError, match="TRADE_ACTION"):
            Signals(payload).plot("picks")

    def test_no_picks_left(self, sheet):
        assert "Nothing to plot" in _title(sheet.plot("picks", quarter="2025Q1"))


class TestEmptyAndUnknown:
    @pytest.mark.parametrize("kind", ["scatter", "outcome_by_action", "week_board", "picks"])
    def test_an_empty_payload_says_so(self, kind):
        assert "Nothing to plot" in _title(Signals({"data": []}).plot(kind))

    def test_an_unknown_kind(self, signals):
        with pytest.raises(ChartError, match="scatter, outcome_by_action, week_board, picks"):
            signals.plot("treemap")
        with pytest.raises(ChartError):
            sc.shown_rows(signals.payload, "treemap")


class TestWhatThePayloadSays:
    def test_warnings_repeat_the_payload(self, signals, capsys):
        notes = signals.warnings()
        codes = [n["code"] for n in notes]
        assert codes[:3] == ["published", "rows", "not_reported"] and "generations" in codes
        assert "horizon_not_closed" in codes
        assert "published 2026-06-29T10:00:00Z" in capsys.readouterr().out

    def test_describe_lists_the_columns_by_role_and_the_rules_as_served(self, signals, capsys):
        columns = signals.describe()
        out = capsys.readouterr().out
        assert "Gold signals · 298 rows · 1 page" in out and "RULES (as served)" in out
        assert ("GOLD_CONVICTION", "Conviction", "x") in columns and ("CAR_30_CAL", "CAR 30d", "y") in columns

    def test_the_sheet_shows_its_selection(self, sheet, capsys):
        sheet.describe()
        assert "Trade sheet · 40 rows" in capsys.readouterr().out

    def test_long_rules_are_cut_in_print_and_kept_whole(self, signals, capsys):
        payload = {**signals.payload, "rules": {"text": "x" * 5000}}
        Signals(payload).describe()
        assert "the payload holds it whole" in capsys.readouterr().out

    def test_repr(self, signals, sheet):
        assert repr(signals) == "<Signals · 298 rows · published 2026-06-29>"
        assert repr(Sheet({"data": [], "request": {"quarter": "2026Q3"}})) == "<Sheet 2026Q3 · 0 rows · published n.m.>"

    def test_every_chart_from_the_sample_says_so(self, signals, sheet):
        for kind in sc.KINDS:
            assert "SAMPLE DATA" in _title(signals.plot(kind))
        assert "SAMPLE DATA" in _title(sheet.plot("picks"))

    def test_service_notes_come_first(self, signals):
        payload = {**signals.payload, "warnings": [{"code": "stale", "detail": "late"}]}
        assert sc.notes(payload)[0] == {"code": "stale", "detail": "late"}

    def test_labels_for_unknown_columns_and_values(self, signals):
        assert sc.label("SOMETHING_NEW") == "Something New"
        row = {"OPTIONABLE": None, "HOUSE_HARD_GATE": None, "PREV_CLOSE": 12.5, "BUY_WEEK_RANK": 2, "BUY_WEEK_N": None}
        assert sc._show(signals.payload, row, "OPTIONABLE") == "n.m."
        assert sc._show(signals.payload, {"OPTIONABLE": 1}, "OPTIONABLE") == "yes"
        assert sc._show(signals.payload, row, "HOUSE_HARD_GATE") == "not stated"
        assert sc._show(signals.payload, row, "PREV_CLOSE") == "$12.50"
        assert sc._show(signals.payload, row, "BUY_WEEK_RANK") == "2 of n.m."
        assert sc._show(signals.payload, {"QUALITY_SCORE": 0.5}, "QUALITY_SCORE") == "0.50"
        assert sc._show(signals.payload, {}, "SILVER_VERSION") == "n.m."
