#@pyrolyze
"""Two terminal panes driven by independent GRIP contexts."""
from grip_pyrolyze import use_grip
from pyrolyze.api import keyed, mount, pyrolyze, use_effect
from pyrolyze_tk.generated_library import TkinterUiLibrary as Tk
from panes_ui import CONFIG, COPY, FOCUS, OFFSET


@pyrolyze
def pane_view(pane):
    config = use_grip(CONFIG, pane.context)
    focused = use_grip(FOCUS, pane.context)
    can_copy = use_grip(COPY, pane.context)
    offset = use_grip(OFFSET, pane.context)
    use_effect(lambda: pane.configure(config), deps=(pane, config))
    title = f"{pane.name} · row {offset + 1} · {'focused' if focused else 'inactive'}"
    with Tk.CTtkFrame():
        Tk.CTtkLabel(text=title)
        with Tk.CTtkFrame():
            with mount(Tk.mounts.pack(side="left")):
                Tk.CTtkButton(text="Select All", on_command=pane.select_all)
                Tk.CTtkButton(text="Copy", state="normal" if can_copy else "disabled",
                               on_command=pane.copy)
                Tk.CTtkButton(text="Theme (F2)", on_command=pane.toggle)
        with mount(Tk.mounts.pack(fill="both", expand=True)):
            Tk.CTtkFrame(on_mount=pane.attach_tk, on_unmount=pane.detach)


@pyrolyze
def panes_view(panes):
    with Tk.CTtkFrame():
        for pane in keyed(panes, key=lambda p: p.name):
            with mount(Tk.mounts.pack(side="left", fill="both", expand=True)):
                pane_view(pane)
