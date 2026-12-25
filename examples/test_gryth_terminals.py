"""Run each backend in its own process with the matching Gryth extra."""
import asyncio
from contextlib import nullcontext
import sys
import time
import unittest

if __name__ != "__main__":
    raise unittest.SkipTest("Run the Gryth test as a separate process per backend")

from pyrolyze_tty.controller import Action, Command
from pyrolyze_tty.gryth_plugin import SESSION, desktop


class GrythTest(unittest.TestCase):
    def test_terminals(self):
        if backend == "tk":
            from pyrolyze_tty.tk_app import tk_scripts
            scripts = tk_scripts()
        else:
            from PySide6.QtTest import QTest
            scripts = nullcontext()
        with scripts:
            desk = desktop(backend)
            self.addCleanup(lambda: asyncio.run(desk.shutdown()))
            root = desk.mount()
            self.addCleanup(root.close)
            self.addCleanup(desk.host.close)

            def pump():
                desk.host.tick()
                if backend == "tk":
                    root.host.root.update()
                    time.sleep(.012)
                else:
                    QTest.qWait(15)

            def until(condition):
                deadline = time.monotonic() + 8
                while time.monotonic() < deadline:
                    pump()
                    if condition():
                        return
                self.fail(f"Timeout at line {condition.__code__.co_firstlineno}, {desk.errors!r}")

            def shell(tab):
                return desk.sessions[tab].read(desk.keys.key(SESSION))

            def ready(s):
                return s.grid is not None and s.terminal.text().strip()

            def open_navigation():
                bar = next(v for v in desk.host.views.values() if v.kind == "bar")
                button = bar.controls["menu"]
                button.invoke() if backend == "tk" else button.click()
                until(lambda: desk.host.overlay_width() == desk.sidebar_width)
                rail = next(v for v in desk.host.views.values() if v.kind == "rail")
                self.assertNotIn("pyrolyze.tty.terminal", rail.items)
                return rail

            def check_edges(grid):
                self.assertEqual(grid.padding, 0)
                scale, font = grid.scales
                self.assertEqual(grid.metrics.font_pixels, max(9, round(15 * scale * font / 10 * .88)))
                if backend == "tk":
                    popup = grid.popup
                    self.assertIs(popup.widget.master, grid.master)
                    popup.prepare()
                    self.assertEqual(popup.widget.entrycget(4, "label"), popup.families[0])
                    self.assertEqual(grid.normal.measure("i"), grid.normal.measure("W"))
                else:
                    from PySide6.QtGui import QFontMetrics
                    metrics = QFontMetrics(grid.font())
                    self.assertEqual(metrics.horizontalAdvance("i"), metrics.horizontalAdvance("W"))
                color = grid.cget("background") if backend == "tk" else grid.padding_color.name()
                self.assertEqual(color, grid.theme.background)

            first, second = desk.sessions
            a, b = shell(first), shell(second)
            until(lambda: ready(a) and ready(b))
            # The startup animation can collapse a pane after its prompt arrives.
            for session, bounds in ((a, (0, 56)), (b, (460, 0))):
                before = session.terminal.size, session.terminal.cursor
                sizes = []
                session.grid.resize_grid(*bounds, lambda *size: sizes.append(size))
                self.assertEqual(sizes, [])
                self.assertEqual((session.terminal.size, session.terminal.cursor), before)
            check_edges(b.grid)
            self.assertNotEqual(a.port.child.pid, b.port.child.pid)
            for i, s in enumerate((a, b)):
                command = f"echo $(({i+42}*13))\r" if sys.platform != "win32" else f"{i+42}*13\r"
                s.grid._user_input(command.encode())
            until(lambda: "546" in a.terminal.text().splitlines() and "559" in b.terminal.text().splitlines())
            self.assertNotIn("559", a.terminal.text().splitlines())
            self.assertNotIn("546", b.terminal.text().splitlines())
            old = b.port.child
            self.assertEqual(a.grid.scales, (1, 10))
            self.assertEqual(b.grid.scales, (1, 10))
            self.assertEqual(a.grid.theme.background, "#ffffff")
            a.grid.request(Command(Action.FONT_INCREASE))
            open_navigation().invoke("settings")
            until(lambda: len(desk.sessions) == 3 and desk.host.overlay_width() == 0)
            desk.update_appearance(theme="dark", zoom=1.2, font_scale=12)
            desk.reveal(second)
            until(lambda: a.grid.scales == (1.2, 10.5) and b.grid.scales == (1.2, 12))
            until(lambda: b.grid.theme.background == "#17191e")
            check_edges(b.grid)
            zoom = "zoom-slider" if getattr(desk.host.module.Surface, "supports_slider", False) else "zoom+"
            until(lambda: any(zoom in v.controls for v in desk.host.views.values()))
            panel = next(v for v in desk.host.views.values() if zoom in v.controls)
            settings = panel.scroll
            control = b.grid.scrollbar.control
            if backend == "tk":
                self.assertEqual(str(control.cget("style")), str(settings.cget("style")))
            else:
                self.assertEqual(control.styleSheet(), settings.verticalScrollBar().styleSheet())
            field = "color-pyrolyze.tty.background"
            until(lambda: field in panel.controls and panel.items[field].value == "#17191e")
            def preview():
                entry = panel.controls[field]
                if backend == "tk":
                    return str(entry.cget("background")), str(entry.cget("foreground"))
                from PySide6.QtGui import QPalette
                entry.ensurePolished()
                return (entry.palette().color(QPalette.Base).name(),
                        entry.palette().color(QPalette.Text).name())

            self.assertEqual(preview(), ("#17191e", b.grid.theme.foreground))
            panel.invoke(field, "#12")
            until(lambda: field + ":hint" in panel.items)
            self.assertFalse(panel.items[field + ":apply"].enabled)
            self.assertEqual(b.grid.theme.background, "#17191e")
            self.assertEqual(preview(), ("#17191e", b.grid.theme.foreground))
            from unittest.mock import patch
            with patch("gryth_pyrolyze.shell.pick_color", return_value=None):
                panel.invoke(field + ":pick")
                pump()
                self.assertEqual(panel.items[field].value, "#12")
            with patch("gryth_pyrolyze.shell.pick_color", return_value="#203040"):
                panel.invoke(field + ":pick")
            until(lambda: a.grid.theme.background == b.grid.theme.background == "#203040")
            until(lambda: panel.items[field].value == "#203040")
            self.assertFalse(panel.items[field + ":apply"].enabled)
            self.assertEqual(preview(), ("#203040", b.grid.theme.foreground))
            panel.invoke(field, "#263748")
            until(lambda: panel.items[field + ":apply"].enabled)
            self.assertEqual(b.grid.theme.background, "#203040")
            panel.invoke(field + ":apply")
            until(lambda: a.grid.theme.background == b.grid.theme.background == "#263748")
            check_edges(b.grid)
            for scheme, expected in (("gyldan", "#090e15"), ("solar", "#fff8e5"), ("dark", "#263748")):
                desk.update_appearance(theme=scheme)
                until(lambda: a.grid.theme.background == b.grid.theme.background == expected)
                until(lambda: panel.items[field].value == expected)
                self.assertEqual(preview(), (expected, b.grid.theme.foreground))
            panel.invoke(field + ":reset")
            until(lambda: a.grid.theme.background == b.grid.theme.background == "#17191e")
            self.assertIs(b.port.child, old)
            a.grid.request(Command(Action.FONT_RESET))
            self.assertEqual(a.grid.scales, b.grid.scales)
            open_navigation().invoke("command-pyrolyze.tty.new")
            third = max(desk.sessions)
            c = shell(third)
            until(lambda: ready(c) and desk.host.overlay_width() == 0)
            self.assertEqual(c.grid.scales, (1.2, 12))
            self.assertIsNot(c.port.child, old)
            b.grid.request(Command(Action.FONT_DECREASE))
            self.assertEqual(b.grid.scales.font_scale, 11.5)
            from pyrolyze_tty.search import Term
            searches = a.search.desk
            searches.configure((Term("answer", "559"),), [a.search,b.search])
            until(lambda: bool(b.search.page("answer")))
            self.assertTrue(searches.step(focus=False))
            desk.workbench.detach(second)
            until(lambda: desk.host.captions and ready(b))
            check_edges(b.grid)
            desk.reveal(second)
            until(lambda: not desk.host.captions and ready(b))
            check_edges(b.grid)
            self.assertEqual(b.grid.scales.font_scale, 11.5)
            until(lambda: b.search.summary()[0].ordinal == 1)
            searches.configure(())
            desk.update_appearance(font_scale=13)
            until(lambda: c.grid.scales.font_scale == 13)
            self.assertEqual(b.grid.scales.font_scale, 11.5)
            b.grid.request(Command(Action.FONT_RESET))
            self.assertEqual(b.grid.scales.font_scale, 13)
            self.assertIs(b.port.child, old)
            b.grid.request(Command(Action.THEME, "light"))
            until(lambda: a.grid.theme.background == b.grid.theme.background == "#ffffff")
            b.grid._user_input(b"8*9\r" if sys.platform == "win32" else b"echo $((8*9))\r")
            until(lambda: "72" in b.terminal.text().splitlines())
            self.assertIn("559", b.terminal.text().splitlines())
            history = b"1..160\r" if sys.platform == "win32" else b"i=0; while [ $i -lt 160 ]; do echo $i; i=$((i+1)); done\r"
            b.grid._user_input(history)
            until(lambda: b.grid.scrollbar.maximum > 50 and "159" in b.terminal.text().splitlines())
            control = b.grid.scrollbar.control
            if backend == "tk":
                control.tk.call(control.cget("command"), "moveto", 0)
            else:
                control.setValue(0)
            until(lambda: b.grid.scroll_state.offset == 0)
            b.grid.scroll_to(b.grid.scroll_state.bottom)
            self.assertEqual(b.grid.scrollbar.offset, b.grid.scroll_state.bottom)
            c.grid._user_input(b"exit\r")
            until(lambda: c.finished)
            desk.close(third)
            until(lambda: c.closed)
            self.assertIsNotNone(c.port.child.poll())
            self.assertIsNone(old.poll())
            self.assertFalse(desk.errors)
            self.doCleanups()
            self.assertFalse(desk.errors)
            for s in (a, b):
                self.assertTrue(s.closed)
                self.assertIsNotNone(s.port.child.poll())


backend = sys.argv.pop(1)
unittest.main()
