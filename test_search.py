import unittest

from pyrolyze_tty import Terminal
from pyrolyze_tty.rules import Rule, Style, address
from pyrolyze_tty.search import Desk, Search, Term


class SearchTest(unittest.TestCase):
    def pane(self, cols=14, rows=3, desk=None, name="Build"):
        term = self.enterContext(Terminal(cols=cols, rows=rows))
        s = Search(term, name, desk)
        self.addCleanup(s.close)
        return s

    def test_live(self):
        s = self.pane()
        s.feed(b"error warning\r\nerror timeout\r\nretry retry\r\nretry\r\nlast line\r\nclick")
        terms = tuple(Term(x, x) for x in ("error", "warning", "timeout", "retry"))
        s.configure(terms)
        s.finish()
        self.assertEqual([x.count for x in s.summary()], [2, 1, 1, 3])
        hit = s.page("error")[1]
        self.assertTrue(s.reveal(hit))
        s.feed(b"\r\nerror warning retry")
        self.assertFalse(s.reveal(hit))
        s.finish()
        self.assertEqual([x.count for x in s.summary()], [3, 2, 1, 4])
        self.assertEqual(s.summary()[0].ordinal, 2)
        s.configure(terms[1:])
        s.configure(terms)
        s.finish()
        self.assertFalse(s.reveal(hit))

    def test_cells(self):
        s = self.pane()
        s.feed("123456789012error\r\n界界 é aaa\r\ntime\r\nout".encode())
        s.configure(tuple(Term(x, x) for x in ("ERROR", "界", "é", "aa", "timeout")))
        s.finish()
        self.assertEqual([x.count for x in s.summary()], [1, 2, 1, 2, 0])
        self.assertEqual(s.page("ERROR")[0].spans, ((0, 12, 14), (1, 0, 3)))
        self.assertEqual(s.page("界")[1].spans, ((2, 2, 4),))
        s.feed(b"\x1b[?1049h\x1b[Halt")
        s.finish()
        self.assertEqual(s.summary()[0].count, 0)
        s.feed(b"\x1b[?1049l")
        s.finish()
        self.assertEqual(s.summary()[0].count, 1)

    def test_scope_and_revision(self):
        desk = Desk()
        a, b = self.pane(desk=desk), self.pane(desk=desk, name="Test")
        a.feed(b"timeout\r\n" * 4)
        b.feed(b"timeout\r\nerror")
        terms = tuple(Term(k, k) for k in ("error", "warning", "timeout", "retry", "time"))
        desk.configure(terms, [b, a])
        for p in desk.targets:
            p.finish()
        desk.active = "timeout"
        hit = a.page("timeout")[2]
        a.reveal(hit)
        self.assertEqual(a.summary()[2].ordinal, 3)
        with self.assertRaises(ValueError):
            desk.configure(terms * 2)
        desk.configure(terms[:1] + terms[2:])
        self.assertTrue(a.valid(hit))
        desk.step()
        desk.step()
        self.assertEqual(desk.current, b.page("timeout")[0])
        desk.all_terms = True
        desk.step()
        self.assertEqual(desk.current, b.page("time")[0])
        b.close()
        self.assertFalse(b.valid(desk.current))
        desk.step()
        self.assertEqual(desk.current, a.page("timeout")[0])
        a.mutate(a.terminal.resize, 7, 4)
        a.finish()
        self.assertFalse(a.valid(hit))
        self.assertEqual(a.summary()[1].ordinal, 1)

    def paint(self, s):
        from pyrolyze_tty.core import snapshot
        from pyrolyze_tty.viewport import ScrollState

        bar = s.terminal.get("scrollbar", "GhosttyTerminalScrollbar")
        s.project(snapshot(s.terminal)[0], ScrollState(bar.offset, bar.len, bar.total))
        return s.decorations

    def test_urls(self):
        s = self.pane(18, 6)
        s.feed(
            b"\x1b]8;;https://example.org/real\x1b\\https://fake.org\x1b]8;;\x1b\\\r\n(https://hello.org/a(b))."
        )
        self.assertEqual(
            [(d.text, d.destination) for d in self.paint(s)],
            [
                ("https://fake.org", "https://example.org/real"),
                ("https://hello.org/a(b)", "https://hello.org/a(b)"),
            ],
        )
        s.set_rules(())
        self.assertFalse(self.paint(s))
        for value in (
            "file://a",
            "http://u@a",
            "https://[::1]bad",
            "https://a:70000",
            "http://a\n",
            "http://a\\b",
            "http:///bad",
            "http://a/%00",
            "http://a/%z",
        ):
            self.assertIsNone(address(value), value)
        self.assertEqual(address("HTTPS://BÜCHER.de"), "https://xn--bcher-kva.de")

    def test_worker(self):
        from time import monotonic, sleep

        from pyrolyze_tty.rule_worker import LIMIT, unpack
        from pyrolyze_tty.rules import Decoration

        s = self.pane(36, 2)
        s.feed("界 src/main.py:42".encode())
        rule = Rule("code", "regex", r"(?P<path>src/\w+\.py):(\d+)", Style("#11ccff"), ("context",))
        s.set_rules((rule,))
        with self.assertRaises(ValueError):
            s.set_rules((Rule("bad", "regex", "("),))
        self.paint(s)
        deadline = monotonic() + 4
        while s.rule_jobs or s.task:
            self.assertLess(monotonic(), deadline)
            s.tick()
            sleep(0.005)
        (match,) = s.decorations
        self.assertEqual(match.captures(), (("src/main.py", "42"), (("path", "src/main.py"),)))
        self.assertEqual(match.spans, ((0, 3, 17),))
        w = s.worker
        line = "a" * (60 * 1024)
        pattern = "(?=(.*))"
        # Keep serialization deterministic on slow hosts, separately test the
        # 100 ms timeout with the full pathological workload.
        data = w.submit(pattern * 100 + ".", "a" * 256).result(timeout=5)
        self.assertLessEqual(len(data), LIMIT)
        first = next(unpack(w.submit("^" + pattern * 100 + ".", line).result(timeout=5), line))
        with self.assertRaises(ValueError):
            Decoration(rule, (), "a", None, line.encode(), first[2]).captures()
        with self.assertRaises(ValueError):
            w.submit(pattern * 140 + ".", "a" * 256).result(timeout=5)
        for regex in ["(a+)+b"]:
            with self.assertRaises(ValueError):
                w.submit(regex, line).result(timeout=5)
        self.assertTrue(w.submit("ok", "ok").result(timeout=5).startswith(b"M"))

    def test_output_during_search(self):
        s = self.pane(80, 24)
        s.feed((b"aa " * 20 + b"\r\n") * 120)
        s.configure((Term("x", "aa"),))
        while not s.page("x") and s.jobs:
            s.tick()
        hit = s.page("x")[0]
        s.reveal(hit)
        s.feed(b"\x1b[?1049h\x1b[Haa")
        s.finish()
        self.assertFalse(s.valid(hit))
        self.assertEqual(s.summary()[0].count, 1)
        s.feed(b"\x1b[?1049l")
        while s.busy():
            pass
        self.assertEqual(s.summary()[0].count, 2400)
        s.feed(b"aa\r\n")
        s.finish()
        self.assertEqual(s.summary()[0].count, 2401)
        s.reveal(s.page("x", 2400)[0])
        s.feed(b"\x1b[A\rxx")
        s.finish()
        self.assertEqual(s.summary()[0].ordinal, 0)
        s.reveal(s.page("x")[0])
        s.feed(b"unrelated\r\n" * 3000)
        s.finish()
        self.assertEqual(s.summary()[0].count, 0)
