#@pyrolyze
"""PyRolyze components for a terminal and its per-pane popup."""

from pyrolyze.unified.context_keys import UNIFIED_THEME
from pyrolyze.api import app_context_override, keyed, mount, pyrolyze, use_mount, use_state
from pyrolyze_tk.generated_library import TkinterUiLibrary as Tk

from .controller import Action, Command
from .menu import EDIT_ITEMS, SCALE_ITEMS
from .theme import bind_theme
from .core import ResizeMode
from .tk_popup import Popup
from .tk_widget import TkTerminalWidget


@pyrolyze
def radio_item(menu, group, label, value, select):
    use_mount(lambda: menu.add_entry(Popup.radio, group, label, value, select))


@pyrolyze
def command(menu, action, label):
    use_mount(lambda: menu.add_entry(Popup.command, action, label))


@pyrolyze
def separator(menu):
    use_mount(lambda: menu.add_entry(Popup.separator))


@pyrolyze
def font_items(menu, select):
    use_mount(lambda: menu.add_entry(Popup.font_items, select))


@pyrolyze
def terminal_menu(surface, choose_theme):
    for action, label in keyed(EDIT_ITEMS, key=lambda item: item[0].name):
        command(surface, action, label)
    separator(surface)
    font_items(surface, surface.set_font)
    separator(surface)
    for action, label in keyed(SCALE_ITEMS, key=lambda item: item[0].name):
        command(surface, action, label)
    separator(surface)
    radio_item(surface, "theme", "Light", "light", lambda theme: surface.request_theme(choose_theme, theme))
    radio_item(surface, "theme", "Dark", "dark", lambda theme: surface.request_theme(choose_theme, theme))
    separator(surface)
    for mode in keyed(tuple(ResizeMode), key=lambda item: item.name):
        radio_item(surface, "resize", mode.label, mode.name, surface.set_mode)


@pyrolyze
def shell_window(surface):
    theme, choose_theme = use_state(surface.theme)
    with app_context_override[UNIFIED_THEME](theme):
        terminal_view(surface, choose_theme)


@pyrolyze
def terminal_view(surface, choose_theme):
    bind_theme(surface)
    terminal_menu(surface, choose_theme)
    with Tk.CTtkFrame():
        with mount(Tk.mounts.pack(side="right", fill="y")):
            Tk.CTtkScrollbar(orient="vertical", command=surface.scroll, on_mount=surface.mount_bar,
                             on_unmount=surface.unmount_bar)
        with mount(Tk.mounts.pack(fill="both", expand=True)):
            Tk.CTtkFrame(on_mount=surface.attach, on_unmount=surface.detach)


class TerminalSurface:
    widget_type = TkTerminalWidget
    unmount_bar = None

    def __init__(self, terminal, theme="dark"):
        self.theme = theme
        self.terminal = terminal
        self.entries = []
        self.popup = None

    def add_entry(self, build, *args):
        # Hooks and the native frame can mount in either order.
        entry = (build, args)
        self.entries.append(entry)
        if self.popup is not None:
            build(self.popup, *args)
        return lambda: self.entries.remove(entry)

    def attach(self, frame):
        menu = self.popup = Popup(frame, self.theme)
        for build, args in self.entries:
            build(menu, *args)
        self.grid = self.widget_type(frame, self.terminal)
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
        self.detach_grid(self.grid)
        self.popup.close()
        self.popup = None

    def detach_grid(self, grid):
        grid.detach()

    def set_theme(self, theme):
        self.theme = theme
        if hasattr(self, "grid"):
            self.grid.set_theme(theme)
            self.grid.popup.groups["theme"].set(theme)

    def request_theme(self, choose_theme, theme):
        self.grid.choose_theme = choose_theme
        self.grid.request(Command(Action.THEME, theme))

    def set_font(self, family):
        self.grid.request(Command(Action.FAMILY, family))

    def set_mode(self, name):
        self.grid.request(Command(Action.RESIZE_MODE, ResizeMode[name]))
