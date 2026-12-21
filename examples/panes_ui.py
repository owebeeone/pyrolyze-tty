"""GRIP controls and observes two independent terminal replays."""
from contextlib import ExitStack, contextmanager
from dataclasses import replace

from grip_core import Grok, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, install_grip_session

from pyrolyze_tty import Terminal
from pyrolyze_tty.search import Desk, Search, SearchPlan
from pyrolyze_tty.controller import Action, Chord, Command, Config, HostAction

PLAN = define_grip("tty.example.search_plan", value_type=SearchPlan)
SEARCH = define_grip("tty.example.search", ())
MATCH = define_grip("tty.example.match", ())
RULE = define_grip("tty.example.rule", ())
CONFIG = define_grip("tty.example.config", value_type=Config)
FOCUS = define_grip("tty.example.focus", False)
COPY = define_grip("tty.example.copy", False)
RESETS = define_grip("tty.example.resets", (False, False))
SCALES = define_grip("tty.example.scales", (1.0, 10.0))
OFFSET = define_grip("tty.example.offset", 0)


class Pane:
    def __init__(self, grok, name, terminal, desk):
        self.name = name
        self.search = Search(terminal,name,desk)
        self.terminal = terminal
        self.context = grok.main_presentation_context.get_or_create_child_context(name)
        self.handle = None
        self.grid = None
        self.config = Config(theme="dark", host_action_ids=frozenset({"toggle"}),
                             mappings=((Chord("F2"), HostAction("toggle")),))
        self.taps = {}
        for key, initial in ((PLAN, SearchPlan((), ())), (SEARCH, ()), (MATCH, ()), (RULE, ()),
                             (CONFIG, self.config), (FOCUS, False), (COPY, False),
                             (OFFSET, 0), (SCALES, (1.0, 10.0)), (RESETS, (False, False))):
            tap = create_atom_value_tap(key, initial=initial)
            self.context.register_tap(tap)
            self.taps[key] = tap

    def receive(self, event):
        if event.kind == "search":
            self.taps[SEARCH].set(event.value)
        elif event.kind == "match":
            self.taps[MATCH].set(event)
        elif event.kind == "rule":
            self.taps[RULE].set(event)
        elif event.kind == "request":
            if isinstance(event.value, HostAction):
                self.toggle()
            else:
                self.handle.execute(event.value, request=event)
        elif event.kind == "focus":
            self.taps[FOCUS].set(event.value)
        elif event.kind == "copy_available":
            self.taps[COPY].set(event.value)
        elif event.kind == "scale":
            self.taps[SCALES].set(tuple(event.value))
        elif event.kind == "viewport":
            self.taps[OFFSET].set(event.value.offset)

    def toggle(self):
        config = self.taps[CONFIG].get()
        theme = "light" if config.theme == "dark" else "dark"
        self.taps[CONFIG].set(replace(config, theme=theme))

    def host_scale(self):
        config = self.taps[CONFIG].get()
        layout, font = (1.2, 12.0) if config.scale == 1.0 else (1.0, 10.0)
        self.taps[CONFIG].set(replace(config, scale=layout, font_scale=font))

    def reset_font(self):
        self.handle.execute(Command(Action.FONT_RESET))

    def reset_layout(self):
        self.handle.execute(Command(Action.SCALE_RESET))

    def configure(self, config):
        self.config = config
        if self.handle is not None:
            self.handle.configure(config)

    def apply_plan(self, plan):
        if plan.targets:
            self.search.desk.apply(plan)

    def find(self):
        self.handle.execute(Command(Action.FIND))

    def select_all(self):
        self.handle.execute(Command(Action.SELECT_ALL))

    def copy(self):
        self.handle.execute(Command(Action.COPY))

    def refresh_resets(self):
        self.taps[RESETS].set((self.grid.action_enabled(Command(Action.FONT_RESET)),
                               self.grid.action_enabled(Command(Action.SCALE_RESET))))

    def attach(self, grid):
        self.grid = grid
        grid.use_search(self.search)
        self.search.focus = grid.activate if hasattr(grid,"canvas") else grid._activate
        grid.on_scale_changed = self.refresh_resets
        self.handle = grid.bind_controller(self.name, self.receive, self.config)

    def attach_qt(self, container):
        from PySide6.QtWidgets import QVBoxLayout
        from pyrolyze_tty import TerminalWidget
        grid = TerminalWidget(self.terminal)
        QVBoxLayout(container).addWidget(grid)
        self.attach(grid)

    def attach_tk(self, container):
        from pyrolyze_tty import TkTerminalWidget
        grid = TkTerminalWidget(container, self.terminal)
        grid.pack(fill="both", expand=True)
        self.attach(grid)

    def detach(self, container=None):
        if self.grid is not None:
            self.grid.on_scale_changed = None
            self.grid.detach()
            self.grid = self.handle = None

    def close(self):
        self.detach()
        self.search.close()
        for tap in self.taps.values():
            self.context.unregister_tap(tap)


@contextmanager
def mounted_panes(backend):
    grok = Grok(GRIP_DEFAULT_REGISTRY)
    with ExitStack() as stack:
        panes = []
        desk = Desk()
        for name in ("Build", "Test"):
            terminal = stack.enter_context(Terminal(cols=36, rows=12))
            terminal.feed(b"".join(f"{name} line {n:02}\r\n".encode() for n in range(1, 51)))
            pane = Pane(grok, name, terminal, desk)
            panes.append(pane)
            stack.callback(pane.close)
        if backend == "tk":
            from tk_panes import panes_view
            from pyrolyze_tk.native_host import mount_root
            from pyrolyze_tty.tk_app import tk_scripts
            stack.enter_context(tk_scripts())
        else:
            from qt_panes import panes_view
            from pyrolyze_qt6.native_host import mount_root
        root = mount_root(panes_view, panes,
                          configure_store=lambda store: install_grip_session(store, grok))
        stack.callback(root.close)
        if backend == "tk":
            root.host.root.title("GRIP terminal replays")
            root.host.show()
        else:
            root.widget.resize(980, 465)
            root.widget.show()
        yield root, panes
