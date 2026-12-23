#@pyrolyze
"""Gryth view dispatcher. Import only the active frontend."""
from grip_pyrolyze import use_grip
from gryth_pyrolyze import TAB
from gryth_pyrolyze.scrollbar import Scrollbar
from pyrolyze.api import ComponentRef, app_context_override, pyrolyze, use_effect
from pyrolyze.unified.context_keys import UNIFIED_THEME

from .controller import Config
from .core import resolve_theme
from .geometry import Metrics
from .gryth_plugin import BACKGROUND_KEY, SESSION


class PaneGeometry:
    padding = 0
    background_override = None

    def resize_grid(self, width, height, notify):
        # Gryth can collapse panes during layout. Keep the live grid until
        # the pane has room to show at least one complete cell.
        if width < self.cw or height < self.ch:
            return False
        return super().resize_grid(width, height, notify)

    def set_theme(self, theme):
        colors = resolve_theme(theme)
        if self.background_override:
            colors = colors._replace(background=self.background_override)
        super().set_theme(colors)

    def _prepare_metrics(self, state, family):
        # Match Gryth body labels while retaining the terminal's fixed-width family.
        scale, font_scale = state.values
        pixels = max(9, round(15 * scale * font_scale / 10 * .88))
        return Metrics.measure(state, lambda px: self._measure_font(family or self._family, px),
                               pixels=pixels)


class ScrollingPane:
    scroll = None  # Gryth binds the native command when the bar mounts.

    def mount_bar(self, bar):
        self.bar = Scrollbar(self.tab.desk.backend, bar, self.tab.read(self.tab.keys.PALETTE),
                             lambda row: self.grid.scroll_to(row))
        if getattr(self, "grid", None) is not None:
            self.grid.scrollbar = self.bar
            self.grid.on_scroll = self.sync_bar
            self.sync_bar(self.grid.scroll_state)

    def sync_bar(self, state):
        self.bar.update(state.offset, state.visible, state.total)

    def unmount_bar(self, bar):
        if getattr(self, "bar", None) and self.bar.control is bar:
            self.bar.close()


def provider(backend):
    if backend == "tk":
        from .gryth_tk import pane
    else:
        from .gryth_qt import pane
    return pane


def focus(shell, active):
    if active and shell.grid is not None:
        if hasattr(shell.grid, "canvas"):
            shell.grid.canvas.focus_set()
        else:
            shell.grid.setFocus()


def configure(shell, config, palette, background):
    if shell.handle:
        shell.grid.background_override = background
        shell.handle.configure(config)
        if shell.grid.theme.background != background:
            shell.grid.set_theme(config.theme)
        shell.grid.scrollbar.style(palette)


@pyrolyze
def terminal_tab():
    tab = use_grip(TAB)
    shell = use_grip(tab.keys.key(SESSION))
    palette = use_grip(tab.keys.PALETTE)
    colors = use_grip(tab.keys.THEME_COLORS)
    background = colors.get(BACKGROUND_KEY)
    scale = use_grip(tab.keys.ZOOM)
    font = use_grip(tab.keys.FONT_SCALE)
    active = use_grip(tab.keys.FOCUSED)
    config = Config(theme=palette.scheme, scale=scale, font_scale=font)
    use_effect(lambda: configure(shell, config, palette, background),
               deps=(shell, config, palette, background))
    use_effect(lambda: focus(shell, active), deps=(shell, active))
    view: ComponentRef[[object, object]] = provider(tab.desk.backend)
    with app_context_override[UNIFIED_THEME](palette.scheme):
        view(tab, shell)
