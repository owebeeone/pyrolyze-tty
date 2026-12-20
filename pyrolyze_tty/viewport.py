"""Shared viewport, selection and clipboard encoding for both native views."""
from typing import NamedTuple

from ghostty._ffi import check, ffi, lib, union_fn
from ghostty.core import init_sized, read_bytes

# Follow the binding's GhosttyPointS convention. ABI-mode CFFI cannot pass
# the native union by value. The ROW variant occupies the first size_t.
ffi.cdef("typedef struct { GhosttyTerminalScrollViewportTag tag; "
         "uint64_t row; uint64_t padding; } TtyViewportRow;")
_native = "GhosttyTerminalScrollViewport"
if (ffi.sizeof("size_t") != 8 or ffi.sizeof("TtyViewportRow") != ffi.sizeof(_native)
        or ffi.alignof("TtyViewportRow") != ffi.alignof(_native)
        or ffi.offsetof("TtyViewportRow", "row") != ffi.offsetof(_native, "value")):
    raise RuntimeError("Unsupported libghostty viewport ABI")
_scroll = union_fn("ghostty_terminal_scroll_viewport", "GhosttyResult(*)(GhosttyTerminal, TtyViewportRow)")


class ScrollState(NamedTuple):
    offset: int
    visible: int
    total: int

    @property
    def bottom(self):
        return max(0, self.total - self.visible)


def paste_bytes(terminal, text, confirm):
    data = text.encode()
    if not data:
        return b""
    if not lib.ghostty_paste_is_safe(data, len(data)) and not confirm():
        return b""
    bracketed = terminal.mode(2004)
    return read_bytes(lambda buf, size, out: lib.ghostty_paste_encode(
        data, len(data), bracketed, buf, size, out), "paste")


class Viewport:
    """Mixin for a widget with a terminal, cell metrics and refresh()."""

    anchor = None
    extent = None
    on_scroll = None

    @property
    def scroll_state(self):
        bar = self.terminal.get("scrollbar", "GhosttyTerminalScrollbar")
        return ScrollState(bar.offset, bar.len, bar.total)

    def scroll_to(self, row):
        state = self.scroll_state
        row = min(max(0, row), state.bottom)
        if row != state.offset:
            request = ffi.new("TtyViewportRow *")
            request.tag = lib.GHOSTTY_TERMINAL_SCROLL_VIEWPORT_ROW
            request.row = row
            check(_scroll(self.terminal._t[0], request[0]), "scroll viewport")
            self.refresh()

    def scroll_by(self, rows):
        self.scroll_to(self.scroll_state.offset + rows)

    def follow_input(self):
        state = self.scroll_state
        had_selection = self.anchor is not None
        self.anchor = self.extent = None
        if state.offset != state.bottom:
            self.scroll_to(state.bottom)
        elif had_selection:
            self.refresh()

    def select_at(self, x, y, *, start=False):
        cols, rows = self.terminal.size
        if not start and self.anchor is None:
            return
        col = min(cols - 1, max(0, x // self.cw))
        row = min(rows - 1, max(0, y // self.ch))
        point = (row + self.scroll_state.offset, col)
        if start:
            self.anchor, self.extent = point, None
        else:
            if self.extent == point:
                return
            self.extent = point
        self.refresh_selection()

    def selection(self):
        if self.anchor is None or self.extent is None:
            return ()
        return sorted((self.anchor, self.extent))

    def selected_text(self):
        selection = self.selection()
        if not selection:
            return ""
        (y1, x1), (y2, x2) = selection
        # Build fresh refs after each mutation. Ghostty handles wrapped lines.
        sel = init_sized("GhosttySelection")
        sel.start = self.terminal.ref(x1, y1, "screen")[0]
        sel.end = self.terminal.ref(x2, y2, "screen")[0]
        return self.terminal._format_sel(sel, unwrap=True)

    def highlight(self):
        state = self.scroll_state
        selection = self.selection()
        if not selection:
            return []
        (y1, x1), (y2, x2) = selection
        cols, rows = self.terminal.size
        spans = []
        for y in range(max(y1, state.offset), min(y2 + 1, state.offset + rows)):
            left = x1 if y == y1 else 0
            right = x2 + 1 if y == y2 else cols
            spans.append((left * self.cw, (y - state.offset) * self.ch, (right - left) * self.cw))
        return spans
