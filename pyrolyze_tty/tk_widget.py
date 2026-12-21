"""Tk view for a caller-owned Ghostty terminal."""
import tkinter as tk
from tkinter import font, messagebox

from ._repeat import Repeat
from ._activation import application_active, aqua_key_repeat
from .controller import ALT, CTRL, SHIFT, SUPER, Chord
from .viewport import Viewport, paste_bytes
from .core import BACKGROUND, DARK, MARGIN, resolve_theme, ResizeMode, snapshot
from .geometry import NativeGeometry


_KEY_NAMES = {"exclam": "!", "at": "@", "numbersign": "#", "dollar": "$", "percent": "%",
              "asciicircum": "^", "ampersand": "&", "asterisk": "*", "parenleft": "(",
              "parenright": ")", "underscore": "_", "braceleft": "{", "braceright": "}",
              "bar": "|", "colon": ":", "quotedbl": '"', "less": "<", "greater": ">",
              "question": "?", "asciitilde": "~",
              "Return": "Enter", "KP_Enter": "Enter", "BackSpace": "Backspace",
              "Prior": "PageUp", "Next": "PageDown", "ISO_Left_Tab": "Tab",
              "equal": "=", "plus": "=", "+": "=", "minus": "-", "space": " ",
              "comma": ",", "period": ".", "slash": "/", "backslash": "\\",
              "bracketleft": "[", "bracketright": "]", "semicolon": ";",
              "apostrophe": "'", "grave": "`"}


