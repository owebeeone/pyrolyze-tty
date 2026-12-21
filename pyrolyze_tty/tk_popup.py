"""Native adapter for Tk menu entries, which have no widget of their own."""
from time import monotonic
from tkinter import StringVar

from pyrolyze.api import UIElement
from pyrolyze_tk.engine import TkinterWidgetEngine
from pyrolyze_tk.generated_library import TkinterUiLibrary as Tk

from .controller import Action, Command
from .menu import presentation


class Popup:
    def __init__(self, window, **defaults):
        # A Tk popup needs its own mount outside the frame's pack layout.
        self.engine = TkinterWidgetEngine(Tk.WIDGET_SPECS, default_root_master=window)
        self.window = window
        self._pending = None
        self.groups = {key: StringVar(master=window, value=value) for key, value in defaults.items()}

    def mount(self):
        node = self.engine.mount(UIElement("Menu", {"master": self.window, "tearoff": False}))
        self.widget = node.widget
        self.widget.bind("<Unmap>", self._closed)
        self.commands = {}
        self.widget.configure(postcommand=self.prepare)
        return lambda: self.engine.unmount(node)

    def radio(self, group, label, value, select):
        self.widget.add_radiobutton(label=label, value=value, variable=self.groups[group],
                                    command=lambda: select(value))

    def command(self, action, label):
        def invoke():
            if action == Action.PASTE:
                self.grid.canvas.focus_set()
            self.grid.request(Command(action))

        self.widget.add_command(label=label, command=invoke,
                                state="disabled" if action == Action.COPY else "normal")
        self.commands[self.widget.index("end")] = action, label

    def prepare(self):
        for index, (action, label) in self.commands.items():
            text, enabled, accelerator = presentation(self.grid, action, label)
            self.widget.entryconfigure(index, label=text, accelerator=accelerator,
                                       state="normal" if enabled else "disabled")

    def separator(self):
        self.widget.add_separator()

    def cancel(self, event=None):
        if self._pending is not None:
            self.grid.after_cancel(self._pending)
            self._pending = None

    def popup(self, event):
        grid = self.grid
        if grid._attached and not grid._menu_open:
            self.cancel()
            self._post(event.x_root, event.y_root, monotonic() + 0.5)
        return "break"

    def _post(self, x, y, deadline):
        self._pending = None
        grid = self.grid
        if not grid._attached or not grid.winfo_viewable() or monotonic() >= deadline:
            return
        if not grid.owns_keyboard():
            self._pending = grid.after(10, self._post, x, y, deadline)
            return
        owner = grid._handle
        grid.retire_input()
        if grid._handle is not owner:
            return
        grid._menu_open = True
        grid.publish()
        if grid._handle is not owner:
            return
        grid._draw_cursor()
        try:
            self.widget.tk_popup(x, y)
        finally:
            # X11 posts asynchronously, native Aqua/Windows menus may run
            # their own event loop until dismissal.
            if grid._attached and not self.widget.winfo_ismapped():
                self._closed()

    def _closed(self, event=None):
        if self.grid._attached:
            self.grid._menu_open = False
            self.grid._draw_cursor()
            self.grid.publish()

    def bind(self, grid):
        self.grid = grid
        grid.canvas.bind("<FocusOut>", self.cancel, add="+")
        grid.canvas.bind("<Deactivate>", self.cancel, add="+")
