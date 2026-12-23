"""The gold signals and the trade sheet: what is asked for, every page read, and each refusal's words.
No network: a fake session answers."""
import logging

import pytest

import earningspy_glass as g
from earningspy_glass import _http
from test_http import Response, Session

BASE = "https://api.earningspy.ai/v1"


def _row(day, ticker="ZZAA", **extra):
    return {"EARNINGS_DATE": f"{day}T00:00:00", "TICKER": ticker, "PHASE": "history", **extra}


def _page(rows, cursor=None, **extra):
    return Response(200, {"data": rows, "next_cursor": cursor, "count": len(rows), "filters": {}, "sort": "desc",
                          "published_at": "2026-12-06T10:00:00Z", **extra})


@pytest.fixture(autouse=True)
def _no_waiting(monkeypatch):
    slept = []
    monkeypatch.setattr(_http, "_sleep", slept.append)
    return slept


@pytest.fixture
def es():
    def make(*answers):
        session = Session(*answers)
        return g.EarningSpy(api_key="k", session=session, verbose=False), session
    return make


class TestSignals:
    def test_one_call_reads_every_page_and_says_how_many(self, es):
        client, s = es(_page([_row("2026-12-10")], cursor="c1", rules={"rules": []}),
                       _page([_row("2026-12-03", "ZZAB")], rules={"rules": []}))
        signals = client.signals()
        assert isinstance(signals, g.Signals)
        assert [r["TICKER"] for r in signals.payload["data"]] == ["ZZAA", "ZZAB"]
        assert (signals.payload["count"], signals.payload["pages"]) == (2, 2)
        assert s.calls[0]["url"] == f"{BASE}/pre/gold/signals"
        assert "cursor" not in s.calls[0]["params"] and s.calls[1]["params"]["cursor"] == "c1"

    def test_the_envelope_is_kept_as_served(self, es):
        client, _ = es(_page([_row("2026-12-10")], rules={"rules": [{"id": "house"}]}, source="signals"))
        payload = client.signals().payload
        assert payload["published_at"] == "2026-12-06T10:00:00Z"
        assert payload["rules"] == {"rules": [{"id": "house"}]} and payload["source"] == "signals"

    def test_every_filter_is_sent_to_the_service(self, es):
        client, s = es(_page([]))
        signals = client.signals(phase="upcoming", start="2026-11-02", end="2026-11-08", ticker="zzab",
                                 house_action="NO_TRADE")
        sent = s.calls[0]["params"]
        assert sent == {"phase": "upcoming", "start": "2026-11-02", "end": "2026-11-08", "ticker": "ZZAB",
                        "house_action": "NO_TRADE", "limit": 1000}
        assert signals.payload["request"] == {k: v for k, v in sent.items() if k != "limit"}

    def test_a_quarter_is_sent_as_given(self, es):
        client, s = es(_page([]))
        client.signals(quarter="2026q3")
        assert s.calls[0]["params"] == {"quarter": "2026Q3", "limit": 1000}

    def test_nothing_is_sent_that_was_not_asked(self, es):
        client, s = es(_page([]))
        client.signals()
        assert s.calls[0]["params"] == {"limit": 1000}

    def test_the_summary_line_counts_rows_and_pages(self, es, caplog):
        client, _ = es(_page([_row("2026-12-10")], cursor="c"), _page([_row("2026-12-03")]))
        with caplog.at_level(logging.INFO, logger="earningspy_glass.client"):
            client.signals()
        assert "gold signals · 2 rows · 2 pages · published 2026-12-06T10:00:00Z" in caplog.text

    @pytest.mark.parametrize("kw,words", [
        ({"phase": "past"}, "phase"), ({"house_action": "HOLD"}, "house_action"),
        ({"quarter": "2026Q5"}, "quarter"), ({"quarter": "2026Q3", "start": "2026-07-01"}, "not both"),
        ({"start": "soon"}, "start"), ({"ticker": "no way"}, "ticker"),
    ])
    def test_a_bad_filter_is_refused_before_a_request(self, es, kw, words):
        client, s = es(_page([]))
        with pytest.raises(g.RequestError, match=words):
            client.signals(**kw)
        assert s.calls == []


