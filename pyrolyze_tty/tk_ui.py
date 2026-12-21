#@pyrolyze
"""PyRolyze components for a terminal and its per-window popup."""
from tkinter import font

from pyrolyze.unified.context_keys import UNIFIED_THEME
from pyrolyze.api import app_context_override, use_state, keyed, pyrolyze, use_memo, use_mount, mount
from pyrolyze_tk.generated_library import TkinterUiLibrary as Tk

from .controller import Action, Command
from .theme import bind_theme
from .core import ResizeMode, font_choices
from .tk_popup import Popup
from .tk_widget import TkTerminalWidget


@pyrolyze
def radio_item(menu, group, label, value, select):
    use_mount(lambda: menu.radio(group, label, value, select))


@pyrolyze
def command(menu, label, invoke, enabled=None):
    use_mount(lambda: menu.command(label, invoke, enabled))


@pyrolyze
def separator(menu):
    use_mount(menu.separator)


@pyrolyze
def terminal_menu(menu, families, surface, choose_theme):
    use_mount(menu.mount)
    command(menu, "Copy", surface.copy, enabled=lambda: surface.grid.can_copy)
    command(menu, "Paste", surface.paste)
    command(menu, "Select All", surface.select_all)
    separator(menu)
    for family in keyed(families, key=lambda name: name):
        radio_item(menu, "font", family, family, surface.set_font)
    separator(menu)
    radio_item(menu, "theme", "Light", "light", lambda theme: surface.request_theme(choose_theme, theme))
    radio_item(menu, "theme", "Dark", "dark", lambda theme: surface.request_theme(choose_theme, theme))
    separator(menu)
    for mode in keyed(tuple(ResizeMode), key=lambda item: item.name):
        radio_item(menu, "resize", mode.label, mode.name, surface.set_mode)


@pyrolyze
def shell_window(surface):
    theme, choose_theme = use_state(surface.theme)
    with app_context_override[UNIFIED_THEME](theme):
        terminal_view(surface, choose_theme)


@pyrolyze
def terminal_view(surface, choose_theme):
    bind_theme(surface)
    window = surface.window
    families = use_memo(lambda: available_fonts(window), deps=(window,))
    menu = use_memo(lambda: Popup(window, font=families[0], theme=surface.theme, resize=ResizeMode.PAUSE.name),
                    deps=(window, families))
    terminal_menu(menu, families, surface, choose_theme)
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
        menu.bind(self.grid)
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
            self.grid.popup.groups["theme"].set(theme)

    def request_theme(self, choose_theme, theme):
        self.grid.choose_theme = choose_theme
        self.grid.request(Command(Action.THEME, theme))

    def select_all(self):
        self.grid.request(Command(Action.SELECT_ALL))

    def copy(self):
        self.grid.request(Command(Action.COPY))

    def paste(self):
        self.grid.canvas.focus_set()
        self.grid.request(Command(Action.PASTE))

    def set_font(self, family):
        self.grid.request(Command(Action.FAMILY, family))

    def set_mode(self, name):
        self.grid.request(Command(Action.RESIZE_MODE, ResizeMode[name]))
