"""Search state belongs to the terminal session, independent of native widgets."""

from collections import deque
from dataclasses import dataclass
from itertools import count
from time import monotonic

from ghostty._ffi import GhosttyError, lib

from .matches import scan
from .rule_worker import Worker
from .rules import DEFAULT_RULES, Rule, Style, address, lines, matches

_ids = count(1)
COLORS = ("#ffd76a", "#85dfc9", "#ffa2ae", "#a2cbff", "#c9afff")


@dataclass(frozen=True)
class Term:
    id: str
    query: str
    color: str | None = None


@dataclass(frozen=True)
class SearchPlan:
    """Immutable host input. Session IDs keep replacement panes out of old scopes."""

    terms: tuple[Term, ...]
    targets: tuple[int, ...]


@dataclass(frozen=True)
class Hit:
    session: int
    term: str
    revision: int
    generation: int
    ordinal: int
    spans: tuple


@dataclass(frozen=True)
class Summary:
    term: Term
    revision: int
    generation: int
    status: str
    count: int
    current: Hit | None

    @property
    def ordinal(self):
        return self.current.ordinal if self.current else 0


@dataclass(frozen=True)
class Interaction:
    token: int
    pane: str
    binding: int
    rule: str
    revision: int
    text: str
    destination: str | None
    spans: tuple
    captures: tuple
    named: tuple
    gesture: str
    mods: int
    point: tuple


def validate(terms):
    seen = set()
    for term in terms:
        if (
            not isinstance(term, Term)
            or not isinstance(term.id, str)
            or not term.id.strip()
            or term.id in seen
            or not isinstance(term.query, str)
        ):
            raise ValueError("Invalid or duplicate term")
        Style(background=term.color)
        seen.add(term.id)


class Desk:
    """Host order and navigation across an explicit snapshot of participating sessions."""

    def __init__(self):
        self.panes = []
        self.targets = []
        self.terms = ()
        self.active = None
        self.all_terms = False
        self.current = None
        self.panel = None

    def apply(self, plan):
        if not isinstance(plan, SearchPlan):
            raise TypeError("Expected SearchPlan")
        panes = {p.id: p for p in self.panes}
        if any(key not in panes for key in plan.targets):
            return False
        self.configure(plan.terms, [panes[key] for key in plan.targets])
        return True

    def configure(self, terms, targets=None):
        terms = tuple(terms)
        validate(terms)
        targets = self.targets if targets is None else list(targets)
        if any(s not in self.panes for s in targets):
            raise ValueError("Unknown search target")
        previous = self.targets
        self.targets = [s for s in self.panes if s in targets]
        self.terms = terms
        if self.active not in [t.id for t in terms]:
            self.active = terms[0].id if terms else None
        for pane in tuple(self.panes):
            if pane.closed:
                continue
            if pane in self.targets:
                pane.configure(terms)
            elif pane in previous:
                pane.configure(())
        self.update()

    def update(self):
        if self.panel:
            self.panel.sync()

    def results(self):
        for pane in self.targets:
            hits = [
                h
                for t in pane.terms
                if self.all_terms or t.id == self.active
                for h in pane.results.get(t.id, ())
            ]
            yield from sorted(hits, key=lambda h: h.spans[0][:2])

    def step(self, delta=1, *, focus=True):
        hits = list(self.results())
        if not hits:
            return False
        index = hits.index(self.current) + delta if self.current in hits else (0 if delta > 0 else -1)
        hit = hits[index % len(hits)]
        return next(s for s in self.targets if s.id == hit.session).reveal(hit, focus=focus)

    def hide(self):
        if self.panel:
            self.panel.close()


