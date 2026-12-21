"""Run separately in each toolkit process with the optional GRIP extra."""
import sys
import time
import unittest
from unittest.mock import patch

if __name__ != "__main__":
    raise unittest.SkipTest("Run with the chosen toolkit in a separate process")

import pyrolyze
from panes_ui import COPY, FOCUS, OFFSET, RESETS, SCALES, mounted_panes
from pyrolyze_tty.controller import Action, Command, Result


class HostedPanesTest(unittest.TestCase):
    def test_two_panes(self):
        with mounted_panes(backend) as (root, panes):
            a, b = panes

            def pump():
                if backend == "tk":
                    root.host.root.update()
                    time.sleep(.01)
                else:
                    from PySide6.QtTest import QTest
                    QTest.qWait(10)

            def until(condition):
                deadline = time.monotonic() + 3
                while time.monotonic() < deadline:
                    pump()
                    if condition():
                        return
                self.fail(f"Condition timed out at line {condition.__code__.co_firstlineno}")

            def focus(pane):
                if backend == "tk":
                    pane.grid.activate()
                else:
                    root.widget.activateWindow()
                    pane.grid.setFocus()
                until(lambda: pane.taps[FOCUS].get())

            # Allow the initial geometry debounce to settle before comparing offsets.
            for _ in range(12):
                pump()
            focus(a)
            focus(b)
            until(lambda: not a.taps[FOCUS].get())
            from panes_ui import MATCH, PLAN, SEARCH
            from pyrolyze_tty.search import SearchPlan, Term
            desk = a.search.desk
            terms = (Term("line", "line"), Term("test", "Test"))
            a.taps[PLAN].set(SearchPlan(terms, (a.search.id, b.search.id)))
            until(lambda: all(len(p.taps[SEARCH].get()) == 2 and
                              p.taps[SEARCH].get()[0].count == 50 for p in panes))
            self.assertTrue(b.search.reveal(b.search.page("line")[6]))
            until(lambda: bool(b.taps[MATCH].get()))
            self.assertEqual(b.taps[MATCH].get().value[0].ordinal,7)
            self.assertEqual(b.handle.execute(Command(Action.NEXT_MATCH)),Result.APPLIED)
            self.assertEqual(b.taps[MATCH].get().value[0].ordinal,8)
            desk.configure(())
            b.grid.scroll_to(b.grid.scroll_state.bottom)
            old_offset = a.taps[OFFSET].get()
            b.grid.scroll_to(0)
            until(lambda: b.taps[OFFSET].get() == 0)
            self.assertEqual(a.taps[OFFSET].get(), old_offset)
            b.select_all()
            until(lambda: b.taps[COPY].get())
            self.assertFalse(a.taps[COPY].get())
            self.assertIn("Test line 01", b.grid.selected_text())
            self.assertEqual(a.grid.selected_text(), "")
            handle = b.handle
            with patch.object(b.grid, "copy") as copy:
                for source in ("shortcut", "menu"):
                    b.grid.request(Command(Action.COPY), source=source)
                if backend == "tk":
                    b.grid.canvas.event_generate("<KeyPress-F2>")
                    b.grid.canvas.event_generate("<KeyRelease-F2>")
                else:
                    from PySide6.QtCore import Qt
                    from PySide6.QtTest import QTest
                    QTest.keyClick(b.grid, Qt.Key.Key_F2)
                until(lambda: b.handle.config.theme == "light")
                self.assertEqual(a.handle.config.theme, "dark")
                self.assertIs(b.handle, handle)
                b.grid.request(Command(Action.FONT_INCREASE), source="shortcut")
                until(lambda: b.taps[SCALES].get() == (1.0, 10.5))
                self.assertEqual(b.taps[RESETS].get(), (True, False))
                b.host_scale()
                until(lambda: b.taps[SCALES].get() == (1.2, 10.5))
                self.assertEqual(a.taps[SCALES].get(), (1.0, 10.0))
                b.grid.request(Command(Action.SCALE_DECREASE))
                b.reset_font()
                until(lambda: b.taps[SCALES].get() == (1.15, 12.0))
                a.host_scale()
                b.host_scale()
                until(lambda: a.grid.scales == (1.2, 12.0) and b.grid.scales == (1.15, 10.0))
                b.reset_layout()
                until(lambda: b.taps[SCALES].get() == (1.0, 10.0))
                self.assertEqual(b.taps[RESETS].get(), (False, False))
                self.assertIs(b.handle, handle)
                self.assertEqual(copy.call_count, 2)
        self.assertIs(handle.execute(Command(Action.COPY)), Result.STALE)
        self.assertIsNone(a.grid)
        self.assertIsNone(b.grid)


if __name__ == "__main__":
    backend = sys.argv.pop(1)
    unittest.main()
