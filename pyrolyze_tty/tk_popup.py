"""Native adapter for Tk menu entries, which have no widget of their own."""
from tkinter import StringVar

from pyrolyze.api import UIElement
from pyrolyze_tk.engine import TkinterWidgetEngine
from pyrolyze_tk.generated_library import TkinterUiLibrary as Tk


class Popup:
    def __init__(self, window, **defaults):
        # A Tk popup needs its own mount outside the frame's pack layout.
        self.engine = TkinterWidgetEngine(Tk.WIDGET_SPECS, default_root_master=window)
        self.window = window
        self.groups = {key: StringVar(master=window, value=value) for key, value in defaults.items()}

    def mount(self):
        node = self.engine.mount(UIElement("Menu", {"master": self.window, "tearoff": False}))
        self.widget = node.widget
        return lambda: self.engine.unmount(node)

    def radio(self, group, label, value, select):
        self.widget.add_radiobutton(label=label, value=value, variable=self.groups[group],
                                    command=lambda: select(value))

    def command(self, label, invoke):
        self.widget.add_command(label=label, command=invoke)

    def separator(self):
        self.widget.add_separator()

    def popup(self, event):
        self.widget.tk_popup(event.x_root, event.y_root)
        return "break"

    def bind(self, *surfaces):
        aqua = self.window.tk.call("tk", "windowingsystem") == "aqua"
        trigger = "<<ContextMenu>>" if self.window.event_info("<<ContextMenu>>") else (
            "<Button-2>" if aqua else "<Button-3>"
        )
        for surface in surfaces:
            surface.bind(trigger, self.popup)
            if aqua:
                surface.bind("<Control-Button-1>", self.popup)
