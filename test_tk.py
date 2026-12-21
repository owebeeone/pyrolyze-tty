"""Tk-only integration tests. Run in a separate process from Qt on macOS."""
import os
import shutil
import sys
import time
import unittest
from importlib.util import find_spec

if not find_spec("pyrolyze_tk") or not find_spec("_tkinter"):
    raise unittest.SkipTest("Tk extra or tkinter unavailable")
if sys.platform.startswith("linux") and not os.environ.get("DISPLAY"):
    raise unittest.SkipTest("Tk needs an X display")

from demo import STREAM
from pyrolyze_tty import Terminal, TkTerminalWidget
from pyrolyze_tty.tk_app import session, view

from pyrolyze_tty.core import ResizeMode

WINDOWS = sys.platform == "win32"


# Windows SSH session zero does not map windows. In that environment run
# the canvas and transport tests with explicit host allocations.
UNMAPPED = WINDOWS and os.environ.get("TTY_TEST_UNMAPPED") == "1"


def allocate(window, grid, cols, rows):
    width, height = 48 + cols * grid.cw, 48 + rows * grid.ch
    if UNMAPPED:
        grid.request_resize(width, height)
    else:
        window.geometry(f"{width + grid.master.master.winfo_children()[0].winfo_reqwidth()}x{height}")


def wait(window, grid, condition):
    deadline = time.monotonic() + 12
    while not condition():
        if time.monotonic() > deadline:
            raise AssertionError(f"Timed out at {grid.terminal.size} with {grid.terminal.text()!r}")
        window.update()
        time.sleep(0.01)


