#@pyrolyze
"""Follow a host's PyRolyze theme without importing either UI toolkit."""
from pyrolyze.api import pyrolyze, use_app_context, use_effect
from pyrolyze.unified.context_keys import UNIFIED_THEME


@pyrolyze
def bind_theme(target):
    """Bind a mounted widget or a surface that implements set_theme()."""
    theme = use_app_context(UNIFIED_THEME)
    use_effect(lambda: target.set_theme(theme), deps=(target, theme))
