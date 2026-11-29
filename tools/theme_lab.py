"""Theme lab: every chart kind in one theme, from the bundled sample (no key, no network).

Pick a theme from the menu to see all of them change at once; add a theme of your own in the
"Themes" cell. marimo is not a dependency of the package, so run the lab with uv:

    uvx --with-editable . marimo edit tools/theme_lab.py
"""

import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium", app_title="Glass theme lab")


@app.cell
def _():
    import marimo as mo
    from earningspy_glass import DARK, LIGHT, Theme, sample

    return DARK, LIGHT, Theme, mo, sample


@app.cell
def _(DARK, LIGHT, Theme):
    # Themes. Two examples made from the built-ins: change a few fields, keep the rest.
    TEAL = Theme.from_base(
        LIGHT, name="teal",
        bg="#fbfaf7", panel="#ffffff", ink="#1b1b1a", muted="#6b6b6b", grid="#e4e1da", line="#cfcac0",
        accent="#0f5753", anchor="#b4643c",
        series=["#b4643c", "#0f5753", "#7c9cc0", "#5f6b2e", "#d9bf8c", "#5b3f66", "#2f8f83"],
        bar_corner_radius=4,
    )
    MIDNIGHT = Theme.from_base(
        DARK, name="midnight",
        bg="#0b0f14", panel="#111821", ink="#e6edf3", muted="#8b949e", grid="#1f2933", line="#30363d",
        accent="#58a6ff", anchor="#f78166",
        series=["#f78166", "#58a6ff", "#3fb950", "#d29922", "#bc8cff", "#39c5cf", "#ff7b72"],
        # Blue to orange, not green to red: the treemap's weak-to-strong scale runs from the
        # donut's last colour to its first, and red against green fails colour-blind readers.
        donut=["#58a6ff", "#3fb950", "#d29922", "#bc8cff", "#39c5cf", "#8b949e", "#f78166"],
        bar_corner_radius=3,
    )
    THEMES = {t.name: t for t in (LIGHT, DARK, TEAL, MIDNIGHT)}
    return (THEMES,)


@app.cell
def _(THEMES, mo):
    choice = mo.ui.dropdown(list(THEMES), value="light", label="Theme")
    choice  # noqa: B018 - a marimo cell shows its last expression
    return (choice,)


@app.cell
def _(THEMES, choice, mo, sample):
    theme = THEMES[choice.value]
    p, c, t = sample("peers"), sample("calendar"), sample("timeline")
    picks = [r["TICKER"] for r in c.payload["data"][:3]]
    charts = {
        "Peers: scatter": p.plot("scatter", x="pe", y="roic", highlight=p.ticker, theme=theme),
        "Peers: treemap": p.plot("treemap", size="market_cap", theme=theme),
        "Peers: ranked bar": p.plot("bar", metric="roic", theme=theme),
        "Peers: signed bars": p.plot("bar_signed", metrics=["sortino", "starr"], theme=theme),
        "Peers: head to head": p.plot("bar_pctile", tickers=p.nearest(4), theme=theme),
        "Peers: radar": p.plot("radar", tickers=p.nearest(3), theme=theme),
        "Peers: donut": p.plot("donut", mode="market_cap", theme=theme),
        "Peers: grade card": p.plot("grade_card", theme=theme),
        "Calendar: scatter": c.plot("scatter", x="ep_quant", y="roic_quant", highlight="sp500", theme=theme),
        "Calendar: ranked": c.plot("bar_pctile", metric="roic_quant", top=25, theme=theme),
        "Calendar: treemap": c.plot("treemap", color="roic_quant", theme=theme),
        "Calendar: donut": c.plot("donut", mode="sector", theme=theme),
        "Calendar: radar": c.plot("radar", tickers=picks, metrics=["roic_quant", "ep_quant", "eps_surprise_quant"],
                                  theme=theme),
        "Timeline: bars": t.bars("EPS", theme=theme),
        "Timeline: several measures": t.bars(["ROIC_QUANT", "EPS_QUANT", "FCF_QUANT"], theme=theme),
        "Timeline: on file vs reported": t.compare("EPS", theme=theme),
        "Timeline: radar": t.radar(theme=theme),
    }
    mo.vstack([mo.vstack([mo.md(f"**{name}**"), mo.ui.plotly(fig)]) for name, fig in charts.items()], gap=2)
    return


if __name__ == "__main__":
    app.run()