class TkTest(unittest.TestCase):
    @unittest.skipIf(UNMAPPED, "requires a mapped canvas")
    def test_scale_geometry_and_handoff(self):
        from unittest.mock import patch
        from pyrolyze_tty.controller import Config, Result
        with Terminal(cols=42, rows=12) as terminal, view(terminal) as (window, grid):
            canvas = grid.canvas
            wait(window, grid, canvas.winfo_ismapped)
            canvas.focus_force()
            window.update()
            initial = grid.metrics
            self.assertEqual((initial.padding, initial.font_pixels, initial.spacing), (24, 17, 4))
            sent, resized = [], []
            grid.on_input = sent.append
            grid.on_resize = lambda *counts: resized.append(counts)
            for key, expected in (("equal" if grid._aqua else "plus", 10.5), ("0" if grid._aqua else "parenright", 10)):
                modifier = "Command" if grid._aqua else "Control-Shift"
                canvas.event_generate(f"<{modifier}-KeyPress-{key}>")
                canvas.event_generate(f"<{modifier}-KeyRelease-{key}>")
                self.assertEqual(grid.scales.font_scale, expected)
            self.assertEqual(grid.metrics, initial)
            self.assertFalse(sent)
            grid.feed(b"AB")
            handle = grid.bind_controller("A", lambda _: None)
            for scale, font_scale, padding, pixels in ((0.7, 5, 17, 9), (1.5, 15, 36, 26), (1.05, 10.5, 25, 18)):
                handle.configure(Config(scale=scale, font_scale=font_scale))
                window.update()
                self.assertEqual(grid.normal.cget("size"), -pixels)
                self.assertEqual(grid.bold.cget("size"), -pixels)
                self.assertEqual((canvas.winfo_x(), canvas.winfo_y()), (padding, padding))
                cols, rows = terminal.size
                self.assertEqual((cols, rows), ((grid.winfo_width() - padding * 2) // grid.cw,
                                                (grid.winfo_height() - padding * 2) // grid.ch))
                self.assertEqual((canvas.winfo_width(), canvas.winfo_height()), (cols * grid.cw, rows * grid.ch))
                for col, item in enumerate(canvas.find_withtag("glyph")):
                    x, y = canvas.coords(item)
                    self.assertEqual((x, y), (col * grid.cw, grid.metrics.spacing // 2))
                    center = int(x) + grid.cw // 2
                    for event in ("<ButtonPress-1>", "<B1-Motion>", "<ButtonRelease-1>"):
                        canvas.event_generate(event, x=center, y=grid.ch // 2, time=(col + 1) * 2000)
                    self.assertEqual(grid.selected_text(), canvas.itemcget(item, "text"))
                for x, y in ((padding - 1, padding), (padding, padding - 1),
                             (padding + cols * grid.cw, padding), (padding, padding + rows * grid.ch)):
                    grid.event_generate("<ButtonPress-1>", x=x, y=y)
                    self.assertEqual(grid.selected_text(), "B")
            resized.clear()
            grid.request_resize(650, 360)
            stale = grid._revision
            handle.close()
            self.assertEqual(grid.scales, (1.05, 10.5))
            handle = grid.bind_controller("B", lambda _: None, Config(scale=1.2, font_scale=13))
            grid._live_resize(stale)
            self.assertEqual(resized, [terminal.size])
            self.assertEqual(grid.selected_text(), "B")
            resized.clear()
            grid.request_resize(720, 390)
            stale = grid._revision
            handle.close()
            grid._live_resize(stale)
            self.assertFalse(resized)
            wait(window, grid, lambda: bool(resized))
            self.assertEqual(resized, [terminal.size])
            self.assertEqual(grid.scales, (1.2, 13))
            with patch.object(grid, "_measure_font", return_value=(None, 0, 0, 0)):
                self.assertIs(grid.configure_controller(Config(family="missing")), Result.INVALID)
            resized.clear()
            grid.request_resize(600, 380)
            stale = grid._revision
            grid.detach()
            grid._live_resize(stale)
            self.assertFalse(resized)

    def test_scale_pixel_refresh_and_resize_failure(self):
        from unittest.mock import patch
        from pyrolyze_tty.controller import Action, Command, Config, Result
        with Terminal(cols=42, rows=10) as terminal, view(terminal) as (window, grid):
            window.update()
            sent, resized = [], []
            grid.on_input = sent.append
            grid.on_resize = lambda *counts: resized.append(counts)
            grid.feed(b"one two")
            grid.select_at(0, 0, start=True, word=True)
            cols, rows = terminal.size
            metrics, _ = grid._prepare_metrics(grid._scale_state.bases(Config(font_scale=15)), None)
            grid.request_resize(48 + cols * metrics.cw, 48 + rows * metrics.ch)
            with patch.object(terminal, "resize", wraps=terminal.resize) as resize:
                grid.configure_controller(Config(font_scale=15))
                resize.assert_called_once_with(cols, rows, metrics.cw, metrics.ch)
            self.assertFalse(resized)
            self.assertEqual(grid.selected_text(), "one")

            def fail(c, r):
                self.assertEqual(terminal.size, (c, r))
                raise OSError("child unavailable")

            grid.on_resize = fail
            grid.request_resize(48 + (cols + 1) * metrics.cw, 48 + rows * metrics.ch)
            grid.apply_size()
            self.assertTrue(grid.resize_error)
            self.assertTrue(grid.canvas.find_withtag("failure"))
            grid._user_input(b"x")
            grid.feed(b"\x1b[6n\x1b[?1000h")
            grid.pointer_press(1, 1, 1, 0)
            self.assertFalse(sent)
            grid.on_resize = lambda *counts: resized.append(counts)
            grid.apply_size()
            self.assertEqual(resized, [(cols + 1, rows)])
            self.assertIsNone(grid.resize_error)
            self.assertFalse(grid.canvas.find_withtag("failure"))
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

    @unittest.skipUnless(sys.platform == "darwin", "Aqua tracking loop")
    def test_tracking_resize(self):
        with Terminal(cols=80, rows=20) as terminal, view(terminal) as (window, grid):
            window.update()
            if grid.tk.call("tk", "windowingsystem") != "aqua":
                self.skipTest("Aqua only")
            from pyrolyze_tty import _tk_tracking as tracking

            # Deliver the tracking callback before the normal Tk timer can run.
            grid.request_resize(48 + 70 * grid.cw, 48 + 17 * grid.ch)
            first = grid._tracking_timer
            grid.request_resize(48 + 74 * grid.cw, 48 + 18 * grid.ch)
            current = grid._tracking_timer
            self.assertIn(current, tracking._callbacks)
            self.assertIsNotNone(grid._pending)
            window.tk.call(grid._live_command)
            self.assertEqual(terminal.size, (74, 18))
            self.assertIsNone(grid._pending)
            self.assertNotIn(current, tracking._callbacks)
            self.assertNotIn(first, tracking._callbacks)
            grid.request_resize(640, 380)
            pending = grid._tracking_timer
            grid.detach()
            self.assertNotIn(pending, tracking._callbacks)

    @unittest.skipIf(UNMAPPED, "requires a mapped surface")
    def test_bare_context_focus(self):
        import tkinter as tk
        with Terminal() as host, view(host) as (root, _), Terminal(cols=30, rows=6) as terminal:
            window = tk.Toplevel(root)
            try:
                other = tk.Entry(window)
                other.pack()
                sent, gestures = [], []
                grid = TkTerminalWidget(window, terminal, on_input=sent.append)
                grid.pack()
                window.update()
                grid.feed(b"one two three")
                canvas = grid.canvas
                trigger = (grid.event_info("<<ContextMenu>>") or
                           ("<Button-2>" if grid._aqua else "<Button-3>",))[0]
                for sequence in ([trigger, "<Control-Button-1>"] if grid._aqua else [trigger]):
                    canvas.bind(sequence, lambda e: gestures.append(e.widget), add="+")
                    grid.select_at(0, 0, start=True, word=True)
                    other.focus_force()
                    window.update()
                    canvas.event_generate(sequence, x=6 * grid.cw, y=1)
                    wait(window, grid, lambda: window.focus_get() is canvas)
                    self.assertEqual(gestures.pop(), canvas)
                    self.assertEqual(grid.selected_text(), "one")
                    window.focus_get().event_generate("<KeyPress-x>")
                    self.assertEqual(sent.pop(), b"x")
            finally:
                window.destroy()

    @unittest.skipIf(UNMAPPED, "requires a mapped surface")
    def test_select_all_ends_drag(self):
        with Terminal(cols=32, rows=6) as terminal, view(terminal) as (window, grid):
            window.update()
            grid.feed(b"one two three")
            send = grid.canvas.event_generate
            for presses in (1, 2):
                send("<ButtonPress-1>", x=1, y=1)
                if presses == 2:
                    send("<ButtonRelease-1>", x=1, y=1)
                    send("<ButtonPress-1>", x=1, y=1)
                    self.assertEqual(grid.selected_text(), "one")
                grid.select_all()
                send("<B1-Motion>", x=2 * grid.cw, y=1)
                send("<ButtonRelease-1>", x=2 * grid.cw, y=1)
                self.assertEqual(grid.selected_text(), "one two three")
                send("<ButtonPress-1>", x=4 * grid.cw, y=1)
                send("<B1-Motion>", x=5 * grid.cw, y=1)
                send("<ButtonRelease-1>", x=5 * grid.cw, y=1)
                self.assertEqual(grid.selected_text(), "tw")

    @unittest.skipIf(UNMAPPED, "requires a mapped surface")
    def test_blocked_shortcuts(self):
        from unittest.mock import patch
        with Terminal(cols=32, rows=6) as terminal, view(terminal) as (window, grid):
            sent = []
            grid.on_input = sent.append
            grid.feed(b"one two three\r\n" * 12)
            grid.canvas.focus_force()
            window.update()
            grid.select_at(0, 0, start=True, word=True)
            keys = [f"<Command-{key}>" if grid._aqua else f"<Control-Shift-{key.upper()}>"
                    for key in "acv"]
            keys += ["<Shift-Prior>", "<Shift-Next>", "<Control-a>", "<KeyPress-x>"]
            with patch.object(grid, "clipboard_get", return_value="paste") as read, \
                    patch.object(grid, "clipboard_clear") as clear, \
                    patch.object(grid, "clipboard_append") as write, patch.object(grid, "scroll_by") as scroll:
                for state in ("_menu_open", "_confirming", "detached"):
                    if state == "detached":
                        grid.detach()
                    else:
                        setattr(grid, state, True)
                    for key in keys:
                        grid.canvas.event_generate(key)
                    self.assertEqual(grid.selected_text(), "one")
                    self.assertFalse(sent)
                    read.assert_not_called()
                    clear.assert_not_called()
                    write.assert_not_called()
                    scroll.assert_not_called()
                    if state != "detached":
                        setattr(grid, state, False)

    @unittest.skipIf(UNMAPPED, "requires a mapped surface")
    def test_activation_and_menu(self):
        import tkinter as tk
        from unittest.mock import patch
        with Terminal(cols=32, rows=6) as terminal, view(terminal) as (window, grid):
            canvas = grid.canvas
            grid.feed(b"one two three\r")
            sent = []
            grid.on_input = sent.append
            trigger = (grid.event_info("<<ContextMenu>>") or ("<Button-3>",))[0]
            for other, theme in ((tk.Toplevel(window), "dark"), (window, "light")):
                grid.set_theme(theme)
                grid.select_at(0, 0, start=True, word=True)
                window.update()
                other.focus_force()
                window.update()
                self.assertEqual(canvas.itemcget("cursor", "outline"), grid.theme.cursor)
                self.assertEqual(canvas.itemcget("cursor", "fill"), "")

                def navigate(x, y):
                    self.assertIs(window.focus_get(), canvas)
                    self.assertEqual(canvas.itemcget("cursor", "outline"), grid.theme.cursor)
                    self.assertEqual(grid.selected_text(), "one")
                    for key in ("Down", "Escape"):
                        canvas.event_generate(f"<KeyPress-{key}>")
                    self.assertFalse(sent)

                with patch.object(grid.popup.widget, "tk_popup", side_effect=navigate) as popup:
                    canvas.event_generate(trigger, x=5, y=5)
                    wait(window, grid, lambda: popup.called)
                    popup.assert_called_once()
                window.update()
                self.assertEqual(canvas.itemcget("cursor", "fill"), grid.theme.cursor)
                canvas.event_generate("<KeyPress-x>")
                self.assertEqual(sent.pop(), b"x")
            grid.feed(b"\x1b[?25l")
            window.focus_force()
            window.update()
            self.assertFalse(canvas.find_withtag("cursor"))
            with patch.object(grid, "activate"), patch.object(grid.popup.widget, "tk_popup") as popup:
                canvas.event_generate(trigger, x=5, y=5)
                grid.detach()
                window.update()
                self.assertIsNone(grid.popup._pending)
                popup.assert_not_called()

    @unittest.skipIf(UNMAPPED, "requires a mapped surface")
    def test_terminal_menu(self):
        from unittest.mock import patch
        with session() as (window, grid, child):
            wait(window, grid, lambda: grid.canvas.winfo_ismapped())
            menu = grid.popup.widget
            end = menu.index("end")
            self.assertIs(grid.resize_mode, ResizeMode.PAUSE)
            self.assertEqual(menu.getvar(menu.entrycget(end, "variable")), "PAUSE")
            for index, mode in enumerate(ResizeMode, end - 2):
                menu.invoke(index)
                self.assertIs(grid.resize_mode, mode)
            if menu.type(5) != "radiobutton":
                self.skipTest("No alternate monospace font")
            if grid.event_info("<<ContextMenu>>"):
                with patch.object(menu, "tk_popup") as popup:
                    grid.canvas.event_generate(grid.event_info("<<ContextMenu>>")[0], x=10, y=10)
                    wait(window, grid, lambda: popup.called)
                    popup.assert_called_once()
            original = grid.normal.actual("family")
            for index in (5, 4):
                menu.invoke(index)
                self.assertEqual(grid.normal.actual("family"), menu.entrycget(index, "label"))
                self.assertEqual(grid.bold.actual("family"), grid.normal.actual("family"))
                self.assertEqual(grid.terminal.size, ((grid.winfo_width() - 48) // grid.cw,
                                                      (grid.winfo_height() - 48) // grid.ch))
            self.assertEqual(grid.normal.actual("family"), original)
            self.assertIsNone(child.poll())

    def test_history_and_clipboard(self):
        from unittest.mock import patch
        with Terminal(cols=50, rows=13) as terminal, view(terminal, theme="light") as (window, grid):
            window.update()
            grid.feed(b"history\r\n" + b"row\r\n" * 25)
            bar = grid.master.master.winfo_children()[0]
            self.assertEqual(grid.canvas.cget("background"), "#fafafa")
            self.assertGreater(bar.get()[0], 0)
            window.tk.call(bar["command"], "moveto", 0)
            self.assertEqual(grid.scroll_state.offset, 0)
            self.assertFalse(grid.canvas.find_withtag("cursor"))
            menu = grid.popup.widget
            window.tk.call(menu["postcommand"])
            self.assertEqual(menu.entrycget(0, "state"), "disabled")
            self.assertEqual(menu.entrycget(1, "state"), "normal")
            grid.select_at(0, 0, start=True)
            grid.select_at(6 * grid.cw, 0)
            self.assertTrue(grid.canvas.find_withtag("selection"))
            end = menu.index("end")
            for index, color in ((end - 4, "#101620"), (end - 5, "#fafafa")):
                menu.invoke(index)
                wait(window, grid, lambda: grid.canvas.cget("background") == color)
                self.assertEqual(grid.selected_text(), "history")
                self.assertEqual(grid.scroll_state.offset, 0)
            if not UNMAPPED:
                window.focus_force()
                window.update()
                with patch.object(menu, "tk_popup") as popup:
                    trigger = grid.event_info("<<ContextMenu>>") or ("<Button-3>",)
                    grid.event_generate(trigger[0], x=5, y=5)
                    wait(window, grid, lambda: popup.called)
                    popup.assert_called_once()
                window.update()
                self.assertIs(window.focus_get(), grid.canvas)
                self.assertEqual(grid.selected_text(), "history")
            window.tk.call(menu["postcommand"])
            self.assertEqual(menu.entrycget(0, "state"), "normal")
            with patch.object(grid, "clipboard_clear"), patch.object(grid, "clipboard_append") as put:
                menu.invoke(0)
                put.assert_called_once_with("history")
                if not UNMAPPED:
                    grid.canvas.focus_force()
                    window.update()
                    aqua = grid.tk.call("tk", "windowingsystem") == "aqua"
                    grid.canvas.event_generate("<KeyPress-Shift_L>")
                    grid.canvas.event_generate("<Command-c>" if aqua else "<Control-Shift-C>")
                    self.assertEqual(put.call_count, 2)
                menu.invoke(2)
                self.assertTrue(grid.selected_text().startswith("history\nrow"))
                self.assertEqual(put.call_count, 2 if not UNMAPPED else 1)
                if not UNMAPPED:
                    grid.clear_selection()
                    grid.canvas.event_generate("<Command-a>" if aqua else "<Control-Shift-A>")
                    grid.canvas.event_generate("<Command-c>" if aqua else "<Control-Shift-C>")
                    self.assertTrue(grid.selected_text().startswith("history\nrow"))
                    self.assertEqual(put.call_args.args, (grid.selected_text(),))
            sent = []
            grid.on_input = sent.append
            with patch.object(grid, "clipboard_get", return_value="abc"):
                window.focus_set()
                menu.invoke(1)
            if not UNMAPPED:
                window.update()
                self.assertIs(window.focus_get(), grid.canvas)
                grid.canvas.event_generate("<KeyPress-x>")
                self.assertEqual(sent.pop(), b"x")
            self.assertEqual(sent, [b"abc"])
            self.assertEqual(bar.get()[1], 1)
            window.tk.call(menu["postcommand"])
            self.assertEqual(menu.entrycget(0, "state"), "disabled")

    @unittest.skipIf(UNMAPPED, "needs a mapped canvas")
    def test_word_drag_focus(self):
        with Terminal(cols=50, rows=13) as terminal, view(terminal) as (window, grid):
            grid.feed(b"one two three")
            canvas = grid.canvas
            wait(window, grid, canvas.winfo_ismapped)
            window.focus_force()
            window.update()
            for event in ("<ButtonPress-1>", "<ButtonRelease-1>", "<ButtonPress-1>"):
                canvas.event_generate(event, x=5 * grid.cw + 1, y=1)
            window.update()
            self.assertIs(window.focus_get(), canvas)
            self.assertEqual(grid.selected_text(), "two")
            for x, text in ((10, "two three"), (1, "one two")):
                canvas.event_generate("<B1-Motion>", x=x * grid.cw + 1, y=1)
                self.assertEqual(grid.selected_text(), text)
            canvas.event_generate("<ButtonRelease-1>", x=grid.cw + 1, y=1)
            grid.feed(b"!" + b"\r\nmore" * 25)
            self.assertTrue(grid.can_copy)
            self.assertEqual(grid.selected_text(), "one two")
            allocate(window, grid, 40, 10)
            wait(window, grid, lambda: terminal.size == (40, 10))
            grid.scroll_to(0)
            self.assertTrue(canvas.find_withtag("selection"))
            self.assertEqual(grid.selected_text(), "one two")
            grid.feed(b"\x1b[3J")
            self.assertFalse(grid.can_copy)

    def test_canvas(self):
        with Terminal(cols=50, rows=13) as terminal, view(terminal) as (window, grid):
            self.assertIsInstance(grid, TkTerminalWidget)
            replies = []
            grid.on_input = replies.append
            grid.feed(STREAM + b"\x1b[6n")
            canvas = grid.canvas
            window.update_idletasks()
            self.assertEqual(replies, [b"\x1b[12;13R"])
            self.assertEqual(grid.cget("background"), "#ab714e")
            self.assertEqual(int(canvas.place_info()["x"]), 24)
            self.assertEqual(int(canvas.place_info()["y"]), 24)
            self.assertEqual(canvas.coords("cursor")[:2], [12 * grid.cw, 11 * grid.ch])
            self.assertEqual(canvas.itemcget("background", "fill"), "#cc6666")
            colors = {canvas.itemcget(i, "fill") for i in canvas.find_withtag("glyph")}
            self.assertIn("#ffae5f", colors)
            self.assertIn("#b9ca4a", colors)

    @unittest.skipIf(UNMAPPED, "requires a visible desktop for native Tk key events")
    @unittest.skipIf(UNMAPPED, "requires a mapped surface")
    def test_scale_menu_with_shell(self):
        with session() as (window, grid, child):
            wait(window, grid, lambda: grid.terminal.text().strip())
            menu = grid.popup.widget

            def item(label):
                grid.popup.prepare()
                return next(i for i in range(menu.index("end") + 1)
                            if menu.type(i) == "command" and menu.entrycget(i, "label").startswith(label))

            def enabled(label):
                return menu.entrycget(item(label), "state") == "normal"

            def choose(label):
                menu.invoke(item(label))

            self.assertTrue(menu.entrycget(item("Increase Font (10)"), "accelerator"))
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
            grid.on_input(query)
            wait(window, grid, lambda: expected in grid.terminal.text().splitlines())
            choose("Reset Layout")
            self.assertEqual(grid.scales, (1.0, 11.5))
            choose("Reset Font")
            self.assertEqual(grid.scales, (1.0, 10.0))
            self.assertIsNone(child.poll())

    def test_reentrant_release(self):
        from unittest.mock import patch
        from pyrolyze_tty.controller import Chord, Config, HostAction
        from types import SimpleNamespace
        with Terminal(cols=24, rows=6) as t, view(t) as (w, grid):
            w.update()
            grid.canvas.focus_force()
            w.update()
            event = SimpleNamespace(keycode=120, keysym="F9", time=123, char="", state=0)
            grid._x11, grid._aqua = True, False

            def press():
                grid._key(event)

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
            grid._release_job = grid.after(5, grid._finish_release)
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
                grid._press(SimpleNamespace(state=0, x=1, y=1, num=1))
            self.assertFalse(grid._attached)
            self.assertFalse(grid._dragging)

    def test_input_ownership(self):
        from unittest.mock import patch
        from pyrolyze_tty.controller import SHIFT, Action, Chord, Command, Config, HostAction, Result
        with Terminal(cols=32, rows=6) as terminal, view(terminal) as (window, grid):
            window.update()
            canvas = grid.canvas
            canvas.focus_force()
            window.update()
            sent, requests, replies = [], [], []
            grid.on_input = sent.append
            build = HostAction("build")
            config = Config(host_action_ids=frozenset({"build"}),
                            mappings=((Chord("1", SHIFT), build), (Chord("/", SHIFT), build)))

            def receive(event):
                if event.kind == "request":
                    requests.append(event.value)
                    if event.value == Command(Action.PASTE):
                        window.focus_set()
                        window.update()
                        canvas.focus_set()
                        window.update()
                        replies.append(handle.execute(event.value, request=event))

            def punctuation():
                for name in ("exclam", "question"):
                    for kind in ("KeyPress", "KeyRelease"):
                        canvas.event_generate(f"<Shift-{kind}-{name}>")

            handle = grid.bind_controller("B", receive, config)
            if window.tk.call("tk", "windowingsystem") == "win32":
                from types import SimpleNamespace
                self.assertEqual(grid._mods(SimpleNamespace(state=8)), 0)  # Num Lock
                grid._repeat.last = (120, True)
                self.assertTrue(grid._repeat.consume(120))
                self.assertFalse(grid._repeat.consume(120))
            punctuation()
            self.assertEqual(requests, [build, build])
            self.assertFalse(sent)
            handle.configure(Config())
            punctuation()
            self.assertEqual(sent, [b"!", b"?"])
            sent.clear()
            with patch.object(grid, "clipboard_get") as clipboard:
                for source in ("shortcut", "menu"):
                    grid.request(Command(Action.PASTE), source)
                self.assertEqual(replies, [Result.STALE, Result.STALE])
                clipboard.assert_not_called()
                clipboard.side_effect = lambda: window.focus_set() or "cancel"
                handle.execute(Command(Action.PASTE))
                self.assertFalse(sent)
                clipboard.side_effect = lambda: "independent"
                handle.execute(Command(Action.PASTE))
                self.assertEqual(sent, [b"independent"])
            sent.clear()
            grid.feed(b"\x1b[?1002h\x1b[?1006h")
            right = 2 if grid._middle == 3 else 3
            for sequence in ("<Button-1>", f"<Button-{right}>", "<ButtonRelease-1>", "<ButtonRelease-4>"):
                canvas.event_generate(sequence, x=1, y=1)
            canvas.event_generate("<Motion>", x=grid.cw + 1, y=1)
            canvas.event_generate(f"<ButtonRelease-{right}>", x=1, y=1)
            self.assertEqual(sent, [b"\x1b[<0;1;1M", b"\x1b[<0;1;1m", b"\x1b[<2;1;1M",
                                    b"\x1b[<34;2;1M", b"\x1b[<2;1;1m"])
            if grid._aqua:
                sent.clear()
                canvas.event_generate("<Control-Button-1>", x=1, y=1)
                canvas.event_generate("<ButtonRelease-1>", x=1, y=1)
                self.assertEqual(sent, [b"\x1b[<2;1;1M", b"\x1b[<2;1;1m"])

    @unittest.skipIf(UNMAPPED, "requires a visible desktop for native Tk key events")
    def test_controller_input(self):
        from unittest.mock import patch
        from pyrolyze_tty.controller import Action, Chord, Command, Config, HostAction, TrustedBytes
        with Terminal(cols=32, rows=6) as terminal, view(terminal) as (window, grid):
            window.update()
            canvas = grid.canvas
            canvas.focus_force()
            window.update()
            sent, events = [], []
            grid.on_input = sent.append
            build = HostAction("build")
            config = Config(host_action_ids=frozenset({"build"}),
                            mappings=((Chord("F2"), build), (Chord("F4"), TrustedBytes(b"test"))))
            handle = grid.bind_controller("B", events.append, config)
            for key in ("F2", "F4", "Tab", "Control-a"):
                canvas.event_generate(f"<{key}>")
            grid.feed(b"\x1b[6n")
            self.assertEqual(sent, [b"test", b"\t", b"\x01", b"\x1b[1;1R"])
            self.assertEqual([e.value for e in events if e.kind == "request"], [build])
            sent.clear()
            grid.feed(b"one two\x1b[?1002h\x1b[?1006h")
            trigger = (grid.event_info("<<ContextMenu>>") or ("<Button-3>",))[0]
            with patch.object(grid.popup.widget, "tk_popup") as popup:
                canvas.event_generate(trigger, x=1, y=1)
                canvas.event_generate("<ButtonRelease-3>", x=1, y=1)
                popup.assert_not_called()
            self.assertEqual(sent, [b"\x1b[<2;1;1M", b"\x1b[<2;1;1m"])
            canvas.event_generate("<Shift-Button-1>", x=1, y=1)
            canvas.event_generate("<B1-Motion>", x=grid.cw * 2, y=1)
            canvas.event_generate("<ButtonRelease-1>", x=grid.cw * 2, y=1)
            self.assertEqual(grid.selected_text(), "one")
            self.assertEqual(len(sent), 2)
            sent.clear()
            with patch.object(grid, "clipboard_get", return_value="one\ntwo"), patch(
                    "pyrolyze_tty.tk_widget.messagebox.askyesno", side_effect=lambda *a, **kw: handle.close() or True):
                handle.execute(Command(Action.PASTE))
            self.assertFalse(sent)
            canvas.event_generate("<F2>")
            self.assertEqual(sent, [b"\x1bOQ"])

    @unittest.skipIf(UNMAPPED, "requires a visible desktop for native Tk key events")
    def test_keys(self):
        with Terminal(cols=50, rows=13) as terminal, view(terminal) as (window, grid):
            replies = []
            grid.on_input = replies.append
            canvas = grid.canvas
            wait(window, grid, lambda: canvas.winfo_ismapped())
            canvas.focus_force()
            window.update()
            for key in ("Left", "Tab", "BackSpace", "Return"):
                canvas.event_generate(f"<KeyPress-{key}>")
            canvas.event_generate("<Control-KeyPress-c>")
            self.assertEqual(replies, [b"\x1b[D", b"\t", b"\x7f", b"\r", b"\x03"])

    def test_live_shell(self):
        with session() as (window, grid, child):
            def ready():
                return ">" in grid.terminal.text() if WINDOWS else grid.terminal.text().strip()

            wait(window, grid, ready)
            grid.on_input(b"7*6\r" if WINDOWS else b"echo $((7*6))\r")
            wait(window, grid, lambda: "42" in grid.terminal.text().splitlines())
            for i in range(1, 31):
                allocate(window, grid, 60 + i, 10 + i // 2)
                window.update_idletasks()
            wait(window, grid, lambda: grid.terminal.size == (90, 25))
            grid.on_input(b"[Console]::WindowWidth*100+[Console]::WindowHeight\r" if WINDOWS
                          else b"stty size\r")
            expected = "9025" if WINDOWS else "25 90"
            wait(window, grid, lambda: expected in grid.terminal.text().splitlines())
            grid.on_input(b"exit\r")
            timed_out = []
            timeout = window.after(8000, lambda: (timed_out.append(True), window.quit()))
            window.mainloop()
            window.after_cancel(timeout)
            self.assertFalse(timed_out)
        self.assertEqual(child.returncode, 0)

    @unittest.skipUnless(shutil.which("vim") or shutil.which("vi"), "requires Vim")
    def test_vim_resize(self):
        with session() as (window, grid, child):
            wait(window, grid, lambda: grid.terminal.text().strip())
            editor = "vim" if shutil.which("vim") else "vi"
            grid.on_input((editor + " -Nu NONE -i NONE -n -c 'set shortmess+=I laststatus=2' "
                           "-c 'normal! gg'\r").encode())

            def markers():
                return [item for item in grid.canvas.find_withtag("glyph")
                        if grid.canvas.itemcget(item, "text") == "~"]

            wait(window, grid, lambda: len(markers()) == 15)
            for mode in (ResizeMode.LIVE, ResizeMode.PAUSE):
                grid.resize_mode = mode
                allocate(window, grid, 62, 13)
                wait(window, grid, lambda: len(markers()) == 10)
                for i in range(1, 31):
                    allocate(window, grid, 62 + i, 13 + i // 2)
                    window.update()
                    time.sleep(0.005)
                if mode is ResizeMode.LIVE:
                    self.assertNotEqual(grid.terminal.size, (62, 13), "no resize during drag")
                wait(window, grid, lambda: len(markers()) == 25)
                self.assertEqual(grid.terminal.size, (92, 28))
                self.assertEqual(grid.terminal.text().splitlines()[1:26], ["~"] * 25)
            grid.on_input(b":q!\r")
            wait(window, grid, lambda: not markers())
        self.assertIsNotNone(child.poll())

    def test_close_under_load(self):
        with session("cmd" if WINDOWS else "sh") as (window, grid, child):
            wait(window, grid, lambda: grid.terminal.text().strip())
            grid.on_input(b"for /L %i in (1,1,50000) do @echo burst%i\r" if WINDOWS
                          else b"i=0; while [ $i -lt 50000 ]; do echo burst$i; i=$((i+1)); done\r")
            wait(window, grid, lambda: any(line.startswith("burst")
                                           for line in grid.terminal.text().splitlines()))
            # Let the output pipe fill before closing the GUI.
            time.sleep(0.2)
        self.assertIsNotNone(child.poll())
