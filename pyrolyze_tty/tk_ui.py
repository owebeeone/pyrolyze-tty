#@pyrolyze
"""PyRolyze components for a terminal and its per-window popup."""
from tkinter import font

from pyrolyze.unified.context_keys import UNIFIED_THEME
from pyrolyze.api import app_context_override, keyed, pyrolyze, use_memo, use_mount, mount
from pyrolyze_tk.generated_library import TkinterUiLibrary as Tk

from .theme import bind_theme
from .core import ResizeMode, font_choices
from .tk_popup import Popup
from .tk_widget import TkTerminalWidget


@pyrolyze
def radio_item(menu, group, label, value, select):
    use_mount(lambda: menu.radio(group, label, value, select))


@pyrolyze
def command(menu, label, invoke):
    use_mount(lambda: menu.command(label, invoke))


@pyrolyze
def separator(menu):
    use_mount(menu.separator)


@pyrolyze
def terminal_menu(menu, families, surface):
    use_mount(menu.mount)
    command(menu, "Copy", surface.copy)
    command(menu, "Paste", surface.paste)
    separator(menu)
    for family in keyed(families, key=lambda name: name):
        radio_item(menu, "font", family, family, surface.set_font)
    separator(menu)
    for mode in keyed(tuple(ResizeMode), key=lambda item: item.name):
        radio_item(menu, "resize", mode.label, mode.name, surface.set_mode)


@pyrolyze
def shell_window(surface):
    with app_context_override[UNIFIED_THEME](surface.theme):
        terminal_view(surface)


@pyrolyze
def terminal_view(surface):
    bind_theme(surface)
    window = surface.window
    families = use_memo(lambda: available_fonts(window), deps=(window,))
    menu = use_memo(lambda: Popup(window, font=families[0], resize=ResizeMode.PAUSE.name),
                    deps=(window, families))
    terminal_menu(menu, families, surface)
    with Tk.CTtkFrame():
        with mount(Tk.mounts.pack(side="right", fill="y")):
            Tk.CTtkScrollbar(orient="vertical", command=surface.scroll, on_mount=surface.mount_bar)
        with mount(Tk.mounts.pack(fill="both", expand=True)):
            Tk.CTtkFrame(on_mount=lambda frame: surface.attach(frame, menu), on_unmount=surface.detach)


def available_fonts(window):
    fixed = font.nametofont("TkFixedFont", root=window)
    return font_choices(fixed.actual("family"), font.families(window))


class TerminalSurface:
    def __init__(self, terminal, theme="dark"):
        self.theme = theme
        self.terminal = terminal

    def configure(self, store):
        self.window = store.host_app

    def attach(self, frame, menu):
        self.grid = TkTerminalWidget(frame, self.terminal)
        self.grid.pack(fill="both", expand=True)
        menu.bind(self.grid, self.grid.canvas)
        self.grid.popup = menu
        self.grid.on_scroll = self.sync_bar
        self.grid.set_theme(self.theme)

    def mount_bar(self, bar):
        self.bar = bar

    def sync_bar(self, state):
        self.bar.set(state.offset / state.total, (state.offset + state.visible) / state.total)

    def scroll(self, operation, amount, unit=None):
        state = self.grid.scroll_state
        if operation == "moveto":
            self.grid.scroll_to(round(float(amount) * state.total))
        else:
            self.grid.scroll_by(int(amount) * (state.visible if unit == "pages" else 1))

    def detach(self, frame):
        self.grid.detach()

    def set_theme(self, theme):
        self.theme = theme
        if hasattr(self, "grid"):
            self.grid.set_theme(theme)

    def copy(self):
        self.grid.copy()

    def paste(self):
        self.grid.paste()

    def set_font(self, family):
        self.grid.set_font_family(family)
        self.grid.canvas.focus_set()

    def set_mode(self, name):
        self.grid.resize_mode = ResizeMode[name]
        self.grid.canvas.focus_set()
