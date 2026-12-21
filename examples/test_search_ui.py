"""Run with tk or qt in separate processes. No GRIP or shell required."""

import sys
import time
import unittest
from unittest.mock import patch

if __name__ != "__main__":
    raise unittest.SkipTest("Run this test separately for each toolkit")

from pyrolyze_tty import Terminal
from pyrolyze_tty.controller import Action, Command, Result
from pyrolyze_tty.search import Term


class FindTest(unittest.TestCase):
    def test_find(self):
        t = self.enterContext(Terminal(cols=44, rows=10))
        t.feed(b"item\r\n" * 23 + b"https://example.org/")
        tk = sys.argv[1] == "tk"
        if tk:
            import tkinter

            from pyrolyze_tty import TkTerminalWidget

            app = tkinter.Tk()
            self.addCleanup(app.destroy)
            grid = TkTerminalWidget(app, t)
            grid.pack()
            pump = app.update
        else:
            from PySide6.QtWidgets import QApplication

            from pyrolyze_tty import TerminalWidget

            app = QApplication([])
            grid = TerminalWidget(t)
            grid.show()
            pump = app.processEvents
        self.addCleanup(grid.detach)
        events = []
        handle = grid.bind_controller("Build", events.append)

        def wait(check):
            end = time.monotonic() + 3
            while time.monotonic() < end:
                pump()
                if check():
                    return
                time.sleep(0.01)
            self.fail(f"Timed out at {check.__code__.co_firstlineno}")

        s = grid.search
        pump()
        self.assertEqual(handle.execute(Command(Action.FIND)), Result.APPLIED)
        panel = s.desk.panel
        pump()
        if tk:
            panel.ui.entry.insert(0, "item")
        else:
            panel.ui.entry.insert("item")
        wait(lambda: s.summary() and s.summary()[0].count == 23)
        key = panel.key
        for query in ("example", "item"):
            handle.execute(Command(Action.SET_TERMS, (Term(key, query),)))
            self.assertEqual(panel.ui.query(), query)
        panel.step(1)
        wait(lambda: grid.scroll_state.offset == 0)
        if tk:
            canvas = grid.canvas
            colors = [canvas.itemcget(i, "fill") for i in canvas.find_withtag("background")]
            self.assertIn("#ffd76a", colors)
        else:
            image = grid.grab().toImage()
            ratio = image.devicePixelRatio()
            pixel = image.pixelColor(
                round((grid.padding + 1) * ratio), round((grid.padding + grid.ch + 1) * ratio)
            )
            self.assertEqual(pixel.name(), "#ffd76a")
        grid.pointer_press(1, 2, 6 * grid.ch + 2, 0)
        grid.pointer_release(1, 2, 6 * grid.ch + 2, 0)
        wait(lambda: s.summary()[0].ordinal == 7)
        self.assertEqual([e.value for e in events if e.kind == "match"][-1], (s.desk.current, 23))
        self.assertIn("7 of 23", panel.ui.label.cget("text") if tk else panel.ui.label.text())
        self.assertEqual(handle.execute(Command(Action.HIDE_FIND)), Result.APPLIED)
        for ordinal in (8, 9):
            self.assertEqual(handle.execute(Command(Action.NEXT_MATCH)), Result.APPLIED)
            self.assertEqual(s.summary()[0].ordinal, ordinal)
        self.assertEqual(handle.execute(Command(Action.CLEAR_SEARCH)), Result.APPLIED)
        grid.scroll_to(grid.scroll_state.bottom)
        pump()
        point = (1, grid.ch * (grid.scroll_state.visible - 1) + 1)
        item = s.target(*point, "context")
        self.assertIsNotNone(item)
        # Exercise real PyRolyze menu construction without opening a browser.
        opened = []

        def tk_pick(menu, *args):
            self.assertEqual(menu.entrycget(0, "label"), "https://example.org/")
            menu.invoke(2)

        if tk:
            pick = patch("tkinter.Menu.tk_popup", tk_pick)
        else:
            from contextlib import nullcontext

            from PySide6.QtCore import Qt, QTimer
            from PySide6.QtTest import QTest

            def qt_pick():
                popup = app.activePopupWidget()
                if popup:
                    popup.setActiveAction(popup.actions()[2])
                    QTest.keyClick(popup, Qt.Key.Key_Return)

            QTimer.singleShot(100, qt_pick)
            QTimer.singleShot(1500, app.quit)
            pick = nullcontext()
        with pick, patch.object(grid, "open_address", opened.append):
            s.interact(item, "context", 0, point)
            pump()
            self.assertEqual(opened, ["https://example.org/"])
        with (
            patch("pyrolyze_tty.find_ui.show_menu") as popup,
            patch.object(grid, "open_address") as opener,
        ):

            def request():
                s.interact(item, "context", 0, point)
                return popup.call_args.args[1].token

            token = request()

            def choose(key):
                return handle.execute(Command(Action.MENU_CHOICE, (token, key)))

            opener.assert_not_called()
            self.assertEqual(choose("unknown"), Result.INVALID)
            self.assertEqual(choose("open"), Result.APPLIED)
            self.assertEqual(choose("open"), Result.STALE)
            token = request()
            self.assertEqual(choose(None), Result.APPLIED)
            self.assertEqual(choose("open"), Result.STALE)
            token = request()
            grid.feed(b"\r\nnew")
            self.assertEqual(choose("open"), Result.STALE)
            opener.assert_called_once_with("https://example.org/")
        self.assertEqual(handle.execute(Command(Action.SET_TERMS, (Term("x", "new"),))), Result.APPLIED)
        wait(lambda: s.summary()[0].count == 1)
        # Rebinding and a host closing the pane inside a notification must
        # invalidate pending actions before any user callback runs.
        grid.feed(b" https://example.org/")
        pump()
        point = (5 * grid.cw + 1, grid.ch * (grid.scroll_state.visible - 1) + 1)
        item = s.target(*point, "context")
        self.assertIsNotNone(item)
        with patch("pyrolyze_tty.find_ui.show_menu") as popup:
            s.interact(item, "context", 0, point)
            token = popup.call_args.args[1].token
            handle.close()

            def close(event):
                if event.kind == "rule":
                    grid.detach()

            new = grid.bind_controller("Build", close)
            self.assertEqual(new.execute(Command(Action.MENU_CHOICE, (token, "open"))), Result.STALE)
            s.interact(item, "context", 0, point)
            self.assertFalse(grid._attached)
            popup.assert_called_once()


unittest.main(argv=sys.argv[:1])
