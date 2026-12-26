"""Gryth registration and demo. Desktop imports stay optional."""
import argparse
import asyncio
from contextlib import ExitStack, nullcontext
from dataclasses import replace

from . import Terminal
from .controller import Action, Config
from .core import LIGHT, DARK
from .transport import open_port
from .search import Desk, Search

TOOL = "pyrolyze.tty.terminal"
SESSION = "pyrolyze.tty.session"
SEARCH = "pyrolyze.tty.search"
MATCH = "pyrolyze.tty.match"
RULE = "pyrolyze.tty.rule"
BACKGROUND_KEY = "pyrolyze.tty.background"
BACKGROUNDS = {"light": "#ffffff", "dark": "#17191e", "gyldan": "#090e15", "solar": "#fff8e5"}


class Shell:
    """The Gryth binding owns the process and VT state across view remounts."""

    def __init__(self, seed, desk):
        self.stack = ExitStack()
        self.terminal = self.stack.enter_context(Terminal(cols=80, rows=24))
        self.port = self.grid = self.handle = None
        self.closed = self.finished = False
        self.timer = None
        self.preferences = None
        self.name = f"Terminal {seed.id}"
        self.search = Search(self.terminal, self.name, desk)
        self.stack.callback(self.search.close)
        seed.cleanup(self.close)

    def attach(self, grid, tab):
        if self.grid is not None:
            self.detach(self.grid)
        if self.port is None:
            self.port = self.stack.enter_context(open_port(self.terminal.size))
            tab.atoms[tab.keys.TITLE].set(self.name)
        self.grid = grid
        grid.use_search(self.search)
        self.search.focus = lambda: tab.desk.focus(tab.id)
        self.terminal.on_reply(self.send)
        grid.on_resize = self.resize

        def receive(event):
            if self.grid is not grid:
                return
            if event.kind in self.search_taps:
                self.search_taps[event.kind].set(event.value if event.kind == "search" else event)
            elif event.kind == "request":
                if event.value.action == Action.THEME:
                    tab.desk.update_appearance(theme=event.value.argument)
                else:
                    self.handle.execute(event.value, request=event)

        grid.background_override = tab.read(tab.keys.THEME_COLORS)[BACKGROUND_KEY]
        config = self.settings(tab)
        if self.preferences is not None:
            # Rebuild the native font at the last effective scale, then
            # follow current host settings only on axes without overrides.
            state, family, grid.resize_mode = self.preferences
            effective = state.bases(config)
            initial = replace(config, scale=effective.values.scale,
                              font_scale=effective.values.font_scale, family=family)
            self.handle = grid.bind_controller(self.name, receive, initial)
            grid._commit_change(effective, None, None)
            self.handle.configure(config)
        else:
            self.handle = grid.bind_controller(self.name, receive, config)
        grid.refresh()

    @staticmethod
    def settings(tab):
        k = tab.keys
        return Config(theme=tab.read(k.PALETTE).scheme, scale=tab.read(k.ZOOM),
                      font_scale=tab.read(k.FONT_SCALE))

    def resize(self, cols, rows):
        if not self.finished and not self.closed:
            self.port.resize(cols, rows)

    def send(self, data):
        if not self.finished and not self.closed:
            self.port.send(data)

    def poll(self):
        if self.closed or self.finished:
            return
        try:
            if self.search.busy():
                if not self.closed:
                    self.port.flush()
                return
            data = self.port.poll()
        except OSError:
            self.finished = True
            data = b"\r\n[Terminal I/O failed. Close this tab.]\r\n"
        if data is None:
            self.finished = True
            data = b"\r\n[Shell exited. Close this tab or open another terminal.]\r\n"
        if data:
            target = self.grid if self.grid is not None else self.search
            target.feed(data)

    def detach(self, grid):
        if self.grid is grid:
            self.preferences = grid._scale_state, grid._family, grid.resize_mode
            self.grid = self.handle = None
            grid.detach()
            self.terminal.on_reply(self.send)

    def close(self):
        if self.closed:
            return
        self.closed = True
        try:
            if self.grid is not None:
                self.detach(self.grid)
        finally:
            self.stack.close()


def _seed(seed, desk):
    from grip_core import create_atom_value_tap
    shell = Shell(seed, desk)
    shell.search_taps = {
        kind: create_atom_value_tap(seed.keys.key(key), initial=value)
        for kind, key, value in (("search", SEARCH, ()), ("match", MATCH, ()), ("rule", RULE, ()))
    }
    return (create_atom_value_tap(seed.keys.key(SESSION), initial=shell), *shell.search_taps.values())


def plugin(keys):
    import pyrolyze  # Install the component import hook before loading the view.
    from gryth import Command, Plugin, ThemeColor, Tool, ToolLink
    from .gryth_view import terminal_tab

    desk = Desk()
    return Plugin(
        keys.plugin("pyrolyze.tty"),
        theme_colors={BACKGROUND_KEY: ThemeColor(
            "Terminal background", BACKGROUNDS,
            preview_foregrounds={"light": LIGHT.foreground, "solar": LIGHT.foreground,
                                 "dark": DARK.foreground, "gyldan": DARK.foreground},
        )},
        tools={TOOL: Tool("Terminal", {"qt6": terminal_tab, "tk": terminal_tab},
                          default_size=(760, 480), tab_taps=lambda seed: _seed(seed, desk))},
        commands={"pyrolyze.tty.new": Command("New Terminal", lambda app: app.open(ToolLink(TOOL)))},
    )


def open_pair(desk):
    from gryth import ToolLink
    from pyrolyze.magic_tabs import Rejected

    for region in ("main", "side"):
        result = desk.open(ToolLink(TOOL), region=region)
        if isinstance(result, Rejected):
            raise RuntimeError(f"Could not open terminal in {region}: {result}")


def desktop(backend):
    from gryth_pyrolyze import Desktop, Navigation
    from gryth_pyrolyze.components import settings_plugin
    from pyrolyze.magic_tabs import PaneGroup

    desk = Desktop(backend=backend)
    desk.configure_layout(PaneGroup(("main", "side"), weights=(1, 1)))
    desk.configure_navigation(Navigation(
        "Terminals", menu_only=True, overlay=True, hidden_tools=(TOOL,)))
    try:
        desk.add(settings_plugin)
        desk.add(plugin)
        desk.setup = open_pair
        open_pair(desk)
        return desk
    except BaseException:
        asyncio.run(desk.shutdown())
        raise


def main():
    parser = argparse.ArgumentParser(description="Open two local terminals in Gryth")
    parser.add_argument("--backend", choices=("qt6", "tk"), default="qt6")
    args = parser.parse_args()
    scripts = nullcontext()
    if args.backend == "tk":
        from .tk_app import tk_scripts
        scripts = tk_scripts()
    with scripts:
        desk = desktop(args.backend)
        try:
            root = desk.mount()
            try:
                desk.host.module.run(root, desk.host, None)
            finally:
                try:
                    desk.host.close()
                finally:
                    root.close()
        finally:
            asyncio.run(desk.shutdown())


if __name__ == "__main__":
    main()
