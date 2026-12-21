"""Paint Ghostty's active grid with Qt. Input and mutations stay outside paintEvent."""
import sys

from ghostty import Terminal
from PySide6.QtGui import QColor, QFontDatabase, QFontMetrics, QPainter
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QApplication, QMessageBox, QWidget

from ._repeat import Repeat
from ._activation import application_active
from .controller import ALT, CTRL, SHIFT, SUPER, Chord
from .viewport import Viewport, paste_bytes
from .core import BACKGROUND, DARK, MARGIN, resolve_theme, ResizeMode, snapshot
from .geometry import NativeGeometry


def _mods(event):
    flags = event.modifiers()
    k = Qt.KeyboardModifier
    mods = SHIFT if flags & k.ShiftModifier else 0
    if flags & k.AltModifier:
        mods |= ALT
    if flags & k.ControlModifier:
        mods |= SUPER if sys.platform == "darwin" else CTRL
    if flags & k.MetaModifier:
        mods |= CTRL if sys.platform == "darwin" else SUPER
    return mods


_KEY_NAMES = {getattr(Qt.Key, "Key_" + key): key for key in (
    "Up", "Down", "Right", "Left", "Home", "End", "PageUp", "PageDown", "Tab",
    "Escape", "Backspace", "Insert", "Delete", "Enter", *(f"F{i}" for i in range(1, 13)))}
_KEY_NAMES.update({Qt.Key.Key_Return: "Enter", Qt.Key.Key_Backtab: "Tab", Qt.Key.Key_Plus: "="})


def _chord(event):
    key = event.key()
    name = _KEY_NAMES.get(key, chr(key) if 32 <= key < 127 else "")
    return Chord(name, _mods(event))


def default_font():
    font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
    if "Menlo" in QFontDatabase.families():
        font.setFamily("Menlo")
    font.setPixelSize(17)
    return font


