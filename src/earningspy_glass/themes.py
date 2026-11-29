"""The look of every chart: colours, palettes, fonts and bar style, in one object.

Every chart kind reads its theme from here, so a theme changes all of them at once. Glass
ships ``light`` and ``dark``; a :class:`Theme` of your own goes wherever ``theme=`` does::

    from earningspy_glass import Theme, LIGHT

    mine = Theme.from_base(LIGHT, name="mine", accent="#0f5753", bar_corner_radius=4)
    peers.plot("scatter", x="pe", y="roic", theme=mine)

A theme is checked when it is made: every colour a ``#rrggbb`` hex, every palette in order,
fonts plain family names (no quotes or markup). Nothing is registered or shared: a theme is a
value you keep in a variable.
"""

import dataclasses
import re
from dataclasses import dataclass

from earningspy_glass.errors import ChartError

_HEX = re.compile(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})")
# Plain font family names, comma-separated: they reach a chart's HTML title, so nothing that
# could close an attribute or open a tag.
_FONT = re.compile(r"[A-Za-z0-9 ,\-]{1,160}")
_NAME = re.compile(r"[a-z][a-z0-9_\-]{0,31}")
_COLOURS = ("bg", "panel", "ink", "muted", "grid", "line", "accent", "anchor", "treemap_mid")
DONUT_HUES = 7     # the charts read the donut palette by position, up to the seventh


@dataclass(frozen=True)
class Theme:
    """A chart theme. Every field is required; :meth:`from_base` copies one and changes a few.

    Args:
        name: a short lowercase name, recorded in each figure's recipe.
        bg, panel: the figure's and the plot area's background.
        ink, muted: the main text colour and the quiet one (axes, notes).
        grid, line: gridlines, and axis and zero lines.
        accent: the emphasis colour; ``anchor``: the company a chart centres on.
        sequential: a ``[[position, colour], ...]`` scale from 0 to 1, weak to strong.
        diverging: the same, for values either side of a middle.
        series: the colours of several companies or measures on one chart, the anchor's first.
        donut: seven or more colours for part-to-whole charts, read by position.
        treemap_mid: the middle colour of the calendar treemap's scale.
        title_font, body_font: font family lists, system fonts (nothing is loaded).
        bar_corner_radius: rounded bar ends, in pixels (0: square).

    Raises:
        ChartError: a field is missing, or not in the form above.
    """

    name: str
    bg: str
    panel: str
    ink: str
    muted: str
    grid: str
    line: str
    accent: str
    anchor: str
    sequential: tuple
    diverging: tuple
    series: tuple
    donut: tuple
    treemap_mid: str
    title_font: str
    body_font: str
    bar_corner_radius: int = 0

    def __post_init__(self):
        if not isinstance(self.name, str) or not _NAME.fullmatch(self.name):
            raise ChartError(f"a theme's name is lowercase letters, digits, '-' or '_': got {self.name!r}.")
        for field in _COLOURS:
            _colour(field, getattr(self, field))
        for field in ("sequential", "diverging"):
            object.__setattr__(self, field, _scale(field, getattr(self, field)))
        for field, least in (("series", 2), ("donut", DONUT_HUES)):
            object.__setattr__(self, field, _colours(field, getattr(self, field), least))
        for field in ("title_font", "body_font"):
            value = getattr(self, field)
            if not isinstance(value, str) or not _FONT.fullmatch(value):
                raise ChartError(f"{field} is a plain list of font names (letters, digits, spaces, commas, "
                                 f"hyphens): got {value!r}.")
        radius = self.bar_corner_radius
        if isinstance(radius, bool) or not isinstance(radius, int) or not 0 <= radius <= 20:
            raise ChartError(f"bar_corner_radius is a whole number of pixels from 0 to 20: got {radius!r}.")

    @classmethod
    def from_base(cls, base: "Theme", **changes) -> "Theme":
        """A copy of ``base`` with ``changes`` applied, checked like any theme.

        Raises:
            ChartError: a change names no theme field, or is not in its form.
        """
        unknown = set(changes) - {f.name for f in dataclasses.fields(cls)}
        if unknown:
            raise ChartError(f"a theme has no {', '.join(sorted(unknown))}; "
                             f"its fields are {', '.join(f.name for f in dataclasses.fields(cls))}.")
        return dataclasses.replace(base, **changes)

    def as_dict(self) -> dict:
        """The theme as the charts read it: a plain dict keyed by field name, palettes as fresh
        lists (a chart can't change the theme it was given)."""
        out = {}
        for f in dataclasses.fields(self):
            value = getattr(self, f.name)
            out[f.name] = [list(v) if isinstance(v, (list, tuple)) else v for v in value] \
                if isinstance(value, tuple) else value
        return out


