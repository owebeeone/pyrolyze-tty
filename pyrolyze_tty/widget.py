"""Paint Ghostty's active grid with Qt. Input and mutations stay outside paintEvent."""
import sys

from pyghostty import Terminal
from pyghostty._ffi import check, ffi, lib
from PySide6.QtGui import QColor, QFontDatabase, QFontMetrics, QPainter
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QWidget


def palette():
    colors = ffi.new("GhosttyColorRgb[256]")
    lib.ghostty_color_palette_default(colors)
    return [QColor(c.r, c.g, c.b) for c in colors]


PALETTE = palette()
BACKGROUND = QColor("#101620")
FOREGROUND = QColor("#e7edf5")
CURSOR = QColor("#70e1c0")


def color(spec, default):
    if spec is None:
        return default
    kind, value = spec
    return PALETTE[value] if kind == "palette" else QColor(*value)


def snapshot(terminal):
    # Copy while references are valid. No native grid refs survive a mutation.
    cols, rows = terminal.size
    buf = ffi.new("uint32_t[32]")
    length = ffi.new("size_t *")
    cells = []
    for y in range(rows):
        for x in range(cols):
            ref = terminal.ref(x, y)
            check(lib.ghostty_grid_ref_graphemes(ref, buf, len(buf), length), "graphemes")
            text = "".join(chr(buf[i]) for i in range(length[0]))
            style = terminal.style(x, y)
            fg = color(style["fg"], FOREGROUND)
            bg = color(style["bg"], BACKGROUND)
            if style["inverse"]:
                fg, bg = bg, fg
            if text or bg != BACKGROUND:
                cells.append((x, y, text, fg, bg, style["bold"]))
    cursor = terminal.cursor if terminal.get("cursor_visible", "bool") else None
    return cells, cursor


class Grid(QWidget):
    padding = 24
    padding_color = BACKGROUND

    def __init__(self, terminal, parent=None):
        super().__init__(parent)
        self.setWindowTitle("pyrolyze-tty")
        self.terminal = terminal
        font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        if "Menlo" in QFontDatabase.families():
            font.setFamily("Menlo")
        font.setPixelSize(17)
        self.setFont(font)
        metrics = QFontMetrics(font)
        self.cw = metrics.horizontalAdvance("M")
        self.ch = metrics.height() + 4
        self.baseline = metrics.ascent() + 2
        cols, rows = terminal.size
        self.resize(cols * self.cw + 2 * self.padding, rows * self.ch + 2 * self.padding)
        self.refresh()

    def refresh(self):
        self.cells, self.cursor = snapshot(self.terminal)
        self.update()

    def resizeEvent(self, event):
        self.apply_size()

    def apply_size(self):
        cols = max(1, (self.width() - 2 * self.padding) // self.cw)
        rows = max(1, (self.height() - 2 * self.padding) // self.ch)
        if (cols, rows) != self.terminal.size:
            self.terminal.resize(cols, rows, self.cw, self.ch)
            self.grid_resized(cols, rows)
            self.refresh()

    def grid_resized(self, cols, rows):
        """Hook for an attached transport."""

    def paintEvent(self, event):
        with QPainter(self) as painter:
            painter.fillRect(self.rect(), self.padding_color)
            painter.translate(self.padding, self.padding)
            cols, rows = self.terminal.size
            painter.setClipRect(0, 0, cols * self.cw, rows * self.ch)
            painter.fillRect(0, 0, cols * self.cw, rows * self.ch, BACKGROUND)
            for x, y, _, _, bg, _ in self.cells:
                if bg != BACKGROUND:
                    painter.fillRect(x * self.cw, y * self.ch, self.cw, self.ch, bg)
            font = self.font()
            for x, y, text, fg, _, bold in self.cells:
                if text:
                    font.setBold(bold)
                    painter.setFont(font)
                    painter.setPen(fg)
                    painter.drawText(x * self.cw, y * self.ch + self.baseline, text)
            if self.cursor is not None:
                x, y = self.cursor
                painter.fillRect(x * self.cw, y * self.ch, 2, self.ch, CURSOR)


class TerminalWidget(Grid):
    """Display a caller-owned Terminal. Connect input_bytes to the transport."""

    padding_color = QColor("#ab714e")
    input_bytes = Signal(bytes)
    size_changed = Signal(int, int)

    def __init__(self, terminal: Terminal, parent=None):
        super().__init__(terminal, parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._resize_timer = QTimer(self)
        self._resize_timer.setSingleShot(True)
        self._resize_timer.timeout.connect(self.apply_size)
        terminal.on_reply(self._reply)

    def _reply(self, data):
        # CFFI expects a void callback, whereas Signal.emit returns a bool.
        self.input_bytes.emit(data)

    def feed(self, data: bytes):
        """Apply output bytes on the Qt GUI thread."""
        self.terminal.feed(data)
        self.refresh()

    def resizeEvent(self, event):
        # Keep the old grid and PTY in sync until the drag settles.
        self._resize_timer.start(60)

    def grid_resized(self, cols, rows):
        self.size_changed.emit(cols, rows)

    def detach(self):
        """Stop pending callbacks before closing the caller-owned terminal."""
        self._resize_timer.stop()
        self.terminal.on_reply(None)

    def event(self, event):
        # QWidget normally consumes Tab for focus traversal.
        if event.type() == event.Type.KeyPress and event.key() == Qt.Key.Key_Tab:
            self.input_bytes.emit(b"\t")
            return True
        return super().event(event)

    def keyPressEvent(self, event):
        key = event.key()
        keys = Qt.Key
        control = Qt.KeyboardModifier.MetaModifier if sys.platform == "darwin" else Qt.KeyboardModifier.ControlModifier
        arrows = {keys.Key_Up: "A", keys.Key_Down: "B", keys.Key_Right: "C", keys.Key_Left: "D"}
        special = {keys.Key_Return: "\r", keys.Key_Enter: "\r", keys.Key_Backspace: "\x7f",
                   keys.Key_Escape: "\x1b", keys.Key_Delete: "\x1b[3~"}
        if event.modifiers() & control and keys.Key_A <= key <= keys.Key_Z:
            self.input_bytes.emit(bytes([key - keys.Key_A + 1]))
        elif key in arrows:
            prefix = "\x1bO" if self.terminal.mode(1) else "\x1b["
            self.input_bytes.emit((prefix + arrows[key]).encode())
        else:
            self.input_bytes.emit(special.get(key, event.text()).encode())
