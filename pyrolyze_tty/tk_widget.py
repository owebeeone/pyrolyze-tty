"""Tk view for a caller-owned Ghostty terminal."""
import tkinter as tk
from tkinter import font, messagebox

from ._activation import application_active
from .viewport import Viewport, paste_bytes
from .core import BACKGROUND, DARK, MARGIN, resolve_theme, PADDING, ResizeMode, encode_key, snapshot


class TkTerminalWidget(tk.Frame, Viewport):
    theme = DARK
    padding = PADDING
    resize_mode = ResizeMode.PAUSE

    def __init__(self, master, terminal, *, on_input=None, on_resize=None):
        super().__init__(master, background=MARGIN, borderwidth=0, highlightthickness=0)
        self.terminal = terminal
        self.on_input = on_input
        self.on_resize = on_resize
        self._pending = None
        self._attached = True
        self._menu_open = self._confirming = False
        self._dragging = False
        self.cursor = None
        fixed = font.nametofont("TkFixedFont", root=self)
        self.normal = font.Font(root=self, family=fixed.actual("family"), size=-17)
        self.bold = font.Font(root=self, family=fixed.actual("family"), size=-17, weight="bold")
        self.cw = self.normal.measure("M")
        self.ch = self.normal.metrics("linespace") + 4
        cols, rows = terminal.size
        self.configure(width=2 * PADDING + cols * self.cw, height=2 * PADDING + rows * self.ch)
        # The inner canvas clips glyph overhang at the last column.
        self.canvas = tk.Canvas(self, background=BACKGROUND, takefocus=True,
                                borderwidth=0, highlightthickness=0)
        self.canvas.bind("<Button-1>", self._press)
        self.canvas.bind("<Double-Button-1>", lambda e: self._press(e, word=True))
        self.canvas.bind("<B1-Motion>", lambda e: self._dragging and self.select_at(e.x, e.y))
        self.canvas.bind("<MouseWheel>", lambda e: self.scroll_by(-3 if e.delta > 0 else 3))
        system = self.tk.call("tk", "windowingsystem")
        self._aqua = system == "aqua"
        trigger = "<<ContextMenu>>" if self.event_info("<<ContextMenu>>") else (
            "<Button-2>" if self._aqua else "<Button-3>"
        )
        # A host's physical button binding would shadow a virtual context
        # binding on the same tag. Give activation its own, earlier tag.
        self._context_tag = f"TerminalContext{id(self)}"
        context_sequences = [trigger]
        if self._aqua:
            context_sequences.extend(("<Control-Button-1>", "<Control-Double-Button-1>"))
        for surface in (self.canvas, self):
            surface.bindtags((self._context_tag, *surface.bindtags()))
        self._context_commands = {
            sequence: self.bind_class(self._context_tag, sequence, self._context_press)
            for sequence in context_sequences
        }
        for event in ("<FocusIn>", "<FocusOut>", "<Activate>", "<Deactivate>"):
            self.canvas.bind(event, self._focus_changed)
        self._tracking = self._tracking_timer = None
        if system == "aqua":
            from . import _tk_tracking
            self._tracking = _tk_tracking
            self._live_command = self.register(self._live_resize).encode()
        if system == "x11":
            self.canvas.bind("<Button-4>", lambda e: self.scroll_by(-3))
            self.canvas.bind("<Button-5>", lambda e: self.scroll_by(3))
        for key, callback in (("a", self.select_all), ("c", self.copy), ("v", self.paste)):
            sequence = f"<Command-{key}>" if system == "aqua" else f"<Control-Shift-{key.upper()}>"
            self.canvas.bind(sequence, lambda event, action=callback: self._shortcut(action))
        self.canvas.bind("<Shift-Prior>", lambda e: self._shortcut(self._page, -1))
        self.canvas.bind("<Shift-Next>", lambda e: self._shortcut(self._page, 1))
        self.canvas.bind("<KeyPress>", self._key)
        self.bind("<Configure>", lambda event: self.request_resize(event.width, event.height))
        self.bind("<Destroy>", lambda event: self.detach())
        terminal.on_reply(self._send)
        self.refresh()

    def set_font_family(self, family):
        self.normal.configure(family=family)
        self.bold.configure(family=family)
        self.cw = self.normal.measure("M")
        self.ch = self.normal.metrics("linespace") + 4
        self._cancel_resize()
        self._apply_size(self.winfo_width(), self.winfo_height(), force=True)

    def set_theme(self, theme):
        self.theme = resolve_theme(theme)
        self.configure(background=self.theme.margin)
        self.canvas.configure(background=self.theme.background)
        self.refresh()

    def activate(self):
        if self._aqua:
            application_active(request=True)
        self.canvas.focus_force()

    def owns_keyboard(self):
        return (self._accepts_input()
                and self.focus_get() is self.canvas and (not self._aqua or application_active()))

    def _focus_changed(self, event):
        if self._attached:
            self._draw_cursor()

    def _context_press(self, event):
        if not self._accepts_input():
            return
        self._dragging = False
        self.activate()
        if hasattr(self, "popup"):
            return self.popup.popup(event)
        # Leave bare widgets' host bindings and bindtags in control.

    def _press(self, event, word=False):
        if not self._attached or (self._aqua and event.state & 4):
            return
        if hasattr(self, "popup"):
            self.popup.cancel()
        self.activate()
        self._dragging = True
        self.select_at(event.x, event.y, start=True, word=word)

    def _page(self, direction):
        self.scroll_by(direction * self.terminal.size[1])

    def _accepts_input(self):
        return self._attached and not self._menu_open and not self._confirming

    def _shortcut(self, action, *args):
        if self._accepts_input():
            action(*args)
        return "break"

    def copy(self, event=None):
        text = self.selected_text()
        if text:
            self.clipboard_clear()
            self.clipboard_append(text)
        return "break"

    def paste(self, event=None):
        try:
            text = self.clipboard_get()
        except tk.TclError:
            return "break"

        def confirm():
            self._confirming = True
            self._draw_cursor()
            try:
                accepted = messagebox.askyesno("Paste into terminal",
                    "This paste may run commands. Continue?", parent=self, default="no")
                return accepted and self._attached
            finally:
                self._confirming = False
                if self._attached:
                    self._draw_cursor()

        data = paste_bytes(self.terminal, text, confirm)
        if data:
            self.follow_input()
            self._send(data)
        return "break"

    def _send(self, data):
        if data and self.on_input:
            self.on_input(data)

    def _key(self, event):
        if not self._accepts_input():
            return "break"
        name = "Enter" if event.keysym == "KP_Enter" else event.keysym
        data = encode_key(self.terminal, name, event.char, bool(event.state & 4))
        if data:
            self.follow_input()
            self._send(data)
        return "break"

    def request_resize(self, width, height):
        """Schedule the latest host allocation, in pixels, including padding."""
        if self._attached:
            self._bounds = (width, height)
            if self.resize_mode is ResizeMode.PAUSE:
                self._cancel_resize()
            if self._pending is None:
                delay = self.resize_mode.delay
                self._pending = self.after(delay, self._flush_resize)
                # Aqua suspends Tk timers while the user holds the window corner.
                # Whichever loop fires first cancels the other timer.
                if self._tracking:
                    self._tracking_timer = self._tracking.schedule(
                        delay, self.tk.interpaddr(), self._live_command)

    def _cancel_resize(self):
        if self._pending is not None:
            self.after_cancel(self._pending)
            self._pending = None
        if self._tracking_timer is not None:
            self._tracking.cancel(self._tracking_timer)
            self._tracking_timer = None

    def _live_resize(self):
        self._flush_resize()
        self.update_idletasks()

    def _flush_resize(self):
        self._cancel_resize()
        self._apply_size(*self._bounds)

    def _apply_size(self, width, height, force=False):
        if self.resize_grid(width, height, self._notify_size) or force:
            self.refresh()

    def _notify_size(self, cols, rows):
        if self.on_resize:
            self.on_resize(cols, rows)

    def refresh(self):
        cols, rows = self.terminal.size
        canvas = self.canvas
        canvas.place(x=PADDING, y=PADDING, width=cols * self.cw, height=rows * self.ch)
        cells, cursor = snapshot(self.terminal, self.theme)
        canvas.delete("all")
        for x, y, _, _, bg, _ in cells:
            if bg != self.theme.background:
                canvas.create_rectangle(x * self.cw, y * self.ch, (x + 1) * self.cw,
                                        (y + 1) * self.ch, fill=bg, outline="", tags="background")
        for x, y, text, fg, _, bold in cells:
            if text and text != " ":
                canvas.create_text(x * self.cw, y * self.ch + 2, anchor="nw", text=text,
                                   font=self.bold if bold else self.normal, fill=fg, tags="glyph")
        self.cursor = cursor
        self._draw_cursor()

        if self.on_scroll:
            self.on_scroll(self.scroll_state)
        self.refresh_selection()

    def _draw_cursor(self):
        self.canvas.delete("cursor")
        if self.cursor is None:
            return
        col, row = self.cursor
        x, y = col * self.cw, row * self.ch
        if self.owns_keyboard():
            self.canvas.create_rectangle(x, y, x + 2, y + self.ch, fill=self.theme.cursor,
                                         outline="", tags="cursor")
        else:
            self.canvas.create_rectangle(x, y, x + self.cw - 1, y + self.ch - 1, fill="",
                                         outline=self.theme.cursor, tags="cursor")

    def refresh_selection(self):
        canvas = self.canvas
        canvas.delete("selection")
        for x, y, width in self.highlight():
            canvas.create_rectangle(x, y, x + width, y + self.ch, fill=self.theme.selection,
                                    outline="", tags="selection")
        canvas.tag_raise("glyph")
        canvas.tag_raise("cursor")

    def detach(self):
        if self._attached:
            self._attached = False
            for sequence, command in self._context_commands.items():
                self.unbind_class(self._context_tag, sequence)
                self._root().deletecommand(command)
            if hasattr(self, "popup"):
                self.popup.cancel()
            self._cancel_resize()
            self.terminal.on_reply(None)
            self.on_input = self.on_resize = self.on_scroll = self.on_copy_available = None
