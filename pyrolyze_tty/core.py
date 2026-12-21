"""Toolkit-independent Ghostty snapshots, sizing and key encoding."""
from enum import Enum
from typing import NamedTuple

from ghostty.core import init_sized
from ghostty._ffi import check, ffi, lib

PADDING = 24
MARGIN = "#ab714e"


class ResizeMode(Enum):
    LIVE = ("Resize every 40 ms", 40)
    SLOW = ("Resize every 100 ms", 100)
    PAUSE = ("Resize after a 30 ms pause", 30)

    def __init__(self, label, delay):
        self.label = label
        self.delay = delay


def rgb(r, g, b):
    return f"#{r:02x}{g:02x}{b:02x}"


def palette():
    colors = ffi.new("GhosttyColorRgb[256]")
    lib.ghostty_color_palette_default(colors)
    return [rgb(c.r, c.g, c.b) for c in colors]


PALETTE = palette()
# Standard and bright ANSI foregrounds on the light terminal background.
LIGHT_ANSI = (
    "#101620", "#941f2c", "#14572e", "#694600", "#153f95", "#71266f", "#075361", "#374151",
    "#505d6a", "#b01936", "#00633b", "#7c5200", "#0059bd", "#95148a", "#00616b", "#525867",
)
BACKGROUND = "#101620"
FOREGROUND = "#e7edf5"
CURSOR = "#70e1c0"


class TerminalTheme(NamedTuple):
    background: str = BACKGROUND
    foreground: str = FOREGROUND
    cursor: str = CURSOR
    margin: str = MARGIN
    selection: str = "#365274"


DARK = TerminalTheme()
LIGHT = TerminalTheme("#fafafa", "#182637", "#00705b", "#dec1ac", "#b4d9ff")


def resolve_theme(value):
    if isinstance(value, TerminalTheme):
        return value
    return LIGHT if value == "light" else DARK


def color(spec, default):
    if spec.tag == lib.GHOSTTY_STYLE_COLOR_PALETTE:
        return PALETTE[spec.value.palette]
    if spec.tag == lib.GHOSTTY_STYLE_COLOR_RGB:
        value = spec.value.rgb
        return rgb(value.r, value.g, value.b)
    return default


def snapshot(terminal, theme=DARK):
    # Copy while references are valid. No native grid refs survive a mutation.
    light = theme._replace(background=LIGHT.background) == LIGHT
    cols, rows = terminal.size
    buf = ffi.new("uint32_t[32]")
    length = ffi.new("size_t *")
    style = init_sized("GhosttyStyle")
    cells = []
    for y in range(rows):
        for x in range(cols):
            ref = terminal.ref(x, y, "viewport")
            check(lib.ghostty_grid_ref_graphemes(ref, buf, len(buf), length), "graphemes")
            text = "".join(chr(buf[i]) for i in range(length[0]))
            check(lib.ghostty_grid_ref_style(ref, style), "style")
            # Preserve explicit color pairs, extended indexes and true color.
            if (light and style.bg_color.tag == lib.GHOSTTY_STYLE_COLOR_NONE
                    and style.fg_color.tag == lib.GHOSTTY_STYLE_COLOR_PALETTE
                    and style.fg_color.value.palette < len(LIGHT_ANSI)):
                fg = LIGHT_ANSI[style.fg_color.value.palette]
            else:
                fg = color(style.fg_color, theme.foreground)
            bg = color(style.bg_color, theme.background)
            if style.flags & lib.GHOSTTY_STYLE_FLAG_INVERSE:
                fg, bg = bg, fg
            if text or bg != theme.background:
                cells.append((x, y, text, fg, bg, bool(style.flags & lib.GHOSTTY_STYLE_FLAG_BOLD)))
    cursor = terminal.cursor if terminal.get("viewport_active", "bool") and terminal.get("cursor_visible", "bool") else None
    return cells, cursor


_ARROWS = {"Up": "A", "Down": "B", "Right": "C", "Left": "D"}
_KEYS = {"Return": "\r", "Enter": "\r", "Tab": "\t", "BackSpace": "\x7f",
         "Escape": "\x1b", "Delete": "\x1b[3~"}


def encode_key(terminal, name, text, control=False):
    if control and len(name) == 1 and "a" <= name.lower() <= "z":
        return bytes([ord(name.lower()) - 96])
    if name in _ARROWS:
        prefix = "\x1bO" if terminal.mode(1) else "\x1b["
        return (prefix + _ARROWS[name]).encode()
    return _KEYS.get(name, text).encode()


def font_choices(current, available):
    """Keep the host default and prefer a second installed fixed-width face."""
    preferred = ("Menlo", "Monaco", "Consolas", "Courier New", "DejaVu Sans Mono",
                 "Liberation Mono", "Ubuntu Mono", "Noto Sans Mono", "FreeMono")
    alternate = next((f for f in preferred if f != current and f in available), None)
    return (current, alternate) if alternate else (current,)