class TestSheet:
    def test_one_call_reads_every_page(self, es):
        client, s = es(_page([_row("2026-12-10", TRADE_ACTION="BUY")], cursor="c", selection={"note": "x"}),
                       _page([_row("2026-12-03", TRADE_ACTION="SELL")], selection={"note": "x"}))
        sheet = client.sheet(quarter="2026Q4", action="SELL", ticker="zzaa")
        assert isinstance(sheet, g.Sheet) and sheet.payload["pages"] == 2 and sheet.payload["count"] == 2
        assert s.calls[0]["url"] == f"{BASE}/pre/gold/sheet"
        assert s.calls[0]["params"] == {"quarter": "2026Q4", "action": "SELL", "ticker": "ZZAA", "limit": 1000}
        assert sheet.payload["selection"] == {"note": "x"} and sheet.payload["view"] == "sheet"

    def test_the_sheet_takes_buy_or_sell_only(self, es):
        client, s = es(_page([]))
        with pytest.raises(g.RequestError, match="action must be one of BUY, SELL"):
            client.sheet(action="NO_TRADE")
        assert s.calls == []

    def test_the_raw_call_works_on_its_own(self):
        s = Session(_page([_row("2026-12-10")]))
        payload = g.fetch_sheet(start="2026-12-01", end="2026-12-31", api_key="k", session=s)
        assert payload["data"][0]["TICKER"] == "ZZAA"
        assert s.calls[0]["params"] == {"start": "2026-12-01", "end": "2026-12-31", "limit": 1000}


class TestRefusals:
    @pytest.mark.parametrize("method,words", [("signals", "the gold signals"), ("sheet", "the trade sheet")])
    def test_a_gold_key_without_the_access_is_told_to_ask_for_it(self, es, method, words):
        body = {"error": "not enabled for this account", "code": "capability_required", "capability": "x"}
        client, s = es(Response(403, body))
        with pytest.raises(g.TierError) as exc:
            getattr(client, method)()
        text = str(exc.value)
        assert f"your key does not have access to {words}" in text
        assert "its own access on a gold plan" in text and "Ask EarningSpy for it at https://earningspy.ai" in text
        assert "make " not in text and "@" not in text and "account" not in text
        assert exc.value.status_code == 403 and len(s.calls) == 1

    def test_a_key_below_gold_is_told_its_plan(self, es):
        client, _ = es(Response(403, {"error": "tier does not include 'gold' data"}))
        with pytest.raises(g.TierError, match="the gold view needs a higher plan"):
            client.signals()

    def test_an_unknown_key(self, es):
        client, _ = es(Response(401, {"message": "Unauthorized"}))
        with pytest.raises(g.AuthError, match="your API key was not accepted"):
            client.sheet()

    def test_not_published_yet_is_said_once_and_not_retried(self, es, _no_waiting):
        client, s = es(Response(503, {"error": "the signals are not published yet", "code": "not_published"}))
        with pytest.raises(g.ServiceError) as exc:
            client.signals()
        assert str(exc.value) == "the signals are not published yet — try again later."
        assert len(s.calls) == 1 and _no_waiting == []

    def test_not_published_without_words_names_the_view(self, es):
        client, _ = es(Response(503, {"code": "not_published"}))
        with pytest.raises(g.ServiceError, match="the trade sheet is not published yet — try again later"):
            client.sheet()

    def test_a_brief_outage_is_retried(self, es, _no_waiting):
        client, s = es(Response(503, {"message": "Service Unavailable"}), _page([_row("2026-12-10")]))
        assert client.signals().payload["count"] == 1
        assert len(s.calls) == 2 and _no_waiting == [_http.BACKOFF]