def _colour(field, value):
    if not isinstance(value, str) or not _HEX.fullmatch(value):
        raise ChartError(f"{field} is a colour as #rrggbb (or #rgb): got {value!r}.")
    return value


def _colours(field, values, least):
    values = tuple(values) if isinstance(values, (list, tuple)) else ()
    if len(values) < least:
        raise ChartError(f"{field} needs at least {least} colours, as #rrggbb.")
    return tuple(_colour(field, v) for v in values)


def _scale(field, stops):
    stops = tuple(tuple(s) for s in stops) if isinstance(stops, (list, tuple)) else ()
    positions = [s[0] for s in stops if len(s) == 2 and isinstance(s[0], (int, float))]
    if len(positions) != len(stops) or len(stops) < 2 or positions[0] != 0 or positions[-1] != 1 \
            or positions != sorted(positions):
        raise ChartError(f"{field} is a list of [position, colour] from 0 to 1, in order.")
    for _, colour in stops:
        _colour(field, colour)
    return tuple([position, colour] for position, colour in stops)


_TITLE_FONT = "Iowan Old Style, Palatino, Georgia, serif"
_BODY_FONT = "Inter, Helvetica Neue, Arial, sans-serif"

LIGHT = Theme(
    name="light",
    bg="#ffffff", panel="#fbfaf8", ink="#1a1a1a", muted="#6b6b6b", grid="#e8e6e1", line="#c9c5bd",
    accent="#1f5c8b", anchor="#c0392b",
    # Teal ramp: weak to strong.
    sequential=[[0.0, "#e5f5f0"], [0.25, "#99d8c9"], [0.5, "#41ae9a"], [0.75, "#1a8a72"], [1.0, "#00443a"]],
    # Terracotta to teal through a warm neutral: symmetric, so equal magnitudes read equally strong.
    diverging=[[0.0, "#b3541e"], [0.25, "#d98032"], [0.5, "#f4f1ea"], [0.75, "#2a9d8f"], [1.0, "#0f6e6e"]],
    # Anchor first, so the focus company always reads in the anchor colour.
    series=["#c0392b", "#1f5c8b", "#2e7d5b", "#8a6d3b", "#6d5b8a", "#4a7a8c", "#a3562f"],
    donut=["#0f5753", "#7c9cc0", "#5f6b2e", "#d9bf8c", "#2f8f83", "#5b3f66", "#b4643c"],
    treemap_mid="#e4e1da",
    title_font=_TITLE_FONT, body_font=_BODY_FONT,
)

DARK = Theme(
    name="dark",
    bg="#12141a", panel="#171a21", ink="#eceff4", muted="#9aa3b2", grid="#252932", line="#39404e",
    accent="#6cb6e0", anchor="#e8734a",
    sequential=[[0.0, "#12403a"], [0.25, "#1a7a68"], [0.5, "#2ca88f"], [0.75, "#5cc9b0"], [1.0, "#a7e8d8"]],
    diverging=[[0.0, "#e0954a"], [0.25, "#c9772f"], [0.5, "#2b2f38"], [0.75, "#3aa89a"], [1.0, "#6fd6c6"]],
    series=["#e8734a", "#6cb6e0", "#5cc39a", "#d0b56a", "#b59ad6", "#79c2d0", "#e0956a"],
    donut=["#6fcabd", "#4f6f96", "#c9c47a", "#8a6f45", "#3a9e92", "#b99cc4", "#d9865a"],
    treemap_mid="#6a6d74",
    title_font=_TITLE_FONT, body_font=_BODY_FONT,
)

BUILT_IN = {"light": LIGHT, "dark": DARK}


def resolve(theme) -> Theme:
    """The :class:`Theme` a chart draws with: ``"light"``, ``"dark"``, or a theme of your own.

    Raises:
        ChartError: a name that is not built in, or something that is not a theme.
    """
    if isinstance(theme, Theme):
        return theme
    if isinstance(theme, str) and theme in BUILT_IN:
        return BUILT_IN[theme]
    raise ChartError(f"unknown theme {theme!r} — choose one of {', '.join(BUILT_IN)}, "
                     "or pass a Theme of your own.")
