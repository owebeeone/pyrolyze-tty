#@pyrolyze
"""Two terminal panes driven by independent GRIP contexts."""
from grip_pyrolyze import use_grip
from pyrolyze.api import keyed, pyrolyze, use_effect
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from panes_ui import CONFIG, COPY, FOCUS, OFFSET


@pyrolyze
def pane_view(pane):
    config = use_grip(CONFIG, pane.context)
    focused = use_grip(FOCUS, pane.context)
    can_copy = use_grip(COPY, pane.context)
    offset = use_grip(OFFSET, pane.context)
    use_effect(lambda: pane.configure(config), deps=(pane, config))
    title = f"{pane.name} · row {offset + 1} · {'focused' if focused else 'inactive'}"
    with Qt.CQWidget():
        with Qt.CQVBoxLayout():
            Qt.CQLabel(text=title)
            with Qt.CQHBoxLayout():
                Qt.CQPushButton(text="Select All", on_clicked=pane.select_all)
                Qt.CQPushButton(text="Copy", enabled=can_copy, on_clicked=pane.copy)
                Qt.CQPushButton(text="Theme (F2)", on_clicked=pane.toggle)
            Qt.CQWidget(on_mount=pane.attach_qt, on_unmount=pane.detach)


@pyrolyze
def panes_view(panes):
    with Qt.CQWidget(windowTitle="GRIP terminal replays"):
        with Qt.CQHBoxLayout():
            for pane in keyed(panes, key=lambda p: p.name):
                pane_view(pane)
