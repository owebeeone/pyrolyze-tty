"""Menu labels shared by the two declarative terminal popups."""
from .controller import Action, Command


EDIT_ITEMS = (
    (Action.COPY, "Copy"),
    (Action.PASTE, "Paste"),
    (Action.SELECT_ALL, "Select All"),
)

SCALE_ITEMS = (
    (Action.FONT_INCREASE, "Increase Font"),
    (Action.FONT_DECREASE, "Decrease Font"),
    (Action.FONT_RESET, "Reset Font Size"),
    (Action.SCALE_INCREASE, "Increase Layout Scale"),
    (Action.SCALE_DECREASE, "Decrease Layout Scale"),
    (Action.SCALE_RESET, "Reset Layout Scale"),
    (Action.FIND, "Find…"),
)


def presentation(grid, action, title):
    command = Command(action)
    if action is Action.FONT_INCREASE:
        title += f" ({grid.scales.font_scale:g})"
    elif action is Action.SCALE_INCREASE:
        title += f" ({grid.scales.scale:.0%})"
    return title, grid.action_enabled(command), grid.accelerator(command)
