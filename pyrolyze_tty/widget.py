"""Paint Ghostty's active grid with Qt. Input and mutations stay outside paintEvent."""
import sys

from ghostty import Terminal
from PySide6.QtGui import QColor, QFontDatabase, QFontMetrics, QPainter
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QApplication, QMessageBox, QWidget

from .viewport import Viewport, paste_bytes
from .core import BACKGROUND, DARK, MARGIN, resolve_theme, PADDING, ResizeMode, encode_key, resize, snapshot


def default_font():
    font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
    if "Menlo" in QFontDatabase.families():
        font.setFamily("Menlo")
    font.setPixelSize(17)
    return font


class Grid(QWidget, Viewport):
    theme = DARK
    padding = PADDING
    padding_color = QColor(BACKGROUND)

    def __init__(self, terminal, parent=None):
        super().__init__(parent)
        self.setWindowTitle("pyrolyze-tty")
        self.terminal = terminal
        font = default_font()
        self._set_metrics(font)
        cols, rows = terminal.size
        self.resize(cols * self.cw + 2 * self.padding, rows * self.ch + 2 * self.padding)
        self.refresh()

    def _set_metrics(self, font):
        self.setFont(font)
        metrics = QFontMetrics(font)
        self.cw = metrics.horizontalAdvance("M")
        self.ch = metrics.height() + 4
        self.baseline = metrics.ascent() + 2

    def set_font_family(self, family):
        font = self.font()
        font.setFamily(family)
        self._set_metrics(font)
        self.apply_size()
        self.update()

    def refresh(self):
        self.cells, self.cursor = snapshot(self.terminal, self.theme)
        if self.on_scroll:
            self.on_scroll(self.scroll_state)
        self.refresh_selection()

    def refresh_selection(self):
        self.spans = self.highlight()
        self.update()

    def resizeEvent(self, event):
        self.apply_size()

    def apply_size(self):
        if resize(self.terminal, self.width(), self.height(), self.cw, self.ch, self.grid_resized):
            self.anchor = self.extent = None
            self.refresh()

    def grid_resized(self, cols, rows):
        """Hook for an attached transport."""

    def paintEvent(self, event):
        with QPainter(self) as painter:
            painter.fillRect(self.rect(), self.padding_color)
            painter.translate(self.padding, self.padding)
            cols, rows = self.terminal.size
            painter.setClipRect(0, 0, cols * self.cw, rows * self.ch)
            painter.fillRect(0, 0, cols * self.cw, rows * self.ch, QColor(self.theme.background))
            for x, y, _, _, bg, _ in self.cells:
                if bg != self.theme.background:
                    painter.fillRect(x * self.cw, y * self.ch, self.cw, self.ch, QColor(bg))
            for x, y, width in self.spans:
                painter.fillRect(x, y, width, self.ch, QColor(self.theme.selection))
            font = self.font()
            for x, y, text, fg, _, bold in self.cells:
                if text:
                    font.setBold(bold)
                    painter.setFont(font)
                    painter.setPen(QColor(fg))
                    painter.drawText(x * self.cw, y * self.ch + self.baseline, text)
            if self.cursor is not None:
                x, y = self.cursor
                painter.fillRect(x * self.cw, y * self.ch, 2, self.ch, QColor(self.theme.cursor))


class TerminalWidget(Grid):
    """Display a caller-owned Terminal. Connect input_bytes to the transport."""

    resize_mode = ResizeMode.PAUSE
    padding_color = QColor(MARGIN)
    input_bytes = Signal(bytes)
    size_changed = Signal(int, int)

    def __init__(self, terminal: Terminal, parent=None):
        super().__init__(terminal, parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._resize_timer = QTimer(self)
        self._resize_timer.setSingleShot(True)
        self._resize_timer.timeout.connect(self.apply_size)
        terminal.on_reply(self._reply)

    def set_theme(self, theme):
        self.theme = resolve_theme(theme)
        self.padding_color = QColor(self.theme.margin)
        self.refresh()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            point = event.position().toPoint()
            self.select_at(point.x() - self.padding, point.y() - self.padding, start=True)

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.MouseButton.LeftButton:
            point = event.position().toPoint()
            self.select_at(point.x() - self.padding, point.y() - self.padding)

    def wheelEvent(self, event):
        delta = event.pixelDelta().y() or event.angleDelta().y()
        if delta:
            self.scroll_by(-max(1, abs(delta) // 40) if delta > 0 else max(1, abs(delta) // 40))
            event.accept()

    def copy(self):
        text = self.selected_text()
        if text:
            QApplication.clipboard().setText(text)

    def paste(self):
        def confirm():
            return QMessageBox.question(self, "Paste into terminal",
                "This paste may run commands. Continue?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes

        data = paste_bytes(self.terminal, QApplication.clipboard().text(), confirm)
        if data:
            self.follow_input()
            self.input_bytes.emit(data)

    def _reply(self, data):
        # CFFI expects a void callback, whereas Signal.emit returns a bool.
        self.input_bytes.emit(data)

    def feed(self, data: bytes):
        """Apply output bytes on the Qt GUI thread."""
        self.anchor = self.extent = None
        self.terminal.feed(data)
        self.refresh()

    def resizeEvent(self, event):
        # Read the latest bounds on each tick, even during continuous drags.
        if self.resize_mode is ResizeMode.PAUSE or not self._resize_timer.isActive():
            self._resize_timer.start(self.resize_mode.delay)

    def grid_resized(self, cols, rows):
        self.size_changed.emit(cols, rows)

    def detach(self):
        """Stop pending callbacks before closing the caller-owned terminal."""
        self.on_scroll = None
        self._resize_timer.stop()
        self.terminal.on_reply(None)

    def event(self, event):
        # QWidget normally consumes Tab for focus traversal.
        if event.type() == event.Type.KeyPress and event.key() == Qt.Key.Key_Tab:
            self.follow_input()
            self.input_bytes.emit(b"\t")
            return True
        return super().event(event)

    def keyPressEvent(self, event):
        key = event.key()
        keys = Qt.Key
        control = Qt.KeyboardModifier.MetaModifier if sys.platform == "darwin" else Qt.KeyboardModifier.ControlModifier
        shortcut = Qt.KeyboardModifier.ControlModifier
        if sys.platform != "darwin":
            shortcut |= Qt.KeyboardModifier.ShiftModifier
        if event.modifiers() == shortcut and key in (keys.Key_C, keys.Key_V):
            if key == keys.Key_C:
                self.copy()
            else:
                self.paste()
            return
        if event.modifiers() == Qt.KeyboardModifier.ShiftModifier and key in (keys.Key_PageUp, keys.Key_PageDown):
            self.scroll_by(self.terminal.size[1] * (-1 if key == keys.Key_PageUp else 1))
            return
        names = {keys.Key_Up: "Up", keys.Key_Down: "Down", keys.Key_Right: "Right",
                 keys.Key_Left: "Left", keys.Key_Return: "Return", keys.Key_Enter: "Enter",
                 keys.Key_Backspace: "BackSpace", keys.Key_Escape: "Escape", keys.Key_Delete: "Delete"}
        name = chr(key) if keys.Key_A <= key <= keys.Key_Z else names.get(key, "")
        data = encode_key(self.terminal, name, event.text(), bool(event.modifiers() & control))
        if data:
            self.follow_input()
            self.input_bytes.emit(data)
