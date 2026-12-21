"""Tk adapter for the PyRolyze Find window and terminal rule menu."""

from tkinter import StringVar, Toplevel

from pyrolyze.api import UIElement as E
from pyrolyze_tk.engine import TkinterWidgetEngine
from pyrolyze_tk.generated_library import TkinterUiLibrary as Tk


class Controls:
    def __init__(self, panel):
        self.window = w = Toplevel(panel.grid)
        w.title("Find")
        w.transient(panel.grid.winfo_toplevel())
        w.protocol("WM_DELETE_WINDOW", panel.close)
        self.engine = TkinterWidgetEngine(Tk.WIDGET_SPECS, default_root_master=w)

        def button(label):
            return E("ttk_Button", {"text": label})

        def combo(width):
            return E("Combobox", {"state": "readonly", "width": width})

        def row(*children):
            return E("ttk_Frame", {}, children)

        self.node = self.engine.mount(
            E(
                "ttk_Frame",
                {"master": w},
                (
                    row(E("ttk_Entry", {"width": 30}), button("Previous"), button("Next")),
                    row(combo(18), combo(10), button("+"), button("Remove")),
                    row(combo(15), combo(16), button("Clear all"), button("Close")),
                    E("ttk_Label", {"text": "0 matches", "wraplength": 460}),
                ),
            )
        )
        frame = self.node.widget
        frame.pack(padx=10, pady=10)
        a, b, c, self.label = frame.winfo_children()
        for line in (a, b, c):
            for child in line.winfo_children():
                child.pack_configure(side="left", padx=2, pady=2)
        self.entry, prev, nxt = a.winfo_children()
        term, color, add, remove = b.winfo_children()
        pane, scope, clear, close = c.winfo_children()
        self.combos = {"term": term, "color": color, "pane": pane, "scope": scope}
        for name, box in self.combos.items():
            box.bind(
                "<<ComboboxSelected>>", lambda e, name=name: panel.select(name, e.widget.current())
            )
        for widget, action in (
            (prev, lambda: panel.step(-1)),
            (nxt, lambda: panel.step(1)),
            (add, panel.add),
            (remove, panel.remove),
            (clear, panel.clear),
            (close, panel.close),
        ):
            widget.configure(command=action)
        self.value = StringVar(master=w)
        self.entry.configure(textvariable=self.value)
        self.value.trace_add("write", lambda *_: panel.edit(self.value.get()))
        w.bind("<Escape>", lambda e: panel.close())
        self.entry.bind("<Return>", lambda e: panel.step(-1 if e.state & 1 else 1))
        w.after_idle(self.focus)

    def query(self):
        return self.value.get()

    def text(self, value):
        self.value.set(value)
        self.entry.selection_range(0, "end")

    def focus(self):
        self.window.lift()
        self.entry.focus_set()

    def options(self, name, labels, index):
        box = self.combos[name]
        box.configure(values=labels)
        box.current(index)

    def status(self, text):
        self.label.configure(text=text)

    def close(self):
        self.engine.unmount(self.node)
        self.window.destroy()


def menu(grid, point, title, actions, choose):
    engine = TkinterWidgetEngine(Tk.WIDGET_SPECS, default_root_master=grid)
    node = engine.mount(E("Menu", {"master": grid, "tearoff": False}))
    popup = node.widget
    popup.add_command(label=title, state="disabled")
    for key, (label, _) in actions.items():
        popup.add_command(label=label, command=lambda key=key: choose(key))

    def dismiss():
        grid._menu_open = False
        choose()
        if grid._attached:
            grid._draw_cursor()
            grid.publish()
        if popup.winfo_exists():
            engine.unmount(node)

    closed = False

    def schedule(event=None):
        nonlocal closed
        if not closed and grid._attached:
            closed = True
            grid.after_idle(dismiss)

    popup.bind("<Unmap>", schedule)
    grid.retire_input()
    grid._menu_open = True
    grid.publish()
    try:
        if grid._attached:
            popup.tk_popup(grid.canvas.winfo_rootx() + point[0], grid.canvas.winfo_rooty() + point[1])
    finally:
        if grid._attached and not popup.winfo_ismapped():
            schedule()
