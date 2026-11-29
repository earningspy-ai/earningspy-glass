"""Themes: one object every chart kind reads, checked when it is made, recorded by name."""

import pytest

from earningspy_glass import DARK, LIGHT, ChartError, Peers, Theme, recipe, sample

MINE = Theme.from_base(LIGHT, name="mine", bg="#0b0f14", panel="#111821", ink="#e6edf3",
                       title_font="Georgia, serif", body_font="Arial, sans-serif", bar_corner_radius=4,
                       donut=["#3fb950", "#58a6ff", "#d29922", "#f78166", "#bc8cff", "#39c5cf", "#ff7b72"])


def _every_chart(theme):
    """Every chart kind drawn from the sample, with ``theme``."""
    p, c, t = sample("peers"), sample("calendar"), sample("timeline")
    tickers = [r["TICKER"] for r in c.payload["data"][:3]]
    return {
        "scatter": p.plot("scatter", x="pe", y="roic", theme=theme),
        "treemap": p.plot("treemap", size="market_cap", theme=theme),
        "bar": p.plot("bar", metric="roic", theme=theme),
        "bar_signed": p.plot("bar_signed", metrics=["sortino", "starr"], theme=theme),
        "bar_pctile": p.plot("bar_pctile", theme=theme),
        "radar": p.plot("radar", theme=theme),
        "donut": p.plot("donut", mode="market_cap", theme=theme),
        "grade_card": p.plot("grade_card", theme=theme),
        "calendar scatter": c.plot("scatter", x="ep_quant", y="roic_quant", theme=theme),
        "calendar bar_pctile": c.plot("bar_pctile", metric="roic_quant", theme=theme),
        "calendar treemap": c.plot("treemap", color="roic_quant", theme=theme),
        "calendar donut": c.plot("donut", mode="sector", theme=theme),
        "calendar radar": c.plot("radar", tickers=tickers, metrics=["roic_quant", "ep_quant"], theme=theme),
        "timeline bars": t.bars("EPS", theme=theme),
        "timeline compare": t.compare("EPS", theme=theme),
        "timeline radar": t.radar(theme=theme),
    }


def test_light_and_dark_are_built_in():
    assert (LIGHT.name, DARK.name) == ("light", "dark")
    assert sample().plot("scatter", x="pe", y="roic", theme="dark").layout.paper_bgcolor == DARK.bg


@pytest.mark.parametrize("kind", list(_every_chart("light")))
def test_a_theme_of_your_own_draws_every_chart_kind(kind):
    fig = _every_chart(MINE)[kind]
    assert fig.layout.paper_bgcolor == MINE.bg
    assert fig.layout.font.family == MINE.body_font
    assert MINE.title_font in fig.layout.title.text
    assert fig.layout.barcornerradius == 4


def test_the_donut_takes_the_theme_s_own_colours():
    fig = sample("calendar").plot("donut", mode="sector", theme=MINE)
    assert set(fig.data[0].marker.colors) <= set(MINE.donut) | {MINE.muted}


def test_a_recipe_records_the_theme_by_name():
    """A fetched comparison stamps its recipe; the theme travels as its name, not its values."""
    peers = Peers(sample().payload, request={"ticker": "ZZAA", "frame": "pre", "tier": "silver"})
    made = recipe(peers.plot("scatter", x="pe", y="roic", theme=MINE))
    assert made["params"]["theme"] == "mine"
    assert "#0b0f14" not in str(made)


def test_the_charts_cannot_change_a_theme():
    t = MINE.as_dict()
    t["donut"].append("#000000")
    t["sequential"][0][1] = "#000000"
    assert len(MINE.donut) == 7 and MINE.sequential[0][1] == LIGHT.sequential[0][1]


@pytest.mark.parametrize("change, words", [
    ({"bg": "red"}, "bg is a colour as #rrggbb"),
    ({"accent": "#12345"}, "accent is a colour"),
    ({"accent": "#ff000080"}, "accent is a colour"),            # no alpha: one colour, one look
    ({"name": "My Theme"}, "a theme's name is lowercase"),
    ({"series": ["#ffffff"]}, "series needs at least 2 colours"),
    ({"donut": ["#ffffff"] * 6}, "donut needs at least 7 colours"),
    ({"sequential": [[0.5, "#ffffff"], [1.0, "#000000"]]}, "sequential is a list of [position, colour] from 0 to 1"),
    ({"diverging": [[0.0, "#ffffff"], [1.0, "#000000"], [0.5, "#888888"]]}, "diverging is a list"),
    ({"title_font": "Georgia'><script>alert(1)</script>"}, "title_font is a plain list of font names"),
    ({"body_font": 'Arial"; color:red'}, "body_font is a plain list of font names"),
    ({"bar_corner_radius": 99}, "bar_corner_radius is a whole number of pixels from 0 to 20"),
    ({"bar_corner_radius": True}, "bar_corner_radius is a whole number"),
    ({"colour": "#ffffff"}, "a theme has no colour"),
])
def test_a_theme_is_checked_when_it_is_made(change, words):
    with pytest.raises(ChartError, match=words.replace("[", r"\[").replace("]", r"\]")):
        Theme.from_base(LIGHT, **change)


def test_an_unknown_theme_name_says_what_to_use():
    with pytest.raises(ChartError, match="choose one of light, dark, or pass a Theme of your own"):
        sample().plot("scatter", x="pe", y="roic", theme="neon")


@pytest.mark.parametrize("make", [
    lambda th: sample().plot("donut", mode="market_cap", theme=th),
    lambda th: sample().plot("treemap", size="market_cap", theme=th),
], ids=["peers donut", "peers treemap"])
def test_charts_that_colour_by_part_take_the_themes_colours(make):
    """Parts a chart doesn't colour itself come from the theme, not from plotly's own palette."""
    assert list(make(MINE).layout.colorway) == list(MINE.donut)
    assert list(make("light").layout.colorway) == list(LIGHT.donut)
