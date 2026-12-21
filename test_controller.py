"""Toolkit-independent controller traces and installed Ghostty encoder probes."""
import unittest
from dataclasses import replace

from ghostty import Terminal
from pyrolyze_tty.controller import (
    ALT, CTRL, SHIFT, Action, Chord, Command, Config, HostAction, PassThrough, Result, TrustedBytes,
)
from pyrolyze_tty.viewport import Viewport


class Pane(Viewport):
    cw, ch = 10, 20

    def __init__(self, terminal):
        self.terminal = terminal
        self._attached = True
        self.sent = []
        self._send = self.sent.append
        self.copies = []
        self.themes = []
        self.set_theme = self.themes.append
        self.focus = True
        self._start_input()

    def owns_keyboard(self):
        return self.focus

    def refresh_selection(self):
        pass

    def refresh(self):
        self.publish()

    def cancel_context(self):
        pass

    def copy(self):
        self.copies.append(self.selected_text())

    def detach(self):
        if self._attached:
            self._attached = False
            self._stop_input()


class ControllerTest(unittest.TestCase):
    def setUp(self):
        self.pane = self.new_pane()

    def new_pane(self):
        pane = Pane(self.enterContext(Terminal(cols=10, rows=5)))
        self.addCleanup(pane.detach)
        return pane

    def test_reentrant_disposal_during_releases(self):
        from unittest.mock import patch
        pane = self.pane
        pane.feed(b"\x1b[>3u")
        pane.key_input(1, Chord("Up"))
        pane.key_input(2, Chord("Down"))
        encoder = pane._encoders
        outputs = []

        def stop(data):
            outputs.append(data)
            pane.detach()

        release = encoder.key

        def checked_release(*args, **kwargs):
            self.assertTrue(pane._attached)
            return release(*args, **kwargs)

        pane._send = stop
        with patch.object(encoder, "key", side_effect=checked_release) as encode:
            pane.retire_input()
            self.assertEqual(encode.call_count, 1)
        self.assertEqual(outputs, [b"\x1b[1;1:3A"])

    def test_copy_observers_can_dispose_on_invalidation(self):
        for kind in ("controller", "callback"):
            for operation in ("key", "feed", "resize"):
                with self.subTest(kind=kind, operation=operation):
                    pane = self.new_pane()
                    pane.feed(b"row\r\n" * 10)
                    pane.scroll_to(0)
                    pane.select_all()
                    closed = []

                    def dispose(available):
                        if not available:
                            closed.append(pane.scroll_state)
                            pane.detach()
                            pane.terminal.close()

                    if kind == "controller":
                        pane.bind_controller("B", lambda e: dispose(e.value) if e.kind == "copy_available" else None)
                    else:
                        pane.on_copy_available = dispose
                    if operation == "key":
                        pane.key_input(1, Chord("A"), "a")
                        self.assertEqual(closed[0].offset, closed[0].bottom)
                        self.assertFalse(pane.sent)
                    elif operation == "feed":
                        pane.feed(b"\x1b[3J")
                    else:
                        # Force the unavailable-ref path on reflow.
                        from unittest.mock import patch
                        with patch("pyrolyze_tty.viewport._position", return_value=None):
                            pane.resize_grid(128, 128, lambda *_: self.assertTrue(pane._attached))
                    self.assertEqual(len(closed), 1)

    def test_request_is_single_use_and_reentrant_facts_are_queued(self):
        p = self.pane
        events, replies = [], []

        def receive(event):
            events.append(event)
            if event.kind == "request":
                replies.append(handle.execute(event.value, request=event))
                self.assertIs(events[-1], event)
                replies.append(handle.execute(event.value, request=event))

        handle = p.bind_controller("B", receive)
        self.assertEqual([e.kind for e in events], ["focus", "copy_available", "viewport"])
        p.feed(b"content")
        p.request(Command(Action.SELECT_ALL))
        self.assertEqual(events[-1].kind, "copy_available")
        for _ in range(2):
            p.request(Command(Action.COPY))
        self.assertEqual(replies, [Result.APPLIED, Result.STALE] * 3)
        self.assertEqual(handle.configure(Config(theme="light")), Result.APPLIED)
        handle.configure(Config(theme="light"))
        self.assertEqual(p.themes, ["light"])
        self.assertEqual(p.copies, ["content", "content"])
        self.assertEqual([e.serial for e in events], list(range(1, len(events) + 1)))
        self.assertTrue(all(e.pane_id == "B" and e.generation == handle.generation for e in events))
        self.assertFalse(p.sent)
        with self.assertRaises(RuntimeError):
            p.bind_controller("A", receive)
        handle.close()
        handle.close()
        self.assertEqual(handle.execute(Command(Action.COPY)), Result.STALE)
        p.request(Command(Action.COPY))
        self.assertEqual(len(p.copies), 3)
        again = p.bind_controller("B", receive)
        self.assertNotEqual(again.generation, handle.generation)
        self.assertEqual(again.execute(Command(Action.COPY), request=events[5]), Result.STALE)

    def test_registration_and_lost_release(self):
        a, b = self.new_pane(), self.pane
        chord, build = Chord("F2"), HostAction("build")
        config = Config(host_action_ids=frozenset({"build"}), mappings=((chord, build),))
        typo = replace(config, mappings=((chord, HostAction("biuld")),))
        with self.assertRaises(ValueError):
            b.bind_controller("B", lambda _: None, typo)
        calls = []

        def receive(event):
            if event.kind == "request":
                calls.append(event.value)
                b.retire_input()

        h = b.bind_controller("B", receive, config)
        for invalid in (typo, replace(config, host_action_ids=frozenset()),
                        replace(config, mappings=config.mappings * 2),
                        replace(config, theme="blue"), Config(mappings=((Chord("F2"), b"unsafe"),)),
                        Config(mappings=((Chord("X", 16), build),)), Config(mappings=([chord, build],))):
            self.assertEqual(h.configure(invalid), Result.INVALID)
            self.assertIs(h.config, config)
        for _ in range(2):
            b.key_input(1, chord)
            b.key_input(1, chord, repeat=True)
            a.key_input(1, chord, repeat=True)
            a.key_input(1, chord, release=True)
        self.assertEqual(calls, [build, build])
        self.assertFalse(a.sent or b.sent)
        self.assertEqual(h.configure(Config()), Result.APPLIED)
        self.assertEqual(h.request(build, "menu"), Result.INVALID)
        h.configure(config)
        h.close()
        b.bind_controller("B", receive)
        for grid in (a, b):
            grid.key_input(1, chord)
            self.assertEqual(grid.sent, [b"\x1bOQ"])

    def test_failure_detach_and_expired_reply(self):
        p = self.pane
        requests = []

        def fail(event):
            if event.kind == "request":
                requests.append(event)
                raise ValueError("private contents")

        handle = p.bind_controller("B", fail)
        with self.assertLogs("pyrolyze_tty.controller") as logs:
            p.request(Command(Action.PASTE))
        self.assertNotIn("private contents", str(logs.output))
        self.assertIs(handle.execute(requests[0].value, request=requests[0]), Result.STALE)
        handle.close()

        def close(event):
            if event.kind == "request":
                p.detach()
                results.append(handle.execute(event.value, request=event))

        results = []
        handle = p.bind_controller("B", close)
        p.request(Command(Action.PASTE))
        self.assertEqual(results, [Result.STALE])
        self.assertFalse(p.sent)

    def test_mapping_latch_reply_and_passthrough(self):
        p = self.pane
        page = Chord("PageUp", SHIFT)
        h = p.bind_controller("B", lambda _: None, Config(mappings=(
            (Chord("a"), Chord("C", CTRL)), (Chord("C", CTRL), TrustedBytes(b"other")),
            (page, PassThrough()), (Chord("F3"), TrustedBytes(b"abc")))))
        p.key_input(1, Chord("A"), "a")
        p.key_input(2, page)
        p.key_input(3, Chord("F3"))
        h.configure(Config())
        p.key_input(3, Chord("F3"), repeat=True)
        p.key_input(3, Chord("F3"), release=True)
        p.key_input(3, Chord("F3"), repeat=True)
        p.key_input(3, Chord("F3"))
        self.assertEqual(p.sent, [b"\x03", b"\x1b[5;2~", b"abc", b"abc", b"\x1bOR"])

    def test_native_keys(self):
        p = self.pane
        special = {"Home": b"[H", "End": b"[F", "PageUp": b"[5~", "PageDown": b"[6~"}
        functions = [b"OP", b"OQ", b"OR", b"OS", *(f"[{n}~".encode() for n in (15, 17, 18, 19, 20, 21, 23, 24))]
        special.update({f"F{i}": data for i, data in enumerate(functions, 1)})
        for key, sequence in special.items():
            p.key_input(key, Chord(key))
            p.key_input(key, Chord(key), release=True)
            self.assertEqual(p.sent.pop(), b"\x1b" + sequence)
        for mods, expected in [(CTRL, b"[1;5A"), (ALT, b"[1;3A"), (SHIFT, b"[1;2A"), (0, b"[A")]:
            p.key_input(1, Chord("Up", mods))
            self.assertEqual(p.sent.pop(), b"\x1b" + expected)
        p.feed(b"\x1b[?1h")
        p.key_input(1, Chord("Up"))
        p.key_input(2, Chord("Tab"))
        p.key_input(3, Chord("C", CTRL), "\x03")
        p.key_input(4, Chord("A", CTRL), "\x01")
        p.key_input(5, Chord(""), "é")
        self.assertEqual(p.sent, [b"\x1bOA", b"\t", b"\x03", b"\x01", "é".encode()])
        p.retire_input()
        p.feed(b"\x1b[>3u")
        p.key_input(1, Chord("Up"))
        p.retire_input()
        p.key_input(1, Chord("Up"), release=True)
        self.assertEqual(p.sent[-2:], [b"\x1b[1;1:1A", b"\x1b[1;1:3A"])

    def test_native_pointer_modes_and_latched_override(self):
        p = self.pane
        self.assertFalse(p.pointer_press(1, 1, 1, 0))
        for mode in (9, 1000, 1002, 1003):
            p.feed(f"\x1b[?{mode}h\x1b[?1006h".encode())
            self.assertTrue(p.pointer_press(2, 1, 21, 0))
            p.pointer_move(200, -10, 0)
            p.pointer_release(2, 200, -10, 0)
            p.pointer_move(21, 41, 0)
            p.pointer_scroll(10, 21, 1, 0, 3)
            expected = [b"\x1b[<2;1;2M"]
            if mode >= 1002:
                expected.append(b"\x1b[<34;10;1M")
            if mode != 9:
                expected.append(b"\x1b[<2;10;1m")
            if mode == 1003:
                expected.append(b"\x1b[<35;3;3M")
            if mode != 9:
                expected.append(b"\x1b[<64;2;2M")
            self.assertEqual(p.sent, expected)
            p.sent.clear()
        self.assertFalse(p.pointer_press(1, 1, 1, SHIFT))
        p.pointer_move(21, 0, 0)
        p.pointer_release(1, 21, 0, 0)
        self.assertFalse(p.sent)
        p.pointer_press(1, 1, 1, 0)
        p.feed(b"\x1b[?1003l")
        p.pointer_release(1, 21, 0, 0)
        self.assertEqual(p.sent, [b"\x1b[<0;1;1M", b"\x1b[<0;1;1m"])