class Grid(QWidget, NativeGeometry, Viewport):
    def owns_keyboard(self):
        return True  # Render-only preview.

    theme = DARK
    padding_color = QColor(BACKGROUND)

    def __init__(self, terminal, parent=None):
        super().__init__(parent)
        self.setWindowTitle("pyrolyze-tty")
        self.terminal = terminal
        self._init_geometry(default_font().family())
        self.resize(*self._bounds)
        self.refresh()

    def _measure_font(self, family, pixels):
        font = default_font()
        font.setFamily(family)
        font.setPixelSize(pixels)
        measured = QFontMetrics(font, self)
        return font, measured.horizontalAdvance("M"), measured.height(), measured.ascent()

    def _install_font(self, font):
        self.setFont(font)

    @property
    def baseline(self):
        return self.metrics.baseline

    def _latest_bounds(self):
        return self.width(), self.height()

    def _cancel_resize(self):
        """The preview has no pending timers."""

    def refresh(self):
        if not self._attached:
            return
        self.cells, self.cursor = snapshot(self.terminal, self.theme)
        if self.search:
            self.cells = self.search.project(self.cells, self.scroll_state)
        self.refresh_selection()
        if self.on_scroll:
            self.on_scroll(self.scroll_state)
        self.publish()

    def refresh_selection(self):
        self.spans = self.highlight()
        self.update()

    def resizeEvent(self, event):
        self.apply_size()

    def paintEvent(self, event):
        if not self._attached:
            return  # A queued update may outlive the caller-owned terminal.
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
            if self.search:
                for x,y,fg in getattr(self.search, "underlines", ()):
                    painter.fillRect(x*self.cw,(y+1)*self.ch-2,self.cw,1,QColor(fg or self.theme.foreground))
                for y,a,b in getattr(self.search, "outlines", ()):
                    painter.setPen(QColor(self.theme.cursor))
                    painter.drawRect(a*self.cw,y*self.ch,(b-a)*self.cw-1,self.ch-1)
                if self.search.diagnostic:
                    painter.setPen(QColor(self.theme.foreground))
                    painter.drawText(2,self.height()-2*self.padding-3,self.search.diagnostic)
            if self.cursor is not None:
                x, y = self.cursor
                color = QColor(self.theme.cursor)
                if self.owns_keyboard():
                    painter.fillRect(x * self.cw, y * self.ch, 2, self.ch, color)
                else:
                    painter.setPen(color)
                    painter.drawRect(x * self.cw, y * self.ch, self.cw - 1, self.ch - 1)
            if self.resize_error:
                painter.resetTransform()
                painter.setClipping(False)
                painter.fillRect(0, 0, self.width(), self.ch, QColor("#822323"))
                painter.setPen(QColor("white"))
                painter.drawText(3, self.baseline, self.resize_error)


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
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_InputMethodEnabled)
        self._repeat = Repeat()
        self._release_timer = QTimer(self)
        self._release_timer.setSingleShot(True)
        self._release_timer.timeout.connect(self._finish_release)
        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.timeout.connect(lambda: self.search.tick() if self._attached else None)
        self._start_input()
        self.refresh()
        terminal.on_reply(self._send)

    def set_theme(self, theme):
        self.theme = resolve_theme(theme)
        self.padding_color = QColor(self.theme.margin if self.padding else self.theme.background)
        self.refresh()

    def owns_keyboard(self):
        return (self._attached and not self._popup and not self._confirming
                and self.hasFocus() and self.isActiveWindow()
                and not QApplication.activePopupWidget()
                and QApplication.applicationState() == Qt.ApplicationState.ApplicationActive
                and (QApplication.platformName() != "cocoa" or application_active()))

    def wake_search(self):
        if not self._search_timer.isActive():
            self._search_timer.start(8)

    def delay_click(self, callback):
        QTimer.singleShot(QApplication.doubleClickInterval(),self,callback)

    def copy_address(self, text):
        QApplication.clipboard().setText(text)

    def open_address(self, text):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        return QDesktopServices.openUrl(QUrl(text,QUrl.ParsingMode.StrictMode))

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
        self.publish()

    def _activate(self):
        if QApplication.platformName() == "cocoa":
            application_active(request=True)
        self.window().activateWindow()
        self.setFocus(Qt.FocusReason.MouseFocusReason)

    def cancel_context(self):
        self._activation_timer.stop()
        self._context = None

    def dismiss_menu(self):
        if self._popup:
            self._popup.close()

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
            owner = self._handle
            self.retire_input()
            if not self._attached or self._handle is not owner:
                return
            self._popup = menu
            menu.aboutToHide.connect(self._popup_closed)
            self.update()
            menu.popup(point)
            self.publish()

    def _popup_closed(self):
        self._popup.aboutToHide.disconnect(self._popup_closed)
        self._popup = None
        # Qt restores pre-popup focus. Explicitly setting focus here would
        # steal it from a pane chosen during dismissal.
        self.update()
        QTimer.singleShot(0, self, self.publish)

    def mouseDoubleClickEvent(self, event):
        self._press(event, word=True)

    def mousePressEvent(self, event):
        self._press(event)

    def _point(self, event):
        point = event.position().toPoint()
        return point.x() - self.padding, point.y() - self.padding

    def _press(self, event, word=False):
        if not self._attached:
            return
        self.cancel_context()
        self._context_press = False
        button = {Qt.MouseButton.LeftButton: 1, Qt.MouseButton.RightButton: 2,
                  Qt.MouseButton.MiddleButton: 3}.get(event.button())
        if not button:
            return
        mods = _mods(event)
        if sys.platform == "darwin" and button == 1 and mods & CTRL:
            button = 2
            mods &= ~CTRL
        x, y = self._point(event)
        if self._inside(x, y):
            epoch = self._epoch
            self._activate()
            if not self._attached or epoch != self._epoch:
                return
            if self.pointer_press(button, x, y, mods, physical=event.button(), word=word):
                self._context_press = button == 2
                return
        if button == 2:
            self._context_press = self.contextMenuPolicy() == Qt.ContextMenuPolicy.CustomContextMenu
            if self._context_press:
                self.customContextMenuRequested.emit(event.position().toPoint())
            elif not self._inside(x, y):
                self._activate()
        elif button == 1 and self._inside(x, y):
            self._dragging = True
            self.select_at(x, y, start=True, word=word)

    def mouseMoveEvent(self, event):
        self.pointer_move(*self._point(event), _mods(event))

    def mouseReleaseEvent(self, event):
        self.pointer_release(event.button(), *self._point(event), _mods(event))

    def wheelEvent(self, event):
        delta = event.pixelDelta().y() or event.angleDelta().y()
        self.pointer_scroll(*self._point(event), delta, _mods(event), max(1, abs(delta) // 40))
        event.accept()

    def copy(self):
        text = self.selected_text()
        if text:
            QApplication.clipboard().setText(text)

    def paste(self):
        self.paste_action()

    def owns_paste(self, source):
        return self.owns_keyboard() or (source == "menu" and self._popup is not None and self.isActiveWindow())

    def paste_action(self):
        owner = self._handle
        if not owner or self._confirming or self.resize_error:
            return False

        def confirm():
            self.retire_input()
            self._confirming = True
            self.update()
            try:
                result = QMessageBox.question(
                    self, "Paste into terminal", "This paste may run commands. Continue?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No)
                return (self._attached and self._handle is owner and self.isActiveWindow()
                        and self.window().focusWidget() is self and result == QMessageBox.StandardButton.Yes)
            finally:
                self._confirming = False
                if self._attached:
                    self.update()

        epoch = self._epoch
        focused = self.hasFocus()
        text = QApplication.clipboard().text()
        if self._handle is not owner or epoch != self._epoch or (focused and not self.hasFocus()):
            return False
        data = paste_bytes(self.terminal, text, confirm)
        if data and self._handle is owner:
            return self._user_input(data)
        return False

    def _send(self, data):
        # CFFI expects a void callback, whereas Signal.emit returns a bool.
        if not self.resize_error:
            self.input_bytes.emit(data)

    def resizeEvent(self, event):
        self.request_resize(self.width(), self.height())

    def _schedule_resize(self, delay, revision):
        self._pending = lambda: self._flush_resize(revision)
        self._resize_timer.timeout.connect(self._pending)
        self._resize_timer.start(delay)

    def _cancel_resize(self):
        if self._pending is not None:
            self._resize_timer.stop()
            self._resize_timer.timeout.disconnect(self._pending)
            self._pending = None

    def grid_resized(self, cols, rows):
        # A Python exception in a Qt signal handler does not propagate back.
        # Run the fallible child call first, then notify existing observers.
        super().grid_resized(cols, rows)
        if self._attached and self.terminal.size == (cols, rows):
            self.size_changed.emit(cols, rows)

    def detach(self):
        """Stop pending callbacks before closing the caller-owned terminal."""
        if not self._attached:
            return
        self._attached = False
        self._repeat.stop()
        self._release_timer.stop()
        self._search_timer.stop()
        self._stop_input()
        self.cancel_context()
        if self._popup:
            self._popup.close()
        self.on_scroll = self.on_copy_available = None
        self.on_resize = None
        self._invalidate_geometry()
        self.terminal.on_reply(None)

    def _finish_release(self):
        self._release_timer.stop()
        physical, _, epoch = self._pending_key
        if self._attached and epoch == self._epoch:
            self.key_input(physical, None, release=True)

    def _x_repeat(self, event, physical):
        # X11 may split an unmarked auto-repeat pair across event loop turns.
        # Both native events carry the same keycode and server timestamp.
        press = event.type() == event.Type.KeyPress
        if self._release_timer.isActive():
            if press and self._pending_key[:2] == (physical, event.timestamp()):
                self._release_timer.stop()
                return True
            epoch = self._epoch
            self._finish_release()
            if epoch != self._epoch or not self._attached:
                return None
        if not press:
            self._pending_key = physical, event.timestamp(), self._epoch
            self._release_timer.start(5)
            return True
        return False

    def event(self, event):
        kind = event.type()
        if kind == event.Type.DevicePixelRatioChange and self._attached and hasattr(self, "_resize_timer"):
            self.set_font_family(self._family)
        if kind == event.Type.ContextMenu and self._context_press and event.reason() == event.Reason.Mouse:
            self._context_press = False
            return True
        if kind in (event.Type.FocusIn, event.Type.FocusOut, event.Type.WindowActivate,
                    event.Type.WindowDeactivate, event.Type.Hide) and hasattr(self, "_repeat"):
            if kind in (event.Type.FocusOut, event.Type.WindowDeactivate, event.Type.Hide):
                self.cancel_context()
                if self._attached:
                    self._repeat.stop()
                    self.retire_input()
            elif kind == event.Type.FocusIn and self._attached:
                self._repeat.start()
            if self._context:
                QTimer.singleShot(0, self, self._post_context)
            self.update()
            self.publish()
        if kind in (event.Type.KeyPress, event.Type.KeyRelease, event.Type.ShortcutOverride):
            if not self._attached or self._popup or self._confirming or not self.hasFocus():
                return True
            chord = _chord(event)
            if kind == event.Type.ShortcutOverride:
                if self._handle and chord in self._handle.keymap:
                    event.accept()
                    return True
                return super().event(event)
            # Tab also goes through this path before QWidget focus traversal.
            physical = event.nativeScanCode() or event.nativeVirtualKey() or event.key()
            text = event.text()
            if text and text.isprintable() and (event.modifiers() & Qt.KeyboardModifier.GroupSwitchModifier
                                                or chord.mods & (CTRL | ALT) == CTRL | ALT):
                if kind == event.Type.KeyPress:
                    self._user_input(text.encode())
            else:
                repeat = event.isAutoRepeat()
                if event.timestamp() and QApplication.platformName() == "xcb" and not repeat:
                    repeat = self._x_repeat(event, physical)
                    if repeat is None:
                        return True
                if kind == event.Type.KeyPress:
                    repeat |= self._repeat.consume(event.nativeVirtualKey())
                self.key_input(physical, chord, text, repeat=repeat,
                               release=kind == event.Type.KeyRelease)
            return True
        return super().event(event)

    def inputMethodEvent(self, event):
        if self.owns_keyboard() and event.commitString():
            self._user_input(event.commitString().encode())
        event.accept()
