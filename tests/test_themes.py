"""Themes: one object every chart kind reads, checked when it is made, recorded by name."""

import pytest

import copy

from earningspy_glass import DARK, EARNINGSPY, LIGHT, ChartError, Peers, Theme, Timeline, recipe, sample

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
    ({"hover_bg": "navy"}, "hover_bg is a colour"),
    ({"weak": "grey"}, "weak is a colour"),
    ({"treemap_mid": "mid"}, "treemap_mid is a colour"),
    ({"chip": "#abcd"}, "chip is a colour"),
    ({"title_weight": 450}, "title_weight is 400, 500, 600 or 700"),
    ({"company_logos": "yes"}, "company_logos is True or False"),
    ({"anchor_focus": 1}, "anchor_focus is True or False"),
    ({"brand_logo": "http://example.com/logo.png"}, "brand_logo is an https:// address"),
    ({"brand_logo": "javascript:alert(1)"}, "brand_logo is an https:// address"),
    ({"brand_logo": "data:text/html;base64,PGI+"}, "brand_logo is an https:// address"),
])
def test_a_theme_is_checked_when_it_is_made(change, words):
    with pytest.raises(ChartError, match=words.replace("[", r"\[").replace("]", r"\]")):
        Theme.from_base(LIGHT, **change)


def test_an_unknown_theme_name_says_what_to_use():
    with pytest.raises(ChartError, match="choose one of light, dark, earningspy, or pass a Theme of your own"):
        sample().plot("scatter", x="pe", y="roic", theme="neon")


@pytest.mark.parametrize("make", [
    lambda th: sample().plot("donut", mode="market_cap", theme=th),
    lambda th: sample().plot("treemap", size="market_cap", theme=th),
], ids=["peers donut", "peers treemap"])
def test_charts_that_colour_by_part_take_the_themes_colours(make):
    """Parts a chart doesn't colour itself come from the theme, not from plotly's own palette."""
    assert list(make(MINE).layout.colorway) == list(MINE.donut)
    assert list(make("light").layout.colorway) == list(LIGHT.donut)


# --- the earningspy theme, the sample chip and logos -------------------------------------------

LOGO = "https://logos.example.com/ZZAA/mark.png"
BRAND = "data:image/svg+xml;base64,PHN2Zy8+"


def _with_logo(payload, where):
    payload = copy.deepcopy(payload)
    if where == "anchor":
        next(p for p in payload["points"] if p["role"] == "anchor")["logo"] = LOGO
    else:
        payload["logo"] = LOGO
    return payload


def test_earningspy_is_built_in_and_draws_every_chart_kind():
    for kind, fig in _every_chart("earningspy").items():
        assert fig.layout.paper_bgcolor == EARNINGSPY.bg, kind
        assert fig.layout.hoverlabel.bgcolor == EARNINGSPY.hover_bg, kind
        assert "font-weight:500" in fig.layout.title.text, kind


def test_the_sample_note_is_a_chip_where_the_theme_has_one():
    chip = sample().plot("scatter", x="pe", y="roic", theme="earningspy")
    assert "SAMPLE DATA" not in chip.layout.title.text
    assert [a.bgcolor for a in chip.layout.annotations if "SAMPLE DATA" in (a.text or "")] == [EARNINGSPY.chip]
    plain = sample().plot("scatter", x="pe", y="roic")
    assert "SAMPLE DATA" in plain.layout.title.text


def test_a_peers_chart_shows_its_anchor_s_logo_where_the_theme_draws_logos():
    peers = Peers(_with_logo(sample().payload, "anchor"))
    assert [i.source for i in peers.plot("bar_pctile", theme="earningspy").layout.images] == [LOGO]
    assert peers.plot("bar_pctile").layout.images == ()          # light draws no logos


def test_a_timeline_shows_its_company_s_logo():
    timeline = Timeline(_with_logo(sample("timeline").payload, "top"))
    assert [i.source for i in timeline.bars("EPS", theme="earningspy").layout.images] == [LOGO]


def test_a_calendar_shows_the_theme_s_brand_logo():
    calendar = sample("calendar")
    assert calendar.plot("treemap", theme="earningspy").layout.images == ()
    branded = Theme.from_base(EARNINGSPY, name="branded", brand_logo=BRAND)
    assert [i.source for i in calendar.plot("treemap", theme=branded).layout.images] == [BRAND]


def test_a_logo_that_is_not_an_image_address_is_left_off():
    payload = _with_logo(sample().payload, "anchor")
    next(p for p in payload["points"] if p["role"] == "anchor")["logo"] = "javascript:alert(1)"
    assert Peers(payload).plot("bar_pctile", theme="earningspy").layout.images == ()


def test_a_theme_without_a_treemap_middle_reads_the_calendar_treemap_one_sided():
    fig = sample("calendar").plot("treemap", theme="earningspy")
    assert [list(stop) for stop in fig.data[0].marker.colorscale] == [list(s) for s in EARNINGSPY.sequential]
    light = sample("calendar").plot("treemap")
    assert len(light.data[0].marker.colorscale) == 3


