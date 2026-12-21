#@pyrolyze
"""Two terminal panes driven by independent GRIP contexts."""
from grip_pyrolyze import use_grip
from pyrolyze.api import keyed, mount, pyrolyze, use_effect
from pyrolyze_tk.generated_library import TkinterUiLibrary as Tk
from panes_ui import PLAN, SEARCH, CONFIG, COPY, FOCUS, OFFSET, RESETS, SCALES


@pyrolyze
def pane_view(pane):
    config = use_grip(CONFIG, pane.context)
    focused = use_grip(FOCUS, pane.context)
    can_copy = use_grip(COPY, pane.context)
    font_reset, layout_reset = use_grip(RESETS, pane.context)
    layout, font = use_grip(SCALES, pane.context)
    offset = use_grip(OFFSET, pane.context)
    use_effect(lambda: pane.configure(config), deps=(pane, config))
    title = f"{pane.name} · row {offset + 1} · {'focused' if focused else 'inactive'}"
    plan = use_grip(PLAN, pane.context)
    use_effect(lambda: pane.apply_plan(plan), deps=(pane, plan))
    results = use_grip(SEARCH, pane.context)
    if results:
        title += f" · {sum(s.count for s in results)} matches"
    title += f" · {layout:.0%} · font {font:g}"
    with Tk.CTtkFrame():
        Tk.CTtkLabel(text=title)
        with Tk.CTtkFrame():
            with mount(Tk.mounts.pack(side="left")):
                Tk.CTtkButton(text="Find", on_command=pane.find)
                Tk.CTtkButton(text="Select All", on_command=pane.select_all)
                Tk.CTtkButton(text="Copy", state="normal" if can_copy else "disabled",
                               on_command=pane.copy)
                Tk.CTtkButton(text="Theme (F2)", on_command=pane.toggle)
        with Tk.CTtkFrame():
            with mount(Tk.mounts.pack(side="left")):
                Tk.CTtkButton(text="Host Size", on_command=pane.host_scale)
                Tk.CTtkButton(text="Reset Font", state="normal" if font_reset else "disabled",
                                on_command=pane.reset_font)
                Tk.CTtkButton(text="Reset Layout", state="normal" if layout_reset else "disabled",
                                on_command=pane.reset_layout)
        with mount(Tk.mounts.pack(fill="both", expand=True)):
            Tk.CTtkFrame(on_mount=pane.attach_tk, on_unmount=pane.detach)


@pyrolyze
def panes_view(panes):
    with Tk.CTtkFrame():
        for pane in keyed(panes, key=lambda p: p.name):
            with mount(Tk.mounts.pack(side="left", fill="both", expand=True)):
                pane_view(pane)