class Search:
    def __init__(self, terminal, name="Terminal", desk=None):
        self.terminal, self.name = terminal, name
        self.desk = desk or Desk()
        self.desk.panes.append(self)
        self.id = next(_ids)
        self.generation = 0
        self.view = self.focus = None
        self.terms = ()
        self.jobs = deque()
        self.results = {}
        self.revisions = {}
        self.current = {}
        self.anchors = {}
        self.failed = set()
        self.closed = False
        self.rules = DEFAULT_RULES
        self.rule_revision = 0
        self.provider = self.menu = self.worker = self.task = None
        self.decorations = []
        self.rule_jobs = deque()
        self.disabled = set()
        self.diagnostic = ""
        self.projection = None
        self.desk.update()

    def summary(self):
        pending = {key for key, _ in self.jobs}
        return tuple(
            Summary(
                t,
                self.revisions[t.id],
                self.generation,
                "failed" if t.id in self.failed else "searching" if t.id in pending else "complete",
                len(self.results.get(t.id, ())),
                self.current.get(t.id) if t.id in self.results else None,
            )
            for t in self.terms
        )

    def page(self, term, offset=0, limit=100):
        return tuple(self.results.get(term, ())[offset : offset + limit])

    def _emit(self, kind, value):
        h = self.view and self.view._handle
        if h and h._callback:
            h._queue_event(kind, value)
            h._drain()

    def publish(self):
        self.desk.update()
        if self.view:
            self.view.refresh()

    def _cancel(self):
        while self.jobs:
            self.jobs.popleft()[1].close()

    def configure(self, terms):
        terms = tuple(terms)
        validate(terms)
        if self.closed:
            raise RuntimeError("Session closed")
        old = {t.id: t.query for t in self.terms}
        self.terms = terms
        self.revisions = {t.id: self.revisions[t.id] for t in terms if t.id in self.revisions}
        stable = {t.id for t in terms if old.get(t.id) == t.query}
        self.anchors = {k: v for k, v in self.anchors.items() if k in stable}
        for _ in range(len(self.jobs)):
            key, job = self.jobs.popleft()
            if key in stable:
                self.jobs.append((key, job))
            else:
                job.close()
        pending = {k for k, _ in self.jobs}
        self.current = {k: v for k, v in self.current.items() if k in stable}
        self.results = {
            t.id: self.results[t.id] for t in terms if t.id in stable and t.id in self.results
        }
        self.failed.clear()
        for term in terms:
            if term.id not in stable:
                self.revisions[term.id] = next(_ids)
            if term.id not in self.results and term.id not in pending:
                self.jobs.append((term.id, scan(self.terminal, term.query)))
        self.tick(notify=False)
        self.publish()

    def tick(self, budget=0.004, *, notify=True):
        deadline = monotonic() + budget
        changed = False
        while self.jobs and monotonic() < deadline:
            key, job = self.jobs.popleft()
            try:
                batch = next(job)
                if batch:
                    hits = self.results.setdefault(key, [])
                    for span in batch:
                        hit = Hit(
                            self.id, key, self.revisions[key], self.generation, len(hits) + 1, span
                        )
                        hits.append(hit)
                        if span[0][:2] == self.anchors.get(key):
                            del self.anchors[key]
                            self.current[key] = hit
                            last = self.desk.current
                            if last and (last.session, last.term) == (self.id, key):
                                self.desk.current = hit
                    changed = True
                self.jobs.append((key, job))
            except StopIteration:
                self.results.setdefault(key, [])
                self.anchors.pop(key, None)
                changed = True
            except (GhosttyError, ValueError, OverflowError, MemoryError):
                job.close()
                self.results.pop(key, None)
                self.current.pop(key, None)
                self.anchors.pop(key, None)
                self.failed.add(key)
                changed = True
        if self.task or self.rule_jobs:
            changed |= self._regex()
        if changed and notify:
            self.publish()
        elif notify and self.desk.panel:
            self.desk.update()
        if self.view and (self.jobs or self.task or self.rule_jobs):
            self.view.wake_search()

    def busy(self):
        """Let the current pass finish before reading another PTY batch."""
        if self.jobs:
            self.tick()
            return True
        return False

    def finish(self):
        while self.jobs:
            self.tick()

    def reveal(self, hit, *, focus=False):
        if not self.valid(hit):
            return False
        old = self.desk.current
        self.anchors.pop(hit.term, None)
        self.current[hit.term] = self.desk.current = hit
        self.desk.active = hit.term
        if old and old.session != self.id:
            for pane in self.desk.targets:
                if pane.id == old.session and pane.view:
                    pane.view.refresh()
        if focus and self.focus:
            self.focus()
        if self.view and self.valid(hit):
            state = self.view.scroll_state
            top, end = hit.spans[0][0], hit.spans[-1][0]
            self.view.scroll_to(
                top if top < state.offset else min(top, max(state.offset, end - state.visible + 1))
            )
            if self.view and self.valid(hit):
                self.view.refresh()
        self.desk.update()
        if self.valid(hit):
            self._emit("match", (hit, len(self.results[hit.term])))
            return True
        return False

    def valid(self, hit):
        return (
            not self.closed
            and isinstance(hit, Hit)
            and type(hit.ordinal) is int
            and isinstance(hit.term, str)
            and hit.ordinal > 0
            and self.page(hit.term, hit.ordinal - 1, 1) == (hit,)
        )

    def feed(self, data):
        self.mutate(self.terminal.feed, data)

    def mutate(self, operation, *args):
        from .viewport import _position, _track_cell

        self._cancel()
        self.menu = self.projection = None
        self.rule_jobs.clear()
        self.generation += 1
        self.results.clear()
        self.failed.clear()
        t = self.terminal
        screen = t.get("active_screen", "GhosttyTerminalScreen")
        refs = {}
        try:
            anchors = dict(self.anchors)
            anchors.update((k, h.spans[0][:2]) for k, h in self.current.items())
            for k, point in anchors.items():
                try:
                    refs[k] = _track_cell(t, point)
                except GhosttyError:
                    pass
            operation(*args)
            self.anchors.clear()
            self.current.clear()
            if screen == t.get("active_screen", "GhosttyTerminalScreen"):
                for k, ref in refs.items():
                    try:
                        start = _position(ref)
                    except GhosttyError:
                        start = None
                    if start:
                        self.anchors[k] = start
            for term in self.terms:
                self.jobs.append((term.id, scan(t, term.query)))
        finally:
            for ref in refs.values():
                lib.ghostty_tracked_grid_ref_free(ref)
        if self.jobs:
            self.tick(notify=False)
            if self.view and self.desk.panel:
                self.view.wake_search()
            elif not self.view:
                self.desk.update()

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.unbind()
        self._cancel()
        if self.worker:
            self.worker.close()
        self.focus = self.provider = self.task = None
        self.results.clear()
        self.current.clear()
        self.desk.panes.remove(self)
        if self in self.desk.targets:
            self.desk.targets.remove(self)
        self.desk.update()

    def unbind(self):
        if self.desk.panel and self.desk.panel.owner is self:
            self.desk.panel.close(restore=False)
        self.focus = self.view = self.menu = self.projection = None
        # A replacement widget can resize the native buffer during construction.
        for key, _ in self.jobs:
            self.results.pop(key, None)
        self._cancel()
        if not self.closed:
            for term in self.terms:
                if term.id not in self.results:
                    self.jobs.append((term.id, scan(self.terminal, term.query)))
        self.rule_jobs.clear()
        self.decorations.clear()
        self.targets = {}

    def set_rules(self, rules, provider=None):
        if self.closed:
            raise RuntimeError("Session closed")
        if provider is not None and not callable(provider):
            raise ValueError("Expected menu provider")
        rules = tuple(rules)
        seen = set()
        for r in rules:
            if (
                not isinstance(r, Rule)
                or not isinstance(r.id, str)
                or not r.id.strip()
                or r.id in seen
                or not isinstance(r.pattern, str)
                or not isinstance(r.gestures, tuple)
                or not isinstance(r.style, Style)
                or r.kind not in ("url", "hyperlink", "literal", "regex")
                or not set(r.gestures) <= {"context", "click"}
                or len(r.pattern.encode()) > 4096
                or (not r.pattern and r.kind in ("literal", "regex"))
            ):
                raise ValueError("Invalid text rule")
            seen.add(r.id)
            if r.kind == "regex":
                self.worker = self.worker or Worker()
                self.worker.validate(r.pattern)
        self.rule_jobs.clear()
        self.rules, self.provider = rules, provider
        self.rule_revision += 1
        self.menu = self.projection = None
        self.disabled.clear()
        self.diagnostic = ""
        self.publish()

    def _regex(self):
        changed = False
        if self.task:
            job, key, rule, row = self.task
            if not job.done():
                return False
            self.task = None
            try:
                data = job.result()
                if key == self.projection:
                    self.decorations.extend(matches(rule, row, data))
                    if data.startswith(b"T"):
                        self.diagnostic = "Rule results truncated"
                    changed = True
            except (ValueError, OSError, RuntimeError):
                if key[-1] == self.rule_revision:
                    self.disabled.add(rule.id)
                    self.diagnostic = "Rule failed or timed out. Edit to retry."
                    changed = True
        while self.rule_jobs:
            rule, row = self.rule_jobs.popleft()
            if rule.id not in self.disabled:
                self.task = self.worker.submit(rule.pattern, row[0]), self.projection, rule, row
                break
        return changed

    def project(self, cells, state):
        key = self.generation, state, self.rule_revision
        if self.projection != key:
            self.projection = key
            self.rule_jobs.clear()
            self.decorations.clear()
            if self.rules:
                try:
                    simple = all(r.kind in ("url", "hyperlink") for r in self.rules)
                    for row in lines(self.terminal, cells, simple):
                        if row is None:
                            self.diagnostic = "Line exceeds rule budget"
                            continue
                        for rule in self.rules:
                            if rule.kind == "regex":
                                self.rule_jobs.append((rule, row))
                            else:
                                for i, d in enumerate(matches(rule, row)):
                                    if i >= 256:
                                        self.diagnostic = "Rule results truncated"
                                        break
                                    self.decorations.append(d)
                except (ValueError, GhosttyError, OverflowError):
                    self.diagnostic = "Cannot decorate this line"
        if self.view and (self.jobs or self.rule_jobs or self.task):
            self.view.wake_search()
        self.targets = {}
        styles = {}
        self.outlines = []

        def apply(hit, style, current=False):
            for y, a, b in hit.spans:
                y -= state.offset
                if not 0 <= y < state.visible:
                    continue
                if current:
                    self.outlines.append((y, a, b))
                for x in range(a, b):
                    self.targets.setdefault((x, y), []).insert(0, hit)
                    old = styles.get((x, y), Style())
                    styles[x, y] = Style(
                        style.foreground or old.foreground,
                        style.background or old.background,
                        old.underline if style.underline is None else style.underline,
                    )

        priority = {r.id: i for i, r in enumerate(self.rules)}
        for d in sorted(self.decorations, key=lambda d: -priority[d.rule.id]):
            apply(d, d.rule.style)
        for i, term in sorted(
            enumerate(self.terms), key=lambda it: (it[1].id == self.desk.active, -it[0])
        ):
            for hit in reversed(self.results.get(term.id, ())):
                if hit.spans[-1][0] < state.offset:
                    break
                if hit.spans[0][0] < state.offset + state.visible:
                    apply(hit, Style("#14191f", term.color or COLORS[i % len(COLORS)]))
        if self.valid(self.desk.current):
            apply(self.desk.current, Style("#ffffff", "#8040b6"), True)
        self.underlines = [(x, y, s.foreground) for (x, y), s in styles.items() if s.underline]
        if not styles:
            return cells
        painted = []
        for x, y, text, fg, bg, bold in cells:
            style = styles.pop((x, y), None)
            if style:
                fg, bg = style.foreground or fg, style.background or bg
            painted.append((x, y, text, fg, bg, bold))
        painted.extend(
            (x, y, "", s.foreground, s.background, False)
            for (x, y), s in styles.items()
            if s.background
        )
        return painted

    def target(self, x, y, gesture):
        if not self.view or not self.projection:
            return None
        for item in self.targets.get((x // self.view.cw, y // self.view.ch), ()):
            if isinstance(item, Hit):
                if gesture == "click":
                    return item
            elif gesture in item.rule.gestures:
                return item
        return None

    def interact(self, item, gesture, mods, point):
        if isinstance(item, Hit):
            return self.reveal(item)
        grid = self.view
        if not grid or not grid._handle or item is not self.target(*point, gesture):
            return False
        try:
            groups, named = item.captures()
        except ValueError:
            self.diagnostic = "Capture limit exceeded"
            self.publish()
            return True
        info = Interaction(
            next(_ids),
            self.name,
            grid._handle.generation,
            item.rule.id,
            self.rule_revision,
            item.text,
            item.destination,
            item.spans,
            groups,
            named,
            gesture,
            mods,
            point,
        )
        self.menu = info, {}
        self._emit("rule", info)
        if not self.pending(info.token):
            return True
        dest = address(item.destination)
        if self.provider:
            try:
                actions = dict(self.provider(info) or {})
            except Exception:  # noqa: BLE001 - isolate host callback failures
                self.menu = None
                self.diagnostic = "Menu provider failed"
                self.publish()
                return True
        elif dest:
            actions = {
                "copy": ("Copy Link Address", lambda: grid.copy_address(dest)),
                "open": ("Open Link", lambda: grid.open_address(dest)),
            }
        else:
            actions = {}
        if not self.pending(info.token):
            return True
        if not actions:
            self.menu = None
            return False
        if any(
            not isinstance(k, str)
            or not k.strip()
            or not isinstance(v, tuple)
            or len(v) != 2
            or not isinstance(v[0], str)
            or not callable(v[1])
            for k, v in actions.items()
        ):
            self.menu = None
            self.diagnostic = "Invalid menu actions"
            self.publish()
            return True
        self.menu = info, dict(actions)
        from .find_ui import show_menu

        try:
            show_menu(self, info, dest or item.destination or item.text, actions)
        except Exception:  # noqa: BLE001 - a failed native popup must leave the shell usable
            self.menu = None
            self.diagnostic = "Could not show link actions"
            self.publish()
        return True

    def pending(self, token):
        return bool(
            self.menu
            and self.menu[0].token == token
            and self.view
            and self.view._handle
            and self.menu[0].binding == self.view._handle.generation
        )

    def choose(self, token, action=None):
        from .controller import Result

        if not self.pending(token):
            return Result.STALE
        actions = self.menu[1]
        if action is not None and action not in actions:
            return Result.INVALID
        self.menu = None
        if action is not None:
            try:
                if actions[action][1]() is False:
                    raise ValueError
            except Exception:  # noqa: BLE001 - host actions must not stop input
                self.diagnostic = "Could not perform link action"
                self.publish()
                return Result.UNAVAILABLE
        return Result.APPLIED