def test_a_weak_grade_takes_the_theme_s_weak_colour():
    colours = set(sample().plot("grade_card", theme="earningspy").data[0].marker.color)
    assert EARNINGSPY.anchor not in colours and EARNINGSPY.weak in colours
    assert LIGHT.anchor in set(sample().plot("grade_card").data[0].marker.color)


def test_a_scatter_carries_its_logo_as_a_watermark_behind_the_points():
    peers = Peers(_with_logo(sample().payload, "anchor"))
    behind = peers.plot("scatter", x="pe", y="roic", theme="earningspy").layout.images[0]
    assert (behind.layer, behind.xanchor, behind.opacity) == ("below", "left", 0.1)
    corner = peers.plot("bar_pctile", theme="earningspy").layout.images[0]
    assert (corner.layer, corner.xanchor, corner.yanchor) == ("above", "right", "bottom")


def test_a_dumbbell_carries_its_logo_as_a_watermark_too():
    payload = _with_logo(sample().payload, "anchor")
    row = lambda p: {"ticker": p["ticker"], "percentile_delta": {"industry": {"roic": 5.0}}}   # noqa: E731
    payload["delta"] = {"anchor": row(payload["points"][0]), "points": [row(p) for p in payload["points"][1:]]}
    behind = Peers(payload).plot("dumbbell", theme="earningspy").layout.images[0]
    assert (behind.layer, behind.xanchor, behind.opacity) == ("below", "left", 0.1)


def test_a_grade_card_carries_its_logo_as_a_watermark_on_the_right():
    behind = Peers(_with_logo(sample().payload, "anchor")).plot("grade_card", theme="earningspy").layout.images[0]
    assert (behind.layer, behind.xanchor, behind.opacity) == ("below", "right", 0.1)


def test_a_treemap_signs_its_logo_under_the_tiles_not_over_them():
    under = Peers(_with_logo(sample().payload, "anchor")).plot("treemap", theme="earningspy").layout.images[0]
    assert (under.xanchor, under.yanchor) == ("right", "top") and under.y < 0


def test_a_timeline_s_bars_carry_their_logo_as_a_watermark_on_the_left_whole_over_the_bars():
    timeline = Timeline(_with_logo(sample("timeline").payload, "top"))
    faint = timeline.bars("EPS", theme="earningspy").layout.images[0]
    assert (faint.layer, faint.xanchor, faint.yanchor, faint.opacity) == ("above", "left", "top", 0.1)


def test_a_radar_s_logo_sits_beside_the_circle_over_its_ground():
    timeline = Timeline(_with_logo(sample("timeline").payload, "top"))
    peers = Peers(_with_logo(sample().payload, "anchor"))
    for fig in (timeline.radar(theme="earningspy"), peers.plot("radar", theme="earningspy")):
        beside = fig.layout.images[0]
        assert (beside.layer, beside.xanchor, beside.yanchor, beside.y) == ("above", "left", "middle", 0.5)


def test_the_earningspy_scatter_picks_out_its_anchor_in_bordeaux_and_its_peers_in_grey():
    fig = sample().plot("scatter", x="pe", y="roic", theme="earningspy")
    anchor = next(tr for tr in fig.data if tr.mode == "markers+text" and tr.marker.opacity == 1)
    assert anchor.marker.color == EARNINGSPY.anchor and anchor.textfont.color == EARNINGSPY.anchor
    assert EARNINGSPY.line in {tr.marker.color for tr in fig.data if tr.mode == "markers"}
    light = sample().plot("scatter", x="pe", y="roic")
    assert LIGHT.anchor not in {tr.marker.color for tr in light.data if isinstance(tr.marker.color, str)}


def test_on_a_colour_scale_the_anchor_keeps_its_scale_colour_and_is_ringed_in_bordeaux():
    fig = sample().plot("scatter", x="pe", y="roic", color="roe", theme="earningspy")
    anchor = next(tr for tr in fig.data if tr.mode == "markers+text" and tr.marker.opacity == 1)
    assert not isinstance(anchor.marker.color, str) and anchor.marker.line.color == EARNINGSPY.anchor


def test_the_sample_chip_sits_on_the_title_s_row_above_the_subtitle():
    fig = sample("calendar").plot("scatter", theme="earningspy")
    chip = next(a for a in fig.layout.annotations if "SAMPLE DATA" in (a.text or ""))
    plot_height = fig.layout.height - fig.layout.margin.t - fig.layout.margin.b
    assert chip.yanchor == "top" and round((chip.y - 1) * plot_height) == fig.layout.margin.t - 8


def test_an_earningspy_calendar_highlight_steps_the_rest_back_as_the_peers_scatter_does():
    fig = sample("calendar").plot("scatter", highlight="sp500", theme="earningspy")
    rest, picked = [tr for tr in fig.data if tr.mode == "markers" and tr.x]
    assert (rest.marker.color, rest.marker.line.color, rest.marker.opacity) == (EARNINGSPY.line, EARNINGSPY.bg, 0.7)
    assert (picked.marker.color, picked.marker.line.color, picked.marker.line.width) == (EARNINGSPY.anchor, EARNINGSPY.bg, 3)
    light = sample("calendar").plot("scatter", highlight="sp500")
    assert next(tr for tr in light.data if tr.mode == "markers" and tr.x).marker.opacity == 0.28
