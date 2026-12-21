"""Paint Ghostty's active grid with Qt. Input and mutations stay outside paintEvent."""
import sys

from ghostty import Terminal
from PySide6.QtGui import QColor, QFontDatabase, QFontMetrics, QPainter
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QApplication, QMessageBox, QWidget

from ._activation import application_active
from .viewport import Viewport, paste_bytes
from .core import BACKGROUND, DARK, MARGIN, resolve_theme, PADDING, ResizeMode, encode_key, snapshot


def default_font():
    font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
    if "Menlo" in QFontDatabase.families():
        font.setFamily("Menlo")
    font.setPixelSize(17)
    return font


class Grid(QWidget, Viewport):
    def owns_keyboard(self):
        return True  # Render-only preview.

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
        if self.resize_grid(self.width(), self.height(), self.grid_resized):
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
                color = QColor(self.theme.cursor)
                if self.owns_keyboard():
                    painter.fillRect(x * self.cw, y * self.ch, 2, self.ch, color)
                else:
                    painter.setPen(color)
                    painter.drawRect(x * self.cw, y * self.ch, self.cw - 1, self.ch - 1)


class TerminalWidget(Grid):
    """Display a caller-owned Terminal. Connect input_bytes to the transport."""

    resize_mode = ResizeMode.PAUSE
    padding_color = QColor(MARGIN)
    input_bytes = Signal(bytes)
    size_changed = Signal(int, int)

    def __init__(self, terminal: Terminal, parent=None):
        super().__init__(terminal, parent)
        self._attached = True
        self._context = None
        self._popup = None
        self._context_press = False
        self._dragging = False
        self._confirming = False
        self._activation_timer = QTimer(self)
        self._activation_timer.setSingleShot(True)
        self._activation_timer.timeout.connect(self.cancel_context)
        QApplication.instance().applicationStateChanged.connect(self._application_changed)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._resize_timer = QTimer(self)
        self._resize_timer.setSingleShot(True)
        self._resize_timer.timeout.connect(self.apply_size)
        terminal.on_reply(self._reply)

    def set_theme(self, theme):
        self.theme = resolve_theme(theme)
        self.padding_color = QColor(self.theme.margin)
        self.refresh()

    def owns_keyboard(self):
        return (self._attached and not self._popup and not self._confirming
                and self.hasFocus() and self.isActiveWindow()
                and not QApplication.activePopupWidget()
                and QApplication.applicationState() == Qt.ApplicationState.ApplicationActive
                and (QApplication.platformName() != "cocoa" or application_active()))

    def _application_changed(self, state):
        if not self._attached:
            return
        if state == Qt.ApplicationState.ApplicationActive:
            self._post_context()
        else:
            self.cancel_context()
            if self._popup:
                self._popup.close()
        self.update()

    def _activate(self):
        if QApplication.platformName() == "cocoa":
            application_active(request=True)
        self.window().activateWindow()
        self.setFocus(Qt.FocusReason.MouseFocusReason)

    def cancel_context(self):
        self._activation_timer.stop()
        self._context = None

    def request_context(self, pos, menu):
        if not self._attached or self._popup or self._context:
            return
        self._dragging = False
        self._context = (self.mapToGlobal(pos), menu)
        self._activation_timer.start(500)
        self._activate()
        self._post_context()

    def _post_context(self):
        if self._context and self.owns_keyboard():
            point, menu = self._context
            self.cancel_context()
            self._popup = menu
            menu.aboutToHide.connect(self._popup_closed)
            self.update()
            menu.popup(point)

    def _popup_closed(self):
        self._popup.aboutToHide.disconnect(self._popup_closed)
        self._popup = None
        # Qt restores pre-popup focus. Explicitly setting focus here would
        # steal it from a pane chosen during dismissal.
        self.update()

    def mouseDoubleClickEvent(self, event):
        self._press(event, word=True)

    def mousePressEvent(self, event):
        self._press(event)

    def _press(self, event, word=False):
        self.cancel_context()
        self._dragging = False
        left = event.button() == Qt.MouseButton.LeftButton
        context = (event.button() == Qt.MouseButton.RightButton or
                   (sys.platform == "darwin" and left and
                    bool(event.modifiers() & Qt.KeyboardModifier.MetaModifier)))
        self._context_press = context and self.contextMenuPolicy() == Qt.ContextMenuPolicy.CustomContextMenu
        if context:
            if self._context_press:
                self.customContextMenuRequested.emit(event.position().toPoint())
            else:
                self._activate()
        elif left:
            self._activate()
            self._dragging = True
            point = event.position().toPoint()
            self.select_at(point.x() - self.padding, point.y() - self.padding, start=True, word=word)

    def mouseMoveEvent(self, event):
        if self._dragging and event.buttons() & Qt.MouseButton.LeftButton:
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
            self._confirming = True
            self.update()
            try:
                result = QMessageBox.question(
                    self, "Paste into terminal", "This paste may run commands. Continue?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No)
                return self._attached and result == QMessageBox.StandardButton.Yes
            finally:
                self._confirming = False
                if self._attached:
                    self.update()

        data = paste_bytes(self.terminal, QApplication.clipboard().text(), confirm)
        if data:
            self.follow_input()
            self.input_bytes.emit(data)

    def _reply(self, data):
        # CFFI expects a void callback, whereas Signal.emit returns a bool.
        self.input_bytes.emit(data)

    def resizeEvent(self, event):
        # Read the latest bounds on each tick, even during continuous drags.
        if self.resize_mode is ResizeMode.PAUSE or not self._resize_timer.isActive():
            self._resize_timer.start(self.resize_mode.delay)

    def grid_resized(self, cols, rows):
        self.size_changed.emit(cols, rows)

    def detach(self):
        """Stop pending callbacks before closing the caller-owned terminal."""
        self._attached = False
        self.cancel_context()
        if self._popup:
            self._popup.close()
        self.on_scroll = self.on_copy_available = None
        self._resize_timer.stop()
        self.terminal.on_reply(None)

    def event(self, event):
        kind = event.type()
        if kind == event.Type.ContextMenu and self._context_press and event.reason() == event.Reason.Mouse:
            self._context_press = False
            return True
        if kind in (event.Type.FocusIn, event.Type.FocusOut, event.Type.WindowActivate,
                    event.Type.WindowDeactivate, event.Type.Hide) and hasattr(self, "_attached"):
            if kind in (event.Type.FocusOut, event.Type.WindowDeactivate, event.Type.Hide):
                self.cancel_context()
            elif self._context:
                QTimer.singleShot(0, self, self._post_context)
            self.update()
        if kind == event.Type.KeyPress and (self._popup or self._confirming or not self._attached):
            return True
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
        if event.modifiers() == shortcut and key in (keys.Key_A, keys.Key_C, keys.Key_V):
            if key == keys.Key_A:
                self.select_all()
            elif key == keys.Key_C:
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
