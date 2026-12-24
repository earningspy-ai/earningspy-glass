"""The look of every chart: colours, palettes, fonts and bar style, in one object.

Every chart kind reads its theme from here, so a theme changes all of them at once. Glass
ships ``light``, ``dark`` and ``earningspy`` (the EarningSpy brand); a :class:`Theme` of your own
goes wherever ``theme=`` does::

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
# A picture goes into a figure as is, so only an image: an https address or an embedded image.
_IMAGE = re.compile(r"(?:https://[^\s\"'<>]{1,2000}|data:image/(?:png|jpeg|webp|svg\+xml);base64,[A-Za-z0-9+/=]{1,2000000})")
_COLOURS = ("bg", "panel", "ink", "muted", "grid", "line", "accent", "anchor")
_OPTIONAL_COLOURS = ("treemap_mid", "hover_bg", "hover_ink", "chip", "weak")
DONUT_HUES = 7     # the charts read the donut palette by position, up to the seventh


@dataclass(frozen=True)
class Theme:
    """A chart theme. The fields up to ``treemap_mid`` and the fonts are required, the rest have
    defaults; :meth:`from_base` copies one and changes a few.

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
        treemap_mid: the middle colour of the calendar treemap's scale; None reads it one-sided,
            on ``sequential``.
        title_font, body_font: font family lists, system fonts (nothing is loaded).
        bar_corner_radius: rounded bar ends, in pixels (0: square).
        title_weight: the title's font weight, 400 (regular) to 700 (bold).
        hover_bg, hover_ink: the hover label's ground and text (None: ``bg`` and ``ink``).
        weak: a weak or worsened reading (a low grade, a standing that fell), beside ``accent``
            for a strong one (None: ``anchor``).
        chip: the ground of the "sample data" chip at the top right, with ``ink`` text
            (None: the note goes in the title instead).
        company_logos: draw the logo of the company a chart is about, where the service sends
            one: the anchor on a peers chart, the company on a timeline.
        brand_logo: a logo for the charts about a whole window (calendar, signals, sheet): an
            ``https://`` address or a ``data:image/...;base64,`` image. None: no logo.
        anchor_focus: on a peers scatter, draw the anchor's own bubble in ``anchor`` (ringed in it
            when the bubbles are coloured by a measure) and its peers in ``line``. False: the anchor's
            bubble looks like any peer's and only its label picks it out.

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
    title_weight: int = 400
    hover_bg: str = None
    hover_ink: str = None
    chip: str = None
    weak: str = None
    company_logos: bool = False
    brand_logo: str = None
    anchor_focus: bool = False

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
        for field in _OPTIONAL_COLOURS:
            if getattr(self, field) is not None:
                _colour(field, getattr(self, field))
        weight = self.title_weight
        if isinstance(weight, bool) or weight not in (400, 500, 600, 700):
            raise ChartError(f"title_weight is 400, 500, 600 or 700: got {weight!r}.")
        for field in ("company_logos", "anchor_focus"):
            if not isinstance(getattr(self, field), bool):
                raise ChartError(f"{field} is True or False: got {getattr(self, field)!r}.")
        if self.brand_logo is not None and not image(self.brand_logo):
            raise ChartError("brand_logo is an https:// address or a data:image/...;base64, image "
                             "(png, jpeg, webp or svg+xml).")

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


def image(source) -> bool:
    """Whether ``source`` can go into a figure as a picture: an https address or an embedded image."""
    return isinstance(source, str) and bool(_IMAGE.fullmatch(source))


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

# The EarningSpy brand: a white chart in the brand's ink, one bordeaux mark per chart, rises in
# green and falls in red, the sample note as a lilac chip, and the company's logo.
_BRAND_FONT = "Space Grotesk, Helvetica Neue, Arial, sans-serif"
EARNINGSPY = Theme(
    name="earningspy",
    bg="#ffffff", panel="#ffffff", ink="#192a3c", muted="#4a5a69", grid="#c9d1d6", line="#91a1ab",
    accent="#3e5278", anchor="#6a2638",
    # One-sided: how much, from the hairline to the ink.
    sequential=[[0.0, "#c9d1d6"], [1.0, "#192a3c"]],
    # Two-sided: a fall, the hairline at zero, a rise.
    diverging=[[0.0, "#b64240"], [0.5, "#c9d1d6"], [1.0, "#18745b"]],
    # Anchor first, as in every theme, so the company a chart centres on is the bordeaux mark.
    series=["#6a2638", "#192a3c", "#91a1ab", "#4a5a69", "#a79ccb", "#3e5278", "#c88a96", "#6f6aa3"],
    donut=["#192a3c", "#6a2638", "#91a1ab", "#a79ccb", "#4a5a69", "#c88a96", "#3e5278"],
    treemap_mid=None,
    title_font=_BRAND_FONT, body_font=_BRAND_FONT,
    title_weight=500, hover_bg="#192a3c", hover_ink="#f2f0e8", chip="#a79ccb", company_logos=True,
    weak="#91a1ab", anchor_focus=True,
)

BUILT_IN = {"light": LIGHT, "dark": DARK, "earningspy": EARNINGSPY}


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
