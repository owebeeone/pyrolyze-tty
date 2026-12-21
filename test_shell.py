import shutil
import subprocess
import sys
import time
import unittest
from importlib.util import find_spec

if not find_spec("pyrolyze_qt6") or not find_spec("PySide6"):
    raise unittest.SkipTest("Qt extra not installed")

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QScrollBar

from pyrolyze_tty import Terminal, TerminalWidget
from pyrolyze_tty.qt_app import session

from pyrolyze_tty.core import ResizeMode

WINDOWS = sys.platform == "win32"


def wait_until(condition):
    deadline = time.monotonic() + 12
    while not condition():
        if time.monotonic() > deadline:
            raise AssertionError("Timed out waiting for terminal state")
        QTest.qWait(25)


def enter(grid, command):
    QTest.keyClicks(grid, command)
    QTest.keyClick(grid, Qt.Key.Key_Return)


class ShellTest(unittest.TestCase):
    def test_reentrant_child_resize(self):
        from pyrolyze_tty.controller import Config
        app = QApplication.instance() or QApplication([])
        for order in ("write_first", "write_last", "obsolete_failure"):
            with self.subTest(order=order), Terminal(cols=40, rows=12) as terminal:
                grid = TerminalWidget(terminal)
                attempts, notifications, writes = [], [], []
                grid.size_changed.connect(lambda *size: notifications.append(size))

                def resize(cols, rows):
                    attempts.append((cols, rows))
                    if len(attempts) == 1:
                        if order == "write_first":
                            writes.append((cols, rows))
                        grid.configure_controller(Config())
                        if order == "obsolete_failure":
                            raise OSError("superseded")
                        if order == "write_first":
                            return
                    writes.append((cols, rows))

                grid.on_resize = resize
                try:
                    grid.configure_controller(Config(font_scale=15))
                    self.assertEqual(len(attempts), 2)
                    self.assertEqual(attempts[-1], (40, 12))
                    self.assertEqual(notifications, [(40, 12)])
                    self.assertEqual(writes[-1], terminal.size)
                    self.assertEqual(grid._child_size, terminal.size)
                    self.assertIsNone(grid.resize_error)
                    grid.apply_size()
                    self.assertEqual(len(attempts), 2)
                finally:
                    grid.detach()
                    grid.close()

    def test_scale_geometry_and_handoff(self):
        from unittest.mock import patch
        from PySide6.QtCore import QPoint
        from pyrolyze_tty.controller import Action, Command, Config, Result
        app = QApplication.instance() or QApplication([])
        with Terminal(cols=42, rows=12) as terminal:
            grid = TerminalWidget(terminal)
            grid.show()
            grid.activateWindow()
            grid.setFocus()
            sent, resized = [], []
            grid.input_bytes.connect(sent.append)
            grid.on_resize = lambda *counts: resized.append(counts)
            try:
                wait_until(grid.owns_keyboard)
                initial = grid.metrics
                self.assertEqual((initial.padding, initial.font_pixels, initial.spacing), (24, 17, 4))
                shortcut = Qt.KeyboardModifier.ControlModifier
                key = Qt.Key.Key_Equal
                if sys.platform != "darwin":
                    shortcut |= Qt.KeyboardModifier.ShiftModifier
                    key = Qt.Key.Key_Plus
                QTest.keyClick(grid, key, shortcut)
                self.assertEqual(grid.scales.font_scale, 10.5)
                QTest.keyClick(grid, Qt.Key.Key_0, shortcut)
                self.assertEqual(grid.metrics, initial)
                self.assertFalse(sent)
                grid.feed(b"\x1b[41mA\x1b[42mB\x1b[0m")
                handle = grid.bind_controller("A", lambda _: None)
                for scale, font_scale, padding, pixels in ((0.7, 5, 17, 9), (1.5, 15, 36, 26), (1.05, 10.5, 25, 18)):
                    handle.configure(Config(scale=scale, font_scale=font_scale))
                    self.assertEqual((grid.padding, grid.font().pixelSize()), (padding, pixels))
                    cols, rows = terminal.size
                    self.assertEqual((cols, rows), ((grid.width() - padding * 2) // grid.cw,
                                                    (grid.height() - padding * 2) // grid.ch))
                    grid.clear_selection()
                    grid.refresh_selection()
                    capture = grid.grab().toImage()
                    dpr = capture.devicePixelRatio()
                    for column, glyph in enumerate("AB"):
                        x = padding + column * grid.cw
                        color = capture.pixelColor(round(x * dpr), round(padding * dpr)).name()
                        self.assertEqual(color, grid.cells[column][4])
                        center = QPoint(x + grid.cw // 2, padding + grid.ch // 2)
                        QTest.mousePress(grid, Qt.MouseButton.LeftButton, pos=center)
                        QTest.mouseMove(grid, center + QPoint(1, 0))
                        QTest.mouseRelease(grid, Qt.MouseButton.LeftButton, pos=center)
                        self.assertEqual(grid.selected_text(), glyph)
                    for point in (QPoint(padding - 1, padding), QPoint(padding, padding - 1),
                                  QPoint(padding + cols * grid.cw, padding),
                                  QPoint(padding, padding + rows * grid.ch)):
                        QTest.mouseClick(grid, Qt.MouseButton.LeftButton, pos=point)
                        self.assertEqual(grid.selected_text(), "B")
                resized.clear()
                grid.resize(grid.width() + 90, grid.height() + 30)
                stale = grid._pending
                handle.close()
                self.assertEqual(grid.scales, (1.05, 10.5))
                handle = grid.bind_controller("B", lambda _: None, Config(scale=1.2, font_scale=13))
                stale()
                QTest.qWait(60)
                self.assertEqual(resized, [terminal.size])
                self.assertEqual(grid.selected_text(), "B")
                resized.clear()
                grid.resize(grid.width() + 80, grid.height())
                handle.close()
                wait_until(lambda: bool(resized))
                self.assertEqual(resized, [terminal.size])
                self.assertEqual(grid.scales, (1.2, 13))
                with patch.object(grid, "_measure_font", return_value=(None, 0, 0, 0)):
                    self.assertIs(grid.configure_controller(Config(family="missing")), Result.INVALID)
                resized.clear()
                grid.resize(grid.width() + 80, grid.height())
                stale = grid._pending
                grid.detach()
                stale()
                QTest.qWait(60)
                self.assertFalse(resized)
            finally:
                grid.detach()
                grid.close()

    def test_scale_pixel_refresh_and_resize_failure(self):
        from unittest.mock import patch
        from pyrolyze_tty.controller import Action, Command, Config, Result
        app = QApplication.instance() or QApplication([])
        with Terminal(cols=30, rows=8) as terminal:
            grid = TerminalWidget(terminal)
            grid.show()
            sent, resized = [], []
            grid.input_bytes.connect(sent.append)
            grid.on_resize = lambda *counts: resized.append(counts)
            try:
                grid.feed(b"one two")
                grid.select_at(0, 0, start=True, word=True)
                metrics, _ = grid._prepare_metrics(grid._scale_state.bases(Config(font_scale=15)), None)
                grid.resize(48 + 30 * metrics.cw, 48 + 8 * metrics.ch)
                with patch.object(terminal, "resize", wraps=terminal.resize) as resize:
                    grid.configure_controller(Config(font_scale=15))
                    resize.assert_called_once_with(30, 8, metrics.cw, metrics.ch)
                self.assertFalse(resized)
                self.assertEqual(grid.selected_text(), "one")

                def fail(cols, rows):
                    self.assertEqual(terminal.size, (cols, rows))
                    raise OSError("child unavailable")

                grid.on_resize = fail
                grid.resize(grid.width() + grid.cw, grid.height())
                wait_until(lambda: bool(grid.resize_error))
                self.assertEqual(grid.grab().toImage().pixelColor(0, 0).name(), "#822323")
                grid._user_input(b"x")
                grid.feed(b"\x1b[6n\x1b[?1000h")
                grid.pointer_press(1, 1, 1, 0)
                self.assertFalse(sent)
                grid.on_resize = lambda *counts: resized.append(counts)
                grid.apply_size()
                self.assertEqual(resized, [(31, 8)])
                self.assertIsNone(grid.resize_error)
                grid._user_input(b"x")
                self.assertEqual(sent, [b"x"])

                handle = grid.bind_controller("scale", lambda _: None)
                grid.on_resize = fail
                config = Config(theme="light", font_scale=12)
                self.assertIs(handle.configure(config), Result.UNAVAILABLE)
                self.assertIs(handle.configure(config), Result.UNAVAILABLE)
                self.assertTrue(grid.resize_error)
                self.assertIs(handle.execute(Command(Action.FAMILY, grid._family)), Result.UNAVAILABLE)
                grid._user_input(b"blocked")
                self.assertEqual(sent, [b"x"])
                grid.on_resize = lambda *size: resized.append(size)
                grid.apply_size()
                self.assertIsNone(grid.resize_error)
                self.assertEqual(resized[-1], terminal.size)
            finally:
                grid.detach()
                grid.close()

    def test_scale_menu_with_shell(self):
        with session() as (root, grid, child):
            wait_until(lambda: grid.terminal.text().strip())
            menu = root.widget.actions()[0].menu()

            def item(label):
                menu.aboutToShow.emit()
                return next(a for a in menu.actions() if a.text().startswith(label))

            def enabled(label):
                return item(label).isEnabled()

            def choose(label):
                item(label).trigger()

            self.assertIn("\t", item("Increase Font (10)").text())
            self.assertFalse(enabled("Reset Font"))
            self.assertFalse(enabled("Reset Layout"))
            for _ in range(3):
                choose("Increase Font")
            choose("Increase Layout")
            self.assertEqual(grid.scales, (1.05, 11.5))
            self.assertTrue(enabled("Increase Layout Scale (105%)"))
            self.assertTrue(enabled("Reset Font"))
            cols, rows = grid.terminal.size
            expected = str(cols * 100 + rows) if WINDOWS else f"{rows} {cols}"
            query = b"[Console]::WindowWidth*100+[Console]::WindowHeight\r" if WINDOWS else b"stty size\r"
            grid.input_bytes.emit(query)
            wait_until(lambda: expected in grid.terminal.text().splitlines())
            choose("Reset Layout")
            self.assertEqual(grid.scales, (1.0, 11.5))
            choose("Reset Font")
            self.assertEqual(grid.scales, (1.0, 10.0))
            self.assertIsNone(child.poll())

    def test_reentrant_release(self):
        from unittest.mock import patch
        from pyrolyze_tty.controller import Chord, Config, HostAction
        from PySide6.QtCore import QEvent, QPointF
        from PySide6.QtGui import QKeyEvent, QMouseEvent
        app = QApplication.instance() or QApplication([])
        with Terminal(cols=24, rows=6) as t:
            grid = TerminalWidget(t)
            self.addCleanup(grid.close)
            grid.show()
            grid.activateWindow()
            grid.setFocus()
            wait_until(grid.owns_keyboard)
            event = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_F9, Qt.KeyboardModifier.NoModifier)
            event.setTimestamp(123)

            def press():
                with patch.object(QApplication, "platformName", return_value="xcb"):
                    grid.event(event)

            old = grid.bind_controller("old", lambda event: None)
            grid.feed(b"\x1b[>3u")
            grid.key_input(42, Chord("Up"))
            events = []
            config = Config(host_action_ids=frozenset({"new"}),
                            mappings=((Chord("F9"), HostAction("new")),))

            def transfer(data):
                old.close()
                grid.bind_controller("new", events.append, config)

            # Set up the pending release after binding retires the initial epoch.
            grid._pending_key = 42, 120, grid._epoch
            grid._release_timer.start(5)
            with patch.object(grid, "_send", side_effect=transfer) as send:
                press()
                self.assertEqual(send.call_count, 1)
                self.assertFalse(any(e.kind == "request" for e in events))
                press()
                self.assertEqual(sum(e.kind == "request" for e in events), 1)
                self.assertEqual(send.call_count, 1)

            grid.feed(b"\x1b[?1002h\x1b[?1006h")
            grid.pointer_press(2, 1, 1, 0)

            def dispose(data):
                grid.detach()
                t.close()

            with patch.object(grid, "_send", side_effect=dispose):
                left = Qt.MouseButton.LeftButton
                point = QPointF(25, 25)
                grid._press(QMouseEvent(QEvent.Type.MouseButtonPress, point, point,
                                        left, left, Qt.KeyboardModifier.NoModifier))
            self.assertFalse(grid._attached)
            self.assertFalse(grid._dragging)

    def test_input_ownership(self):
        from unittest.mock import patch
        from PySide6.QtCore import QEvent, QPoint
        from PySide6.QtGui import QKeyEvent
        from pyrolyze_tty.controller import SHIFT, Action, Chord, Command, Config, HostAction, Result
        app = QApplication.instance() or QApplication([])
        with Terminal(cols=24, rows=6) as terminal:
            grid = TerminalWidget(terminal)
            grid.show()
            grid.activateWindow()
            grid.setFocus()
            sent, requests, replies = [], [], []
            grid.input_bytes.connect(sent.append)
            build = HostAction("build")
            config = Config(host_action_ids=frozenset({"build"}),
                            mappings=((Chord("1", SHIFT), build), (Chord("/", SHIFT), build)))

            def receive(event):
                if event.kind == "request":
                    requests.append(event.value)
                    if event.value == Command(Action.PASTE):
                        grid.clearFocus()
                        grid.setFocus()
                        replies.append(handle.execute(event.value, request=event))

            def punctuation():
                for key, text in ((Qt.Key.Key_Exclam, "!"), (Qt.Key.Key_Question, "?")):
                    for kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
                        app.sendEvent(grid, QKeyEvent(kind, key, Qt.KeyboardModifier.ShiftModifier, text))

            try:
                wait_until(grid.owns_keyboard)
                handle = grid.bind_controller("B", receive, config)
                release = QKeyEvent(QEvent.Type.KeyRelease, Qt.Key.Key_1, Qt.KeyboardModifier.NoModifier)
                press = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_1, Qt.KeyboardModifier.NoModifier)
                for event in (release, press):
                    event.setTimestamp(120)
                    self.assertTrue(grid._x_repeat(event, 9))
                press.setTimestamp(140)
                self.assertFalse(grid._x_repeat(press, 9))
                punctuation()
                self.assertEqual(requests, [build, build])
                self.assertFalse(sent)
                handle.configure(Config())
                punctuation()
                self.assertEqual(sent, [b"!", b"?"])
                sent.clear()
                with patch.object(QApplication, "clipboard") as clipboard:
                    for source in ("shortcut", "menu"):
                        grid.request(Command(Action.PASTE), source)
                    self.assertEqual(replies, [Result.STALE, Result.STALE])
                    clipboard.assert_not_called()
                    clipboard.return_value.text.side_effect = lambda: grid.clearFocus() or "cancel"
                    handle.execute(Command(Action.PASTE))
                    self.assertFalse(sent)
                    clipboard.return_value.text.side_effect = lambda: "independent"
                    handle.execute(Command(Action.PASTE))
                    self.assertEqual(sent, [b"independent"])
                sent.clear()
                grid.feed(b"\x1b[?1002h\x1b[?1006h")
                point = QPoint(25, 25)
                for button in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton):
                    QTest.mousePress(grid, button, pos=point)
                QTest.mouseRelease(grid, Qt.MouseButton.LeftButton, pos=point)
                QTest.mouseMove(grid, QPoint(25 + grid.cw, 25))
                QTest.mouseRelease(grid, Qt.MouseButton.RightButton, pos=point)
                self.assertEqual(sent, [b"\x1b[<0;1;1M", b"\x1b[<0;1;1m", b"\x1b[<2;1;1M",
                                        b"\x1b[<34;2;1M", b"\x1b[<2;1;1m"])
            finally:
                grid.detach()
                grid.close()

    def test_controller_input(self):
        from unittest.mock import patch
        from PySide6.QtCore import QPoint, QEvent
        from PySide6.QtGui import QInputMethodEvent, QKeyEvent
        from PySide6.QtWidgets import QMessageBox
        from pyrolyze_tty.controller import Action, Chord, Command, Config, HostAction, TrustedBytes
        app = QApplication.instance() or QApplication([])
        with Terminal(cols=24, rows=6) as terminal:
            grid = TerminalWidget(terminal)
            grid.show()
            grid.activateWindow()
            grid.setFocus()
            sent, requests, popups = [], [], []
            grid.input_bytes.connect(sent.append)
            grid.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            grid.customContextMenuRequested.connect(popups.append)
            try:
                wait_until(grid.owns_keyboard)
                build = HostAction("build")
                config = Config(host_action_ids=frozenset({"build"}),
                                mappings=((Chord("F2"), build), (Chord("F4"), TrustedBytes(b"test"))))
                handle = grid.bind_controller("B", requests.append, config)
                QTest.keyPress(grid, Qt.Key.Key_F2)
                app.sendEvent(grid, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_F2,
                                              Qt.KeyboardModifier.NoModifier, "", True))
                QTest.keyRelease(grid, Qt.Key.Key_F2)
                self.assertEqual([e.value for e in requests if e.kind == "request"], [build])
                QTest.keyClick(grid, Qt.Key.Key_F4)
                QTest.keyClick(grid, Qt.Key.Key_Tab)
                commit = QInputMethodEvent()
                commit.setCommitString("é")
                app.sendEvent(grid, commit)
                grid.feed(b"\x1b[6n")
                self.assertEqual(sent, [b"test", b"\t", "é".encode(), b"\x1b[1;1R"])
                sent.clear()
                grid.feed(b"one two\x1b[?1002h\x1b[?1006h")
                point = QPoint(25, 25)
                QTest.mouseClick(grid, Qt.MouseButton.RightButton, pos=point)
                self.assertEqual(sent, [b"\x1b[<2;1;1M", b"\x1b[<2;1;1m"])
                self.assertFalse(popups)
                QTest.mousePress(grid, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, point)
                end = QPoint(25 + grid.cw * 2, 25)
                QTest.mouseMove(grid, end)
                QTest.mouseRelease(grid, Qt.MouseButton.LeftButton, pos=end)
                self.assertEqual(grid.selected_text(), "one")
                self.assertEqual(len(sent), 2)
                sent.clear()
                with patch("pyrolyze_tty.widget.QApplication") as mock, patch.object(
                        QMessageBox, "question", side_effect=lambda *_: handle.close() or QMessageBox.StandardButton.Yes):
                    mock.clipboard.return_value.text.return_value = "one\ntwo"
                    handle.execute(Command(Action.PASTE))
                self.assertFalse(sent)
                QTest.keyClick(grid, Qt.Key.Key_F2)
                self.assertEqual(sent, [b"\x1bOQ"])
            finally:
                grid.detach()
                grid.close()

    def test_native_context_policies(self):
        from PySide6.QtCore import QPoint, QTimer
        from PySide6.QtGui import QContextMenuEvent
        app = QApplication.instance() or QApplication([])
        events = []

        class NativeGrid(TerminalWidget):
            def contextMenuEvent(self, event):
                events.append(event.pos())

        with Terminal(cols=18, rows=5) as terminal:
            grid = NativeGrid(terminal)
            grid.show()
            point = QPoint(25, 25)

            def context():
                QTest.mouseClick(grid, Qt.MouseButton.RightButton, pos=point)
                app.sendEvent(grid, QContextMenuEvent(QContextMenuEvent.Reason.Mouse,
                                                      point, grid.mapToGlobal(point)))

            try:
                context()
                self.assertEqual(events, [point])
                grid.setContextMenuPolicy(Qt.ContextMenuPolicy.ActionsContextMenu)
                grid.addAction("Native")

                def close_menu():
                    menu = app.activePopupWidget()
                    if menu:
                        events.append(menu.actions()[0].text())
                        menu.close()

                QTimer.singleShot(50, grid, close_menu)
                context()
                self.assertEqual(events, [point, "Native"])
            finally:
                grid.detach()
                grid.close()

    def test_select_all_ends_drag(self):
        from PySide6.QtCore import QPoint
        app = QApplication.instance() or QApplication([])
        with Terminal(cols=18, rows=5) as terminal:
            grid = TerminalWidget(terminal)
            grid.show()
            grid.feed(b"one two three")
            start, end = QPoint(25, 25), QPoint(25 + 2 * grid.cw, 25)
            try:
                for press in (QTest.mousePress, QTest.mouseDClick):
                    press(grid, Qt.MouseButton.LeftButton, pos=start)
                    grid.select_all()
                    QTest.mouseMove(grid, end)
                    QTest.mouseRelease(grid, Qt.MouseButton.LeftButton, pos=end)
                    self.assertEqual(grid.selected_text(), "one two three")
                    QTest.mousePress(grid, Qt.MouseButton.LeftButton, pos=start)
                    QTest.mouseMove(grid, end)
                    QTest.mouseRelease(grid, Qt.MouseButton.LeftButton, pos=end)
                    self.assertEqual(grid.selected_text(), "one")
            finally:
                grid.detach()
                grid.close()

    def test_activation_and_menu(self):
        from unittest.mock import patch
        from PySide6.QtCore import QPoint
        from PySide6.QtGui import QContextMenuEvent
        from PySide6.QtWidgets import QHBoxLayout, QMenu, QWidget
        app = QApplication.instance() or QApplication([])
        with Terminal(cols=18, rows=5) as first, Terminal(cols=18, rows=5) as second:
            host = QWidget()
            layout = QHBoxLayout(host)
            a, b = TerminalWidget(first), TerminalWidget(second)
            layout.addWidget(b)
            if app.platformName() == "offscreen":
                layout.addWidget(a)
            menu = QMenu(host)
            menu.addAction("Test")
            b.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            b.customContextMenuRequested.connect(lambda pos: b.request_context(pos, menu))
            shown, sent = [], []
            menu.aboutToShow.connect(lambda: shown.append(True))
            a.input_bytes.connect(lambda data: sent.append(("a", data)))
            b.input_bytes.connect(lambda data: sent.append(("b", data)))
            host.resize(600, 240)
            host.show()
            a.show()
            point = QPoint(25, 25)
            try:
                b.feed(b"one two three\r")
                b.select_at(0, 0, start=True, word=True)
                for theme in ("dark", "light"):
                    b.set_theme(theme)
                    a.activateWindow()
                    a.setFocus()
                    wait_until(a.owns_keyboard)
                    # The right edge is painted only for a hollow cursor.
                    def right_edge():
                        image = b.grab().toImage()
                        scale = image.devicePixelRatio()
                        return image.pixelColor(int((23 + b.cw) * scale), int(25 * scale)).name()
                    self.assertEqual(right_edge(), b.theme.cursor)
                    QTest.mouseClick(b, Qt.MouseButton.RightButton, pos=point)
                    wait_until(menu.isVisible)
                    app.sendEvent(b, QContextMenuEvent(QContextMenuEvent.Reason.Mouse, point, b.mapToGlobal(point)))
                    self.assertEqual(shown, [True])
                    self.assertEqual(b.selected_text(), "one")
                    self.assertEqual(right_edge(), b.theme.cursor)
                    QTest.keyClick(menu, Qt.Key.Key_Down)
                    QTest.keyClick(menu, Qt.Key.Key_Escape)
                    wait_until(b.owns_keyboard)
                    self.assertNotEqual(right_edge(), b.theme.cursor)
                    self.assertFalse(sent)
                    shown.clear()
                    layout.addWidget(a)
                QTest.keyClicks(app.focusWidget(), "x")
                self.assertEqual(sent, [("b", b"x")])
                b.feed(b"\x1b[?25l")
                self.assertIsNone(b.cursor)
                # A lost activation must not post after a later interaction.
                with patch.object(b, "_activate"):
                    a.setFocus()
                    b.request_context(point, menu)
                    QTest.qWait(550)
                b.setFocus()
                QTest.qWait(30)
                self.assertFalse(shown)
                QTest.mouseClick(b, Qt.MouseButton.RightButton, pos=point)
                wait_until(menu.isVisible)
                menu.hide()
                a.setFocus()
                QTest.qWait(30)
                self.assertIs(host.focusWidget(), a)
            finally:
                menu.close()
                a.detach()
                b.detach()
                host.close()
                a.close()

    def test_terminal_menu(self):
        with session() as (root, grid, child):
            menu = next(a.menu() for a in root.widget.actions() if a.objectName() == "terminalAction")
            actions = menu.actions()[4:]
            self.assertIs(grid.resize_mode, ResizeMode.PAUSE)
            self.assertTrue(actions[-1].isChecked())
            for action, mode in zip(actions[-3:], ResizeMode, strict=True):
                action.trigger()
                self.assertIs(grid.resize_mode, mode)
                self.assertTrue(action.isChecked())
                self.assertTrue(actions[0].isChecked())
            actions = actions[:next(i for i, item in enumerate(actions) if item.isSeparator())]
            if len(actions) < 2:
                self.skipTest("No alternate monospace font")
            original = grid.font().family()
            root.widget.activateWindow()
            grid.setFocus()
            wait_until(grid.owns_keyboard)
            grid.customContextMenuRequested.emit(grid.rect().center())
            wait_until(menu.isVisible)
            menu.hide()
            for action in reversed(actions):
                action.trigger()
                self.assertEqual(grid.font().family(), action.text())
                self.assertTrue(action.isChecked())
                self.assertEqual(grid.terminal.size, ((grid.width() - 48) // grid.cw,
                                                      (grid.height() - 48) // grid.ch))
            self.assertEqual(grid.font().family(), original)
            self.assertIsNone(child.poll())

    def test_history_and_clipboard(self):
        from unittest.mock import patch
        with session(theme="light") as (root, grid, child):
            wait_until(lambda: grid.terminal.text().strip())
            grid.feed(b"\x1b[3J\x1b[?2004h\x1b[2J\x1b[Hhistory\r\n" + b"row\r\n" * 25)
            bar = root.widget.findChild(QScrollBar, "terminalScroll")
            self.assertEqual(grid.theme.background, "#fafafa")
            self.assertGreater(bar.maximum(), 0)
            bar.setValue(0)
            self.assertIsNone(grid.cursor)
            self.assertEqual(grid.scroll_state.offset, 0)
            menu = root.widget.actions()[0].menu()
            actions = menu.actions()
            menu.aboutToShow.emit()
            self.assertFalse(actions[0].isEnabled())
            self.assertTrue(actions[1].isEnabled())
            from PySide6.QtCore import QPoint
            QTest.mousePress(grid, Qt.MouseButton.LeftButton, pos=QPoint(25, 25))
            QTest.mouseMove(grid, QPoint(25 + grid.cw * 6, 25))
            QTest.mouseRelease(grid, Qt.MouseButton.LeftButton, pos=QPoint(25 + grid.cw * 6, 25))
            grid.clearFocus()
            grid.customContextMenuRequested.emit(grid.rect().center())
            self.assertTrue(actions[0].isEnabled())
            self.assertIs(root.widget.focusWidget(), grid)
            menu.hide()
            self.assertEqual(grid.selected_text(), "history")
            light, dark = actions[-6:-4]
            self.assertTrue(light.isChecked())
            for action, color in ((dark, "#101620"), (light, "#fafafa")):
                action.trigger()
                wait_until(lambda: grid.theme.background == color)
                self.assertTrue(action.isChecked())
                self.assertEqual(grid.selected_text(), "history")
                self.assertEqual(grid.scroll_state.offset, 0)
                host = root.widget.centralWidget()
                self.assertEqual(grid.mapTo(host, QPoint(grid.width(), 0)).x(), bar.x())
                self.assertEqual(bar.geometry().right(), host.rect().right())
                self.assertIsNone(child.poll())
            root.widget.activateWindow()
            grid.setFocus()
            wait_until(grid.owns_keyboard)
            with patch("pyrolyze_tty.widget.QApplication") as app:
                clipboard = app.clipboard.return_value
                actions[0].trigger()
                clipboard.setText.assert_called_once_with("history")
                actions[2].trigger()
                self.assertEqual(clipboard.setText.call_count, 1)
                self.assertTrue(grid.selected_text().startswith("history\nrow"))
                grid.clear_selection()
                shortcut = Qt.KeyboardModifier.ControlModifier
                if sys.platform != "darwin":
                    shortcut |= Qt.KeyboardModifier.ShiftModifier
                QTest.keyClick(grid, Qt.Key.Key_A, shortcut)
                QTest.keyClick(grid, Qt.Key.Key_C, shortcut)
                self.assertEqual(clipboard.setText.call_count, 2)
                self.assertEqual(clipboard.setText.call_args.args, (grid.selected_text(),))
                self.assertTrue(grid.selected_text().startswith("history\nrow"))
                clipboard.text.return_value = "abc"
                sent = []
                grid.input_bytes.connect(sent.append)
                grid.clearFocus()
                actions[1].trigger()
                self.assertIs(root.widget.focusWidget(), grid)
                self.assertEqual(sent, [b"\x1b[200~abc\x1b[201~"])
                self.assertEqual(bar.value(), bar.maximum())
                menu.aboutToShow.emit()
                self.assertFalse(actions[0].isEnabled())

    def test_word_drag_focus(self):
        from PySide6.QtCore import QPoint
        with session() as (root, grid, child):
            wait_until(lambda: grid.terminal.text().strip())
            grid.feed(b"\x1b[3J\x1b[2J\x1b[Hone two three")
            root.widget.activateWindow()
            grid.clearFocus()
            QTest.mouseDClick(grid, Qt.MouseButton.LeftButton, pos=QPoint(25 + 5 * grid.cw, 25))
            self.assertTrue(grid.hasFocus())
            self.assertEqual(grid.selected_text(), "two")
            for x, text in ((10, "two three"), (1, "one two")):
                QTest.mouseMove(grid, QPoint(25 + x * grid.cw, 25))
                self.assertEqual(grid.selected_text(), text)
            QTest.mouseRelease(grid, Qt.MouseButton.LeftButton, pos=QPoint(25 + grid.cw, 25))
            grid.feed(b"!" + b"\r\nmore" * 25)
            self.assertTrue(grid.can_copy)
            self.assertEqual(grid.selected_text(), "one two")
            root.widget.resize(root.widget.width() - 6 * grid.cw, root.widget.height() - 2 * grid.ch)
            wait_until(lambda: grid.terminal.size == (74, 16))
            grid.scroll_to(0)
            self.assertTrue(grid.spans)
            self.assertEqual(grid.selected_text(), "one two")
            grid.feed(b"\x1b[3J")
            self.assertFalse(grid.can_copy)

    def test_widget_reply(self):
        app = QApplication.instance() or QApplication([])
        with Terminal(cols=80, rows=18) as terminal:
            widget = TerminalWidget(terminal)
            replies = []
            widget.input_bytes.connect(replies.append)
            try:
                widget.feed(b"\x1b[6n")
                self.assertEqual(replies, [b"\x1b[1;1R"])
            finally:
                widget.detach()
                widget.close()

    def test_interrupt(self):
        with session() as (root, grid, child):
            if WINDOWS:
                wait_until(lambda: ">" in grid.terminal.text())
                prompt = grid.terminal.text().splitlines()[-1]
                enter(grid, "Write-Output (6*7); Start-Sleep 30")
            else:
                wait_until(lambda: grid.terminal.text().strip())
                prompt = grid.terminal.text().splitlines()[-1]
                enter(grid, "echo $((6*7)) && sleep 30")
            wait_until(lambda: "42" in grid.terminal.text().splitlines())
            control = Qt.KeyboardModifier.MetaModifier if sys.platform == "darwin" else Qt.KeyboardModifier.ControlModifier
            QTest.keyClick(grid, Qt.Key.Key_C, control)
            wait_until(lambda: grid.terminal.text().endswith(prompt))
            enter(grid, "9*9" if WINDOWS else "echo $((9*9))")
            wait_until(lambda: "81" in grid.terminal.text().splitlines())

    @unittest.skipIf(WINDOWS, "POSIX shell")
    def test_shell(self):
        with session() as (root, grid, child):
            wait_until(lambda: grid.terminal.text().strip())
            self.assertTrue(grid.hasFocus())
            enter(grid, "echo $((7*6))")
            wait_until(lambda: "42" in grid.terminal.text().splitlines())
            root.widget.resize(root.widget.width() + 4 * grid.cw + 3, grid.height() + 2 * grid.ch + 7)
            wait_until(lambda: grid.terminal.size == (84, 20))
            image = grid.grab().toImage()
            scale = image.devicePixelRatio()
            right, bottom = 24 + 84 * grid.cw, 24 + 20 * grid.ch
            for x, y in [(23, 100), (100, 23), (right, 100), (100, bottom),
                         (right + 26, bottom + 30)]:
                self.assertEqual(image.pixelColor(round(x * scale), round(y * scale)).name(), "#ab714e")
            for x, y in [(24, 100), (right - 1, 24), (right - 1, bottom - 1)]:
                self.assertEqual(image.pixelColor(round(x * scale), round(y * scale)).name(), "#101620")
            enter(grid, "stty size")
            wait_until(lambda: "20 84" in grid.terminal.text().splitlines())
            enter(grid, "exit")
            wait_until(lambda: not root.widget.isVisible())
        self.assertEqual(child.returncode, 0)

    def test_window_close(self):
        with session() as (root, grid, child):
            wait_until(lambda: grid.terminal.text().strip())
            root.widget.close()
        self.assertIsNotNone(child.poll())

    def test_rapid_resize(self):
        with session() as (root, grid, child):
            wait_until(lambda: grid.terminal.text().strip())
            # Stay inside the 1024 x 768 desktop of a Windows SSH session.
            root.widget.resize(root.widget.width() - grid.width() + 48 + 62 * grid.cw, 48 + 13 * grid.ch)
            wait_until(lambda: grid.terminal.size == (62, 13))
            changes = []
            grid.size_changed.connect(lambda cols, rows: changes.append(grid.terminal.size))
            for step in range(1, 31):
                root.widget.resize(root.widget.width() - grid.width() + 48 + (62 + step) * grid.cw, 48 + (13 + step // 2) * grid.ch)
            wait_until(lambda: changes)
            self.assertEqual(changes, [(92, 28)])

    def test_vim_redraw_after_drag(self):
        editor = "vim" if shutil.which("vim") else "vi"
        if not shutil.which(editor):
            self.skipTest("Vim unavailable")
        version = subprocess.run([editor, "--version"], capture_output=True, timeout=5).stdout
        if b"VIM - Vi IMproved" not in version:
            self.skipTest("requires Vim")
        if WINDOWS and b"MS-Windows" not in version:
            self.skipTest("requires native Windows Vim on PATH")
        with session() as (root, grid, child):
            terminal = grid.terminal
            wait_until(lambda: terminal.text().strip())
            enter(grid, editor + " -Nu NONE -i NONE -n -c 'set shortmess+=I laststatus=2 "
                        "noruler statusline=%{&columns}x%{&lines}' -c 'normal! gg'")

            def redrawn(cols, rows):
                lines = terminal.text().splitlines()
                # Vim Tiny lacks custom statusline expressions.
                return (terminal.size == (cols, rows) and len(lines) >= rows - 1
                        and lines[1:rows - 2] == ["~"] * (rows - 3)
                        and lines[rows - 2].startswith((f"{cols}x{rows}", "[No Name]")))

            wait_until(lambda: redrawn(80, 18))

            def resize(cols, rows):
                root.widget.resize(root.widget.width() - grid.width() + 48 + cols * grid.cw, 48 + rows * grid.ch)

            for mode in (ResizeMode.LIVE, ResizeMode.PAUSE):
                grid.resize_mode = mode
                resize(62, 13)
                wait_until(lambda: redrawn(62, 13))
                cols, rows = (92, 28) if WINDOWS else (122, 43)
                for step in range(1, 31):
                    resize(62 + (cols - 62) * step // 30, 13 + (rows - 13) * step // 30)
                    QTest.qWait(5)
                if mode is ResizeMode.LIVE:
                    self.assertNotEqual(terminal.size, (62, 13), "no resize during drag")
                # No keyboard input until all empty-buffer markers are visible.
                wait_until(lambda: redrawn(cols, rows))
            image = grid.grab().toImage()
            scale = image.devicePixelRatio()

            def first_cell(row):
                return image.copy(round(24 * scale), round((24 + row * grid.ch) * scale),
                                  round(grid.cw * scale), round(grid.ch * scale))

            marker = first_cell(1)
            self.assertNotEqual(marker, first_cell(rows - 1))
            for row in range(2, rows - 2):
                self.assertEqual(first_cell(row), marker)
            enter(grid, ":q!")
            wait_until(lambda: not redrawn(cols, rows))

    @unittest.skipUnless(WINDOWS, "native ConPTY")
    def test_windows_shells(self):
        for shell in ("cmd", "powershell"):
            with self.subTest(shell=shell), session(shell) as (root, grid, child):
                wait_until(lambda: ">" in grid.terminal.text())
                enter(grid, "set /a 7*6" if shell == "cmd" else "7*6")
                wait_until(lambda: "42" in grid.terminal.text().splitlines())
                menu = root.widget.actions()[0].menu()
                next(action for action in menu.actions() if action.text() == "Light").trigger()
                wait_until(lambda: grid.theme.background == "#fafafa")
                root.widget.resize(root.widget.width() - grid.width() + 48 + grid.cw * 96, 48 + grid.ch * 25)
                wait_until(lambda: grid.terminal.size == (96, 25))
                image = grid.grab().toImage()
                scale = image.devicePixelRatio()
                x = round((24 + 95 * grid.cw + 1) * scale)
                y = round((24 + 24 * grid.ch + 1) * scale)
                self.assertEqual(image.pixelColor(x, y).name(), grid.theme.background)
                self.assertEqual(image.pixelColor(image.width() - 2, y).name(), grid.theme.margin)
                if shell == "powershell":
                    grid.input_bytes.emit("Write-Output ('café' + [char]9731)\r".encode())
                    wait_until(lambda: "café☃" in grid.terminal.text().splitlines())
                    enter(grid, "[Console]::WindowWidth * 100 + [Console]::WindowHeight")
                    wait_until(lambda: "9625" in grid.terminal.text().splitlines())
                enter(grid, "exit")
                wait_until(lambda: not root.widget.isVisible())
            self.assertEqual(child.returncode, 0)

    def test_close_under_load(self):
        with session("cmd" if WINDOWS else "sh") as (root, grid, child):
            wait_until(lambda: grid.terminal.text().strip())
            enter(grid, "for /L %i in (1,1,50000) do @echo burst%i" if WINDOWS
                  else "i=0; while [ $i -lt 50000 ]; do echo burst$i; i=$((i+1)); done")
            wait_until(lambda: any(line.startswith("burst") for line in grid.terminal.text().splitlines()))
            root.widget.close()
        self.assertIsNotNone(child.poll())