class TkTerminalWidget(tk.Frame, NativeGeometry, Viewport):
    theme = DARK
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
        self._init_geometry(fixed.actual("family"))
        self.configure(width=self._bounds[0], height=self._bounds[1])
        # The inner canvas clips glyph overhang at the last column.
        self.canvas = tk.Canvas(self, background=BACKGROUND, takefocus=True,
                                borderwidth=0, highlightthickness=0)
        self.canvas.bind("<Button-1>", self._press)
        self.canvas.bind("<Double-Button-1>", lambda e: self._press(e, word=True))
        self.canvas.bind("<Motion>", lambda e: self.pointer_move(e.x, e.y, self._mods(e)))
        self.canvas.bind("<MouseWheel>", lambda e: self.pointer_scroll(e.x, e.y, e.delta, self._mods(e), 3))
        self.canvas.bind("<ButtonRelease>", self._release)
        system = self.tk.call("tk", "windowingsystem")
        self._aqua = system == "aqua"
        trigger = "<<ContextMenu>>" if self.event_info("<<ContextMenu>>") else (
            "<Button-2>" if self._aqua else "<Button-3>"
        )
        self._middle = 3 if "2" in str(self.event_info("<<ContextMenu>>") or trigger) else 2
        self.canvas.bind(f"<Button-{self._middle}>", self._middle_press)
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
            self.canvas.bind("<Button-4>", lambda e: self.pointer_scroll(e.x, e.y, 1, self._mods(e), 3))
            self.canvas.bind("<Button-5>", lambda e: self.pointer_scroll(e.x, e.y, -1, self._mods(e), 3))
        self._x11 = system == "x11"
        self._release_job = None
        self.canvas.bind("<KeyPress>", self._key)
        self.canvas.bind("<KeyRelease>", self._key_release)
        self.bind("<Configure>", lambda event: self.request_resize(event.width, event.height))
        self.bind("<Destroy>", lambda event: self.detach())
        self._repeat = Repeat()
        self._search_timer = self._click_timer = None
        self._start_input()
        terminal.on_reply(self._send)
        self.refresh()

    def _measure_font(self, family, pixels):
        normal = font.Font(root=self, family=family, size=-pixels)
        bold = font.Font(root=self, family=family, size=-pixels, weight="bold")
        return (normal, bold), normal.measure("M"), normal.metrics("linespace"), normal.metrics("ascent")

    def _install_font(self, fonts):
        self.normal, self.bold = fonts

    def set_theme(self, theme):
        self.theme = resolve_theme(theme)
        self.configure(background=self.theme.margin if self.padding else self.theme.background)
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
            if event.type in (tk.EventType.FocusOut, tk.EventType.Deactivate):
                self._repeat.stop()
                self.retire_input()
            elif event.type == tk.EventType.FocusIn:
                self._repeat.start()
            self._draw_cursor()
            self.publish()

    def cancel_context(self):
        self._clear_release()
        if hasattr(self, "popup"):
            self.popup.cancel()

    def dismiss_menu(self):
        if self._menu_open and hasattr(self, "popup"):
            self._menu_open = False
            if self.popup.widget.winfo_exists():
                self.popup.widget.unpost()

    def _mods(self, event):
        state = event.state
        mods = SHIFT if state & 1 else 0
        if state & 4:
            mods |= CTRL
        # Mod1 is Num Lock on Windows. Its Alt flag is separate.
        if state & (16 if self._aqua else 8 if self._x11 else 0x20000):
            mods |= ALT
        if state & (8 if self._aqua else 64):
            mods |= SUPER
        return mods

    def wake_search(self):
        def tick():
            self._search_timer = None
            if self._attached:
                self.search.tick()
        if self._search_timer is None:
            self._search_timer = self.after(8,tick)

    def delay_click(self, callback):
        if self._click_timer:
            self.after_cancel(self._click_timer)
        self._click_timer = self.after(500,callback)

    def copy_address(self, text):
        self.clipboard_clear()
        self.clipboard_append(text)

    def open_address(self, text):
        import webbrowser
        return webbrowser.open(text)

    def _activate_press(self):
        epoch = self._epoch
        self.activate()
        return self._accepts_input() and epoch == self._epoch

    def _middle_press(self, event):
        if self._accepts_input() and self._activate_press():
            self.pointer_press(3, event.x, event.y, self._mods(event), physical=event.num)

    def _release(self, event):
        if self._pointer:
            self.pointer_release(event.num, event.x, event.y, self._mods(event))

    def _context_press(self, event):
        if not self._accepts_input():
            return
        self._dragging = False
        if not self._activate_press():
            return "break"
        mods = self._mods(event)
        if self._aqua and event.num == 1:
            mods &= ~CTRL
        if event.widget is self.canvas and self.pointer_press(2, event.x, event.y, mods, physical=event.num):
            return "break"
        if hasattr(self, "popup"):
            return self.popup.popup(event)
        # Leave bare widgets' host bindings and bindtags in control.

    def _press(self, event, word=False):
        if not self._accepts_input() or not self._inside(event.x, event.y) or (self._aqua and event.state & 4):
            return
        if hasattr(self, "popup"):
            self.popup.cancel()
        if not self._activate_press():
            return "break"
        if self.pointer_press(1, event.x, event.y, self._mods(event), physical=event.num, word=word):
            return "break"
        self._dragging = True
        self.select_at(event.x, event.y, start=True, word=word)

    def _accepts_input(self):
        return self._attached and not self._menu_open and not self._confirming

    def copy(self, event=None):
        text = self.selected_text()
        if text:
            self.clipboard_clear()
            self.clipboard_append(text)
        return "break"

    def paste(self, event=None):
        self.paste_action()
        return "break"

    def owns_paste(self, source):
        return self.owns_keyboard() or (source == "menu" and self._menu_open and
                                        self.focus_get() in (self.canvas, self.popup.widget))

    def paste_action(self):
        owner = self._handle
        if not owner or self._confirming or self.resize_error:
            return False
        epoch = self._epoch
        focused = self.focus_get() is self.canvas
        try:
            text = self.clipboard_get()
        except tk.TclError:
            return False
        if self._handle is not owner or epoch != self._epoch or (focused and self.focus_get() is not self.canvas):
            return False

        def confirm():
            self.retire_input()
            self._confirming = True
            self._draw_cursor()
            try:
                accepted = messagebox.askyesno("Paste into terminal",
                    "This paste may run commands. Continue?", parent=self, default="no")
                return accepted and self._handle is owner and self.focus_get() is self.canvas
            finally:
                self._confirming = False
                if self._attached:
                    self._draw_cursor()

        data = paste_bytes(self.terminal, text, confirm)
        if data and self._handle is owner:
            return self._user_input(data)
        return False

    def _send(self, data):
        if data and self.on_input and not self.resize_error:
            self.on_input(data)

    def _physical(self, event):
        # Aqua packs the virtual key in the high byte and the current
        # translated character in the remaining bits.
        return event.keycode >> 24 if self._aqua else event.keycode

    def _clear_release(self):
        if self._release_job is not None:
            self.after_cancel(self._release_job)
            self._release_job = None

    def _finish_release(self):
        self._clear_release()
        epoch = self._epoch
        physical, _, pending_epoch = self._pending_key
        if self._attached and pending_epoch == self._epoch:
            self.key_input(physical, None, release=True)
        return self._attached and epoch == self._epoch

    def _key_release(self, event):
        if self._release_job and not self._finish_release():
            return "break"
        if self._accepts_input():
            self._pending_key = self._physical(event), event.time, self._epoch
            if self._x11 and event.time:
                self._release_job = self.after(5, self._finish_release)
            else:
                self._finish_release()
        return "break"

    def _key(self, event):
        if not self._accepts_input():
            return "break"
        physical = self._physical(event)
        repeat = False
        if self._release_job:
            if self._pending_key[:2] == (physical, event.time):
                self._clear_release()
                repeat = True
            elif not self._finish_release():
                return "break"
        elif not self._x11 and event.time:
            native = aqua_key_repeat() if self._aqua else None
            repeat = physical in self._held if native is None else native
            repeat |= self._repeat.consume(physical)
        mods = self._mods(event)
        name = _KEY_NAMES.get(event.keysym, event.keysym)
        text = event.char
        if text and text.isprintable() and (mods & (CTRL | ALT) == CTRL | ALT
                                            or self._x11 and event.state & 128):
            self._user_input(text.encode())
        else:
            self.key_input(physical, Chord(name, mods), text, repeat=repeat)
        return "break"

    def _schedule_resize(self, delay, revision):
        self._pending = self.after(delay, self._flush_resize, revision)
        if self._tracking:
            # Aqua suspends Tk timers while the user holds the window corner.
            # Both callbacks carry the scheduled revision, never a binding.
            command = self._live_command + b" " + str(revision).encode("ascii")
            self._tracking_timer = self._tracking.schedule(delay, self.tk.interpaddr(), command)

    def _cancel_resize(self):
        if self._pending is not None:
            self.after_cancel(self._pending)
            self._pending = None
        if self._tracking_timer is not None:
            self._tracking.cancel(self._tracking_timer)
            self._tracking_timer = None

    def _live_resize(self, revision=None):
        self._flush_resize(self._revision if revision is None else int(revision))
        if self._attached:
            self.update_idletasks()

    def refresh(self):
        if not self._attached:
            return
        cols, rows = self.terminal.size
        canvas = self.canvas
        canvas.place(x=self.padding, y=self.padding, width=cols * self.cw, height=rows * self.ch)
        cells, cursor = snapshot(self.terminal, self.theme)
        if self.search:
            cells = self.search.project(cells, self.scroll_state)
        canvas.delete("all")
        for x, y, _, _, bg, _ in cells:
            if bg != self.theme.background:
                canvas.create_rectangle(x * self.cw, y * self.ch, (x + 1) * self.cw,
                                        (y + 1) * self.ch, fill=bg, outline="", tags="background")
        for x, y, text, fg, _, bold in cells:
            if text and text != " ":
                canvas.create_text(x * self.cw, y * self.ch + self.metrics.spacing // 2, anchor="nw", text=text,
                                   font=self.bold if bold else self.normal, fill=fg, tags="glyph")
        if self.search:
            for x,y,fg in self.search.underlines:
                canvas.create_line(x*self.cw,(y+1)*self.ch-2,(x+1)*self.cw,(y+1)*self.ch-2,
                                   fill=fg or self.theme.foreground,tags="glyph")
            for y,a,b in self.search.outlines:
                canvas.create_rectangle(a*self.cw,y*self.ch,b*self.cw-1,(y+1)*self.ch-1,
                                        outline=self.theme.cursor,tags="outline")
            if self.search.diagnostic:
                canvas.create_text(2,rows*self.ch-2,anchor="sw",text=self.search.diagnostic,
                                   fill=self.theme.foreground,tags="glyph")
        self.cursor = cursor
        self._draw_cursor()

        self.refresh_selection()
        if self.on_scroll:
            self.on_scroll(self.scroll_state)
        self.publish()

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
        canvas.tag_raise("outline")
        canvas.tag_raise("cursor")
        canvas.delete("failure")
        if self.resize_error:
            canvas.create_rectangle(0, 0, self.winfo_width(), self.ch, fill="#822323", outline="", tags="failure")
            canvas.create_text(2, 0, anchor="nw", text=self.resize_error, fill="white", tags="failure")

    def detach(self):
        if self._attached:
            self._attached = False
            self._repeat.stop()
            for timer in (self._search_timer,self._click_timer):
                if timer:
                    self.after_cancel(timer)
            self._stop_input()
            for sequence, command in self._context_commands.items():
                self.unbind_class(self._context_tag, sequence)
                self._root().deletecommand(command)
            if hasattr(self, "popup"):
                self.popup.cancel()
            self._invalidate_geometry()
            self.terminal.on_reply(None)
            self.on_input = self.on_resize = self.on_scroll = self.on_copy_available = None
