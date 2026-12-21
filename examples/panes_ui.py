"""GRIP controls and observes two independent terminal replays."""
from contextlib import ExitStack, contextmanager
from dataclasses import replace

from grip_core import Grok, create_atom_value_tap
from grip_pyrolyze import GRIP_DEFAULT_REGISTRY, define_grip, install_grip_session

from pyrolyze_tty import Terminal
from pyrolyze_tty.controller import Action, Chord, Command, Config, HostAction

CONFIG = define_grip("tty.example.config", value_type=Config)
FOCUS = define_grip("tty.example.focus", False)
COPY = define_grip("tty.example.copy", False)
OFFSET = define_grip("tty.example.offset", 0)


class Pane:
    def __init__(self, grok, name, terminal):
        self.name = name
        self.terminal = terminal
        self.context = grok.main_presentation_context.get_or_create_child_context(name)
        self.handle = None
        self.grid = None
        self.config = Config(theme="dark", host_action_ids=frozenset({"toggle"}),
                             mappings=((Chord("F2"), HostAction("toggle")),))
        self.taps = {}
        for key, initial in ((CONFIG, self.config), (FOCUS, False), (COPY, False), (OFFSET, 0)):
            tap = create_atom_value_tap(key, initial=initial)
            self.context.register_tap(tap)
            self.taps[key] = tap

    def receive(self, event):
        if event.kind == "request":
            if isinstance(event.value, HostAction):
                self.toggle()
            else:
                self.handle.execute(event.value, request=event)
        elif event.kind == "focus":
            self.taps[FOCUS].set(event.value)
        elif event.kind == "copy_available":
            self.taps[COPY].set(event.value)
        elif event.kind == "viewport":
            self.taps[OFFSET].set(event.value.offset)

    def toggle(self):
        theme = "light" if self.config.theme == "dark" else "dark"
        self.taps[CONFIG].set(replace(self.config, theme=theme))

    def configure(self, config):
        self.config = config
        if self.handle is not None:
            self.handle.configure(config)

    def select_all(self):
        self.handle.execute(Command(Action.SELECT_ALL))

    def copy(self):
        self.handle.execute(Command(Action.COPY))

    def attach(self, grid):
        self.grid = grid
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
            self.grid.detach()
            self.grid = self.handle = None

    def close(self):
        self.detach()
        for tap in self.taps.values():
            self.context.unregister_tap(tap)


@contextmanager
def mounted_panes(backend):
    grok = Grok(GRIP_DEFAULT_REGISTRY)
    with ExitStack() as stack:
        panes = []
        for name in ("Build", "Test"):
            terminal = stack.enter_context(Terminal(cols=36, rows=12))
            terminal.feed(b"".join(f"{name} line {n:02}\r\n".encode() for n in range(1, 51)))
            pane = Pane(grok, name, terminal)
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
