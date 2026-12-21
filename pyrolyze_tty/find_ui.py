"""Toolkit-neutral Find commands and PyRolyze element trees, with native focus adapters."""

from dataclasses import replace
from itertools import count

from .controller import Action, Command
from .search import COLORS, Term

_term_ids = count(1)


def show_find(session):
    desk = session.desk
    if desk.panel:
        desk.panel.close(restore=False)
    if session not in desk.targets:
        desk.configure(desk.terms, [session])
    panel = Panel(session)
    desk.panel = panel
    panel.load()


class Panel:
    def __init__(self, owner):
        self.owner = owner
        self.desk = owner.desk
        self.grid = owner.view
        self.loading = False
        self.pending = None
        self.closed = False
        self.key = self.desk.active
        self.tk = hasattr(self.grid, "canvas")
        if self.tk:
            from .find_tk import Controls
        else:
            from .find_qt import Controls
        self.ui = Controls(self)

    def term(self):
        return next((t for t in self.desk.terms if t.id == self.key), None)

    def load(self):
        self.loading = True
        term = self.term()
        self.ui.text(term.query if term else "")
        self.sync()
        self.loading = False
        self.ui.focus()

    def sync(self):
        if self.closed:
            return
        desk = self.desk
        self.key = desk.active
        query = self.term().query if self.term() else ""
        if self.ui.query() != query:
            self.loading = True
            self.ui.text(query)
            self.loading = False
        self.panes = tuple(desk.panes)
        terms = desk.terms
        self.ui.options(
            "pane",
            [s.name for s in self.panes] + ["All terminals"],
            self.panes.index(desk.targets[0]) if len(desk.targets) == 1 else len(self.panes),
        )
        self.ui.options(
            "term",
            [t.query or "New term" for t in terms] or ["New term"],
            next((i for i, t in enumerate(terms) if t.id == self.key), 0),
        )
        self.ui.options("scope", ["Selected term", "All terms"], int(desk.all_terms))
        i = next((i for i, t in enumerate(terms) if t.id == self.key), 0)
        color = self.term() and self.term().color
        self.ui.options(
            "color",
            ["Gold", "Mint", "Rose", "Sky", "Lilac"],
            COLORS.index(color) if color in COLORS else i % len(COLORS),
        )
        hits = list(desk.results())
        progress = [v.status for pane in desk.targets for v in pane.summary()]
        status = f"{len(hits)} matches"
        if desk.current in hits:
            h = desk.current
            pane = next(p for p in desk.targets if p.id == h.session)
            query = next(t.query for t in pane.terms if t.id == h.term)
            status = f"{pane.name} · {query} · {h.ordinal} of {len(pane.results[h.term])}"
            if desk.all_terms or len(desk.targets) > 1:
                status += f"   ({hits.index(h) + 1} of {len(hits)} overall)"
        if "searching" in progress:
            status += " · Searching…"
        if "failed" in progress:
            status += " · Search failed"
        self.ui.status(status)
        if self.pending and "searching" not in progress:
            step, self.pending = self.pending, None
            self.step(step)

    def edit(self, value):
        if self.loading or self.closed:
            return
        self.pending = None
        t = self.term()
        if not t:
            self.add(value)
        else:
            self._replace(replace(t, query=value))

    def _replace(self, term):
        self.desk.configure([term if t.id == term.id else t for t in self.desk.terms])

    def add(self, value=""):
        ids = {t.id for t in self.desk.terms}
        key = f"find-{next(_term_ids)}"
        while key in ids:
            key = f"find-{next(_term_ids)}"
        self.key = self.desk.active = key
        self.desk.configure((*self.desk.terms, Term(self.key, value)))
        if not value:
            self.load()

    def remove(self):
        self.pending = None
        self.desk.configure([t for t in self.desk.terms if t.id != self.key])
        self.key = self.desk.active
        self.load()

    def clear(self):
        self.pending = self.key = None
        self.desk.configure(())
        self.load()

    def select(self, name, index):
        if self.loading or self.closed or index < 0:
            return
        self.pending = None
        desk = self.desk
        if name == "pane":
            desk.configure(desk.terms, self.panes if index == len(self.panes) else [self.panes[index]])
        elif name == "term" and desk.terms:
            self.key = desk.active = desk.terms[index].id
            for session in desk.targets:
                if session.view:
                    session.view.refresh()
            self.load()
        elif name == "scope":
            desk.all_terms = bool(index)
        elif name == "color" and self.term():
            self._replace(replace(self.term(), color=COLORS[index]))
        self.sync()

    def step(self, delta):
        if not self.desk.step(delta, focus=True) and any(
            v.status == "searching" for p in self.desk.targets for v in p.summary()
        ):
            self.pending = delta
        if not self.closed:
            self.ui.focus()

    def close(self, restore=True):
        if self.closed:
            return
        self.closed = True
        self.desk.panel = None
        self.ui.close()
        if restore and self.owner.focus and self.grid._attached:
            self.owner.focus()
        elif restore and self.grid._attached:
            self.grid.activate() if self.tk else self.grid._activate()


def show_menu(session, info, destination, actions):
    import unicodedata

    destination = "".join(
        ch if not unicodedata.category(ch).startswith("C") else ascii(ch)[1:-1] for ch in destination
    )
    grid = session.view

    def choose(key=None):
        if grid._attached and grid._handle:
            grid._handle.execute(Command(Action.MENU_CHOICE, (info.token, key)))

    if hasattr(grid, "canvas"):
        from .find_tk import menu
    else:
        from .find_qt import menu
    menu(grid, info.point, destination, actions, choose)
