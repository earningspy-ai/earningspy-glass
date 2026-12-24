"""Charts to try before you have a key: a small set of invented companies.

It ships inside the package, so nothing here reaches the network. No company,
figure or market reading in it is real: it shows what the charts look like.
"""

import copy
import json
from functools import lru_cache
from pathlib import Path

from earningspy_glass.errors import RequestError
from earningspy_glass.themes import resolve

KINDS = ("peers", "calendar", "timeline", "signals", "sheet")
_FILE = "sample.json"
CHIP_FROM_TOP = 8    # pixels from the figure's top edge to the sample chip's: on the title's row, above the subtitle
# The gold signals and the trade sheet carry invented scores and outcomes, so they ship in a
# file of their own: sample.json carries none.
_SIGNALS_FILE = "sample_signals.json"


@lru_cache(maxsize=2)
def _data(file=_FILE):
    return json.loads(Path(__file__).with_name(file).read_text(encoding="utf-8"))


def _payload(name, file=_FILE):
    payload = copy.deepcopy(_data(file)[name])
    payload["sample"] = {"as_of": _data(file)["as_of"]}
    return payload


def sample(kind="peers"):
    """A ready-made comparison, calendar, history, signals or sheet to try the charts on. No key needed.

    The companies and figures are invented, and every chart says so in its title.

    Parameters
    ----------
    kind : {"peers", "calendar", "timeline", "signals", "sheet"}
        One company against its industry, one week of reports, one
        company across its quarters, the gold signals of half a year of
        weeks (two still to report), or the picks among them.

    Returns
    -------
    Peers, Calendar, Timeline, Signals or Sheet
        What :class:`EarningSpy` would return, so everything you try here works the
        same on live data.

    Examples
    --------
    >>> from earningspy_glass import sample
    >>> sample().plot("scatter", x="pe", y="roic").show()
    >>> sample("calendar").plot("bar_pctile", metric="roic_quant").show()
    >>> sample("timeline").bars("EPS").show()
    >>> sample("signals").plot("scatter").show()
    >>> sample("sheet").plot("picks").show()
    """
    from earningspy_glass.client import Calendar, Peers, Sheet, Signals, Timeline

    if kind not in KINDS:
        raise RequestError(f"there is a sample of {', '.join(KINDS)}; got {kind!r}")
    if kind == "peers":
        return Peers(_payload("peers"))
    if kind == "calendar":
        return Calendar(_payload("calendar"))
    if kind == "signals":
        return Signals(_payload("signals", _SIGNALS_FILE))
    if kind == "sheet":
        return Sheet(_payload("sheet", _SIGNALS_FILE))
    return Timeline(_payload("timeline_pre"), _fetch_other=lambda: _payload("timeline_post"))


def mark(fig, payload, theme="light"):
    """Say that a chart shows sample data: a chip at the top right where the theme has one,
    else a note in the title. Any other chart is untouched."""
    about = payload.get("sample")
    if not about:
        return fig
    note = "SAMPLE DATA, invented companies"
    chip = resolve(theme).chip
    if chip:
        # On the title's row, at the right: a title is short, where a subtitle can run the whole
        # width; and up there it stays clear of the top-right logo's place below it.
        height = fig.layout.height or 620
        top = fig.layout.margin.t or 0
        plot_height = max(height - top - (fig.layout.margin.b or 0), 1)
        fig.add_annotation(text=f"<b>{note}</b>", xref="paper", yref="paper", x=1,
                           y=1 + (top - CHIP_FROM_TOP) / plot_height, xanchor="right", yanchor="top",
                           showarrow=False, bgcolor=chip, borderpad=4, font=dict(size=11, color=resolve(theme).ink))
        return fig
    head, line, rest = (fig.layout.title.text or "").partition("<br>")
    fig.update_layout(title_text=f"{head} · {note}{line}{rest}" if head else note)
    return fig
