"""Shared viewport, selection and clipboard encoding for both native views."""
from functools import partial, wraps
from typing import NamedTuple

from ghostty._ffi import GhosttyError, check, ffi, lib, union_fn
from ghostty.core import init_sized, read_bytes

from .core import PADDING
from .input import Input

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


_track = union_fn("ghostty_terminal_grid_ref_track",
                  "GhosttyResult(*)(GhosttyTerminal, GhosttyPointS, GhosttyTrackedGridRef*)")


def _track_cell(terminal, cell):
    point = ffi.new("GhosttyPointS *")
    point.tag = lib.GHOSTTY_POINT_TAG_SCREEN
    point.value.y, point.value.x = cell
    ref = ffi.new("GhosttyTrackedGridRef *")
    check(_track(terminal._t[0], point[0], ref), "track selection")
    return ref[0]


def _position(ref):
    point = ffi.new("GhosttyPointCoordinate *")
    result = lib.ghostty_tracked_grid_ref_point(ref, lib.GHOSTTY_POINT_TAG_SCREEN, point)
    if result == lib.GHOSTTY_NO_VALUE:
        return None
    check(result, "locate selection")
    return point.y, point.x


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


def _view_change(operation):
    """Finish the outermost mutation before calling observers that may dispose the terminal."""
    @wraps(operation)
    def change(self, *args, **kwargs):
        if self._view_changing:
            return operation(self, *args, **kwargs)
        previous = self.can_copy
        self._view_changing = True
        try:
            result = operation(self, *args, **kwargs)
        finally:
            self._view_changing = False
        if self._attached and self.can_copy != previous and self.on_copy_available:
            self.on_copy_available(self.can_copy)
        if self._attached:
            self.publish()
        return result
    return change


class Viewport(Input):
    """Mixin for a widget with a terminal, cell metrics and refresh()."""

    padding = PADDING
    _notifying_size = False
    _attached = True  # Also used by the render-only view.
    _selection_anchor = None
    extent = None
    on_scroll = None
    on_copy_available = None
    can_copy = False
    _word_anchor = None

    @_view_change
    def clear_selection(self):
        self._selection_anchor = self.extent = self._word_anchor = None
        self._update_copy()

    def _update_copy(self):
        self.can_copy = bool(self.selected_text())

    def _mutate(self, operation, *args):
        """Track selection endpoints through one Ghostty write or reflow."""
        if self.search:
            operation = partial(self.search.mutate, operation)
        if self._selection_anchor is None:
            operation(*args)
            return
        before = self.selected_text()
        screen = self.terminal.get("active_screen", "GhosttyTerminalScreen")
        # Word dragging also needs the bounds of the original word when
        # reversing direction. Borrow no native handles across GUI events.
        points = (self._selection_anchor, self.extent, *(self._word_anchor or ()))
        refs = {}
        moved = None
        try:
            try:
                for cell in points:
                    if cell is not None and cell not in refs:
                        refs[cell] = _track_cell(self.terminal, cell)
            except GhosttyError:
                operation(*args)
            else:
                operation(*args)
                if screen == self.terminal.get("active_screen", "GhosttyTerminalScreen"):
                    try:
                        moved = {cell: _position(ref) for cell, ref in refs.items()}
                    except GhosttyError:
                        pass
        finally:
            for ref in refs.values():
                lib.ghostty_tracked_grid_ref_free(ref)

        if moved is None or None in moved.values():
            self.clear_selection()
            return
        self._selection_anchor = moved[self._selection_anchor]
        self.extent = moved.get(self.extent)
        if self._word_anchor:
            first, last = self._word_anchor
            self._word_anchor = moved[first], moved[last]
        if self.selected_text() != before:
            self.clear_selection()

    @_view_change
    def resize_grid(self, width, height, notify):
        cols = max(1, (width - 2 * self.padding) // self.cw)
        rows = max(1, (height - 2 * self.padding) // self.ch)
        counts = cols, rows
        pixels = self.cw, self.ch
        current = self.terminal.size
        changed = counts != current or pixels != getattr(self, "_pixel_size", None)
        if changed:
            self._mutate(self.terminal.resize, cols, rows, *pixels)
            self._pixel_size = pixels
        if self._notifying_size:
            return changed
        if counts == getattr(self, "_child_size", current) and not self.resize_error:
            return changed

        # A synchronous host may change scale before writing the requested
        # size. Only the outermost caller writes, then checks Ghostty again.
        self._notifying_size = True
        try:
            # Bound feedback from a host that never settles on one grid.
            for _ in range(16):
                try:
                    notify(*counts)
                except Exception:
                    succeeded = False
                else:
                    succeeded = True
                if not self._attached:
                    return True
                latest = self.terminal.size
                if latest != counts:
                    counts = latest
                    continue
                if succeeded:
                    self._child_size = counts
                    self.resize_error = None
                    return True
                break
            self.resize_error = "Terminal resize failed. Input suspended."
            self.retire_input()
        finally:
            self._notifying_size = False
        return True

    @_view_change
    def feed(self, data: bytes):
        """Apply output bytes on the GUI thread, then redraw the viewport."""
        self._mutate(self.terminal.feed, data)
        if self._handle:
            self.check_pointer_mode()
        if self._attached:
            self.refresh()

    def _word_at(self, point):
        row, col = point
        options = init_sized("GhosttyTerminalSelectWordOptions")
        options.ref = self.terminal.ref(col, row, "screen")[0]
        word = init_sized("GhosttySelection")
        native = self.terminal._t[0]
        result = lib.ghostty_terminal_select_word(native, options, word)
        if result == lib.GHOSTTY_NO_VALUE:
            return point, point
        check(result, "select word")

        def position(field):
            ref = ffi.addressof(word[0], field)
            pos = ffi.new("GhosttyPointCoordinate *")
            check(lib.ghostty_terminal_point_from_grid_ref(
                native, ref, lib.GHOSTTY_POINT_TAG_SCREEN, pos), "word position")
            return pos.y, pos.x

        return position("start"), position("end")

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

    @_view_change
    def follow_input(self):
        state = self.scroll_state
        had_selection = self._selection_anchor is not None
        self.clear_selection()
        if state.offset != state.bottom:
            self.scroll_to(state.bottom)
        elif had_selection:
            self.refresh()

    @_view_change
    def select_all(self):
        """Select the active screen including retained history, without scrolling."""
        self._dragging = False
        rows = self.scroll_state.total
        cols, _ = self.terminal.size
        self._word_anchor = None
        if rows and cols:
            self._selection_anchor = (0, 0)
            self.extent = (rows - 1, cols - 1)
            self._update_copy()
        if not rows or not cols or not self.can_copy:
            self.clear_selection()
        self.refresh_selection()

    @_view_change
    def select_at(self, x, y, *, start=False, word=False):
        cols, rows = self.terminal.size
        if not start and self._selection_anchor is None:
            return
        col = min(cols - 1, max(0, x // self.cw))
        row = min(rows - 1, max(0, y // self.ch))
        point = (row + self.scroll_state.offset, col)
        if start:
            self._word_anchor = self._word_at(point) if word else None
            bounds = self._word_anchor or (point, None)
        elif self._word_anchor:
            first, last = self._word_anchor
            left, right = self._word_at(point)
            bounds = min(first, left), max(last, right)
        else:
            bounds = self._selection_anchor, point
        if bounds != (self._selection_anchor, self.extent):
            self._selection_anchor, self.extent = bounds
            self.refresh_selection()
            self._update_copy()

    def selection(self):
        if self._selection_anchor is None or self.extent is None:
            return ()
        return sorted((self._selection_anchor, self.extent))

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
