# earningspy-glass

The official Python client for the [EarningSpy](https://earningspy.ai) API.

Fetch a company against its peer group and turn the comparison into a chart. The
API resolves every financial judgement before it reaches you; this package
transmits that judgement without adding to it — it positions the marks and reads
the labels, and leaves the finance to the API.

## Install

```bash
pip install earningspy-glass
```

Python 3.10 to 3.13.

## Try it, no key needed

```python
from earningspy_glass import sample

sample().plot("grade_card").show()                            # a company vs its industry
sample("calendar").plot("bar_pctile", metric="roic_quant").show()
sample("timeline").bars("EPS").show()
```

The sample ships with the package. Its companies and figures are invented, and every
chart says so. Live data needs an API key.

## Use

```python
from earningspy_glass import EarningSpy

es = EarningSpy()                 # reads EARNINGSPY_API_KEY from the environment
peers = es.peers("AMBA")          # the bronze view of AMBA vs its industry

peers.describe()                  # what companies and measures can I chart?
peers.plot("scatter", x="pe", y="roic").show()   # value vs quality
peers.plot("grade_card").show()                   # a report card for AMBA
```

`describe()` prints the measures you can put on a chart and — if your key is on a
lower tier — what a higher tier would add.

## The chart kinds

Every chart works on any measures the payload carries; run `peers.describe()` to
see them for the company in hand.

| Kind | What it answers |
|---|---|
| `scatter` | Who stands out when you plot two measures against each other |
| `treemap` | The whole peer group at a glance, sized by company size |
| `bar` | The peer group ranked on one measure |
| `bar_signed` | Who is in the black and who is in the red |
| `bar_pctile` | Every company on a common 0–100 "better" scale |
| `radar` | One company's strengths and weaknesses as a shape |
| `donut` | How the group divides up — by size, or by who is making money |
| `grade_card` | A one-company report card, a letter grade per measure |
| `dumbbell` | How a company's standing moved before vs after its report |
| `shift_scatter` | Who actually gained ground on peers after reporting |

`dumbbell` and `shift_scatter` need the before-and-after view: fetch with
`frame="delta"` and a gold key.

## Themes

Every chart takes `theme=`: `"light"` (the default), `"dark"`, `"earningspy"` (the
EarningSpy look), or a `Theme` of your own, which changes every chart kind at once. Start from a built-in one and change a
few fields:

```python
from earningspy_glass import LIGHT, Theme

mine = Theme.from_base(LIGHT, name="mine", accent="#0f5753", bar_corner_radius=4)
peers.plot("scatter", x="pe", y="roic", theme=mine)
```

A theme holds the colours (as `#rrggbb`), the palettes, the fonts and the bar style. It
is checked when you make it, and fonts are names of fonts already on the reader's
machine: nothing is downloaded. A theme is a plain value: nothing is registered or
shared, and a figure's recipe records only its name.

A theme can also carry logos. With `company_logos=True` (as in `"earningspy"`), a peers
chart shows its anchor's logo and a timeline its company's, where the service sends one;
`brand_logo` puts your own logo (an `https://` address or a `data:image/...;base64,`
image) on the charts about a whole window: the calendar, the signals and the sheet.

## Dashboards in marimo

`pip install "earningspy-glass[marimo]"` adds chart components for
[marimo](https://marimo.io) notebooks. A dashboard is a list of cards; each card draws
its chart under a **Show controls** fold, with controls built from the data in hand
and a Chart | Table switch:

```python
from earningspy_glass.ui import Chart, controls_for, grid

cards = [Chart("value", "Value against quality", peers, "scatter", {"x": "pe", "y": "roic"}),
         Chart("grades", "Report card", peers, "grade_card")]
ui = controls_for(cards)     # in one cell: changing a control never fetches again
grid(cards, ui)              # in the next: one card per row
```

`grid(cards, ui, theme=mine)` draws the whole dashboard in a theme of your own: each card
takes its ground, border and fonts from the theme, as its chart does.

To give each card a **Reset** button, beside its controls, that puts them back to their defaults
and leaves the other cards as the reader set them (a card already at its defaults stays as it is),
use three cells. The measures of a timeline's bars then follow the pick too: once one is chosen,
the list offers only those that share its scale, and every measure again once none is.

```python
get_reset, set_reset = mo.state({}, allow_self_loops=True)   # cell 1: asks for a rebuild, keeps the picks
held = {}

ui = controls_for(cards, values=held, reset=(get_reset, set_reset))   # cell 2

held.update(ui.value)                    # cell 3: keep what the reader picked, and draw
grid(cards, ui)
```

## Tiers

Live data needs a key from [earningspy.ai](https://earningspy.ai). **bronze** is every
company's raw values and changes;
**silver** adds where each company stands in its industry — percentiles, grades,
industry distributions and medians (`bar_pctile`, `radar` and `grade_card` need
it) — and a live read of each company's quality; **gold** adds the full forward
view and the before-and-after comparison. Pick a tier per call:

```python
es.peers("AMBA")                        # bronze key
es.peers("AMBA", tier="silver")         # silver key
es.peers("AMBA", frame="delta", tier="gold")
```

Ask for a tier your key does not carry and you get a clear message saying so —
nothing silently gives you less. Get a key at [earningspy.ai](https://earningspy.ai).

## The trade sheet and the gold signals

Two gold views of the house's weekly read around earnings. Each needs a gold key that
also carries its own access; ask EarningSpy for it.

- **The trade sheet**, `es.sheet()`: the house's picks, and what happened after each.
- **The gold signals**, `es.signals()`: every name the picks were made from, week by week.
  For each name and report, what was read before the report, where the name stood in its
  earnings week, the market around it, the house's action and, once reported, what happened
  after.

```python
signals = es.signals(quarter="2026Q3")        # every page of the quarter, in one call
signals.describe()                            # the columns, by what they are for
signals.warnings()                            # when it was published, and what has no outcome yet
signals.plot("scatter", x="GOLD_CONVICTION", y="CAR_30_CAL").show()
signals.plot("outcome_by_action", outcome="CAR_60_CAL").show()
es.signals(phase="upcoming").plot("week_board").show()
es.sheet().plot("picks").show()
```

| Kind | What it answers |
|---|---|
| `scatter` | Did what happened after the report follow what was read before it? |
| `outcome_by_action` | How did the outcome spread out for the names the house bought, sold or left alone? |
| `week_board` | Where does each upcoming name stand in its week, on each side, and which did the house pick? |
| `picks` | How has each pick done, and which are still to report? |

What the columns are for:

- **Read before the report** (`x`): `GOLD_CONVICTION`, `GOLD_IS_ABNORMAL_PROB`, `SILVER_PCTL`,
  `QUALITY_SCORE`, and `QUALITY_SCORE_V1` beside the current one.
- **What happened after** (`y`): the abnormal returns (`CAR_*`), the returns (`1+*_RET`) and
  the S&P 500 over the same days (`SPX_*`), at 3, 30 and 60 days.
- **Where the name stood in its week**: `BUY_WEEK_RANK` and `SELL_WEEK_RANK`, each out of the
  names ranked that week (`_N`), and `WEEK_POOL_N`.
- **The market around it**: `MARKET_CAP`, `AVG_VOLUME`, `PREV_CLOSE`, `OPTIONABLE`, `VIX_PRE_2W`.
- **The picks**: `HOUSE_ACTION` (`BUY`, `SELL` or `NO_TRADE`), `HOUSE_HARD_GATE`, and the
  sheet's own `SHEET_ACTION` and `SHEET_RULE`.
- **Where the reads come from**: `PHASE` (reported or upcoming), `SCORE_SOURCE` and
  `SCORE_GENERATION`. Read different generations apart: a chart that mixes them says so.

Every chart takes the same controls, and they only show or hide the rows served: `phase`,
`action`, `generation`, `source`, `quarter`, `week`, `filter` (sector, S&P 500),
`highlight` and `ranges` (on market cap, volume, price and the VIX). A name with no
outcome is never drawn at zero: the chart counts it and says why, *not reported yet* or
*horizon not closed*. In marimo, `Chart("board", "This week", signals, "week_board")` gives
the same controls in a card. `sample("signals")` and `sample("sheet")` draw from invented
names.

## Everything the API serves

The charts read three views: `es.peers(...)` (a company against its group),
`es.calendar(...)` (a window of reports) and `es.timeline(...)` (a company's own
quarters). The rest of the API is one call away:

```python
es.rows("sp500", period="next_week")["data"]                 # a view's rows
es.rows("fundamentals", frame="post", ticker="AAPL")["data"] # one company's history
es.schema()["columns"]                                       # every column
es.catalog("roic")                                           # the field menu
```

## Configuration

- `EARNINGSPY_API_KEY` — your key. Or pass `EarningSpy(api_key="...")`.
- `EARNINGSPY_API_BASE` — override the API base URL (rarely needed).

## Errors

Everything that goes wrong raises a readable exception rather than returning a
half-answer. All of them derive from `EarningSpyError`:

- `AuthError` — no key, or one the service does not accept.
- `TierError` — the key does not carry the tier you asked for (an `AuthError`).
- `NotFoundError` — no such company.
- `RequestError` — a bad parameter or the wrong view.
- `RateLimitError` — too many requests, or the quota is used up (a `RequestError`).
- `ServiceError` — the service could not be reached or failed to answer.
- `ContractError` — the API returned a shape this version cannot read.
- `ChartError` — you asked a chart for something the payload does not, or cannot,
  provide, or for an option it does not have.

A call the service refused carries `status_code` and `request_id`: quote both when
you ask for help. A throttled or briefly unavailable service is retried twice for
you. A `Filter` built from invalid values raises Python's own `ValueError` or
`TypeError`.

Your key travels in a header, only over HTTPS, and is never put in a figure, a
message or a saved file.

## License

The code is Apache-2.0: see `LICENSE`. The API's data and the EarningSpy
name are not covered by it: see `NOTICE`. Nothing here is investment advice.
