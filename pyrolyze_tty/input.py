"""Input ownership shared by the Qt and Tk adapters."""
from .controller import Chord, Command, Controlled, Config, HostAction, TrustedBytes
from .encoding import ALT, CTRL, KEYS, SHIFT, Encoders


def replacement_text(chord):
    if len(chord.key) != 1:
        return ""
    if chord.mods & SHIFT:
        return chord.key.translate(str.maketrans("1234567890-=[]\\;',./`", "!@#$%^&*()_+{}|:\"<>?~"))
    return chord.key.lower()


class Input(Controlled):
    search = None
    _click = None

    def use_search(self, session, *, owned=False):
        if self.search and self.search is not session:
            self.search.close() if self._owns_search else self.search.unbind()
        self.search, self._owns_search = session, owned
        session.view = self
        session.projection = None

    def _start_input(self):
        from .search import Search
        self.use_search(Search(self.terminal), owned=True)
        self._encoders = Encoders(self.terminal)
        self._held = {}
        self._pointer = None
        self._epoch = 0
        self._replace_handle(None, None, Config())

    def _stop_input(self):
        if self.search:
            self.search.close() if self._owns_search else self.search.unbind()
            self.search = None
        self._replace_handle(None, None, Config())
        encoders, self._encoders = self._encoders, None
        encoders.close()
        self.choose_theme = self.on_scale_changed = None

    def retire_input(self):
        self._click = None
        self._epoch += 1
        epoch = self._epoch
        held, self._held = self._held, {}
        self._dragging = False
        self.cancel_pointer()
        for key in held.values():
            # A transport callback can detach or rebind while delivering an
            # earlier release. Its native encoder may already have been freed.
            if self._epoch != epoch or self._encoders is None:
                return
            if isinstance(key, tuple):
                data = self._encoders.key(*key, action="release")
                if data:
                    self._send(data)

    def _user_input(self, data):
        if data and self._attached and not self.resize_error:
            handle, epoch = self._handle, self._epoch
            self.follow_input()
            if self._attached and self._handle is handle and self._epoch == epoch and not self.resize_error:
                self._send(data)
                return True
        return False

    def key_input(self, physical, chord, text="", *, repeat=False, release=False):
        if not self._handle or not self._attached:
            return
        if release or repeat:
            if release and repeat:
                return
            held = self._held.pop(physical, None) if release else self._held.get(physical)
            if isinstance(held, tuple):
                data = self._encoders.key(*held, action="release" if release else "repeat")
                if release:
                    if data:
                        self._send(data)
                else:
                    self._user_input(data)
            elif repeat and isinstance(held, TrustedBytes):
                self._user_input(held.data)
            return

        target = self._handle.keymap.get(chord)
        if isinstance(target, (Command, HostAction)):
            self._held[physical] = target
            self.request(target, source="shortcut")
            return
        if self.resize_error:
            return
        if isinstance(target, TrustedBytes):
            self._held[physical] = target
            self._user_input(target.data)
            return
        if isinstance(target, Chord):
            chord = target
            text = replacement_text(chord)
        if chord.key not in KEYS and not text:
            return
        # Qt and Tk can supply an already-translated control character.
        # Ghostty expects the logical Ctrl chord, not a second C0 translation.
        if chord.key in KEYS and (len(chord.key) > 1 or (chord.mods & CTRL and not text.isprintable())):
            text = ""
        key = (chord.key, chord.mods, text)
        self._held[physical] = key
        self._user_input(self._encoders.key(*key))

    def _inside(self, x, y):
        cols, rows = self.terminal.size
        return 0 <= x < cols * self.cw and 0 <= y < rows * self.ch

    def _report(self, action, button, x, y, mods, refresh=True):
        data = self._encoders.pointer(action, button, x, y, mods, self.cw, self.ch, refresh=refresh)
        if data:
            self._send(data)

    def cancel_pointer(self):
        old, self._pointer = self._pointer, None
        if old:
            mode, button, x, y, mods = old
            if mode:
                self._report("release", button, x, y, mods, refresh=False)

    def check_pointer_mode(self):
        if self._pointer and self._pointer[0] and self._pointer[0] != self._encoders.mouse_mode():
            self.cancel_pointer()

    def pointer_press(self, button, x, y, mods, *, physical=None, word=False):
        """True consumes the press, including cancellation during dispatch."""
        epoch = self._epoch
        self.cancel_pointer()
        if not self._attached or self._epoch != epoch:
            return True
        self._dragging = False
        if not self._inside(x, y):
            return False
        mode = None if mods & SHIFT else self._encoders.mouse_mode()
        if mode and self.resize_error:
            return True
        self._physical_button = button if physical is None else physical
        self._pointer = (mode, button, x, y, mods)
        self._click = None
        if not mode and self.search and not word and button in (1,2):
            gesture = "context" if button==2 else "click"
            target = self.search.target(x,y,gesture)
            if target and button == 2:
                return self.search.interact(target,gesture,mods,(x,y))
            if target:
                self._click = (target,mods,(x,y),self.search.projection)
        if mode:
            self._report("press", button, x, y, mods)
        return bool(mode)

    def pointer_release(self, button, x, y, mods):
        if self._pointer and self._physical_button == button:
            mode, button, *_ = self._pointer
            self._pointer = None
            self._dragging = False
            if mode:
                self._report("release", button, x, y, mods)
            elif self._click and self.search.target(x,y,'click') is self._click[0]:
                click = self._click
                def activate():
                    if self._click is click and self._attached:
                        self._click = None
                        item, mask, point, bounds = click
                        if self.search.projection == bounds:
                            self.search.interact(item,"click",mask,point)
                self.delay_click(activate)

    def pointer_move(self, x, y, mods):
        if not self._attached:
            return
        if self._pointer:
            mode, button, *_ = self._pointer
            if mode:
                self._pointer = (mode, button, x, y, mods)
                self._report("motion", button, x, y, mods)
            elif self._dragging:
                if self._click and self.search.target(x,y,"click") is not self._click[0]:
                    self._click = None
                self.select_at(x, y)
                if self.selection():
                    self._click = None
        elif not mods & SHIFT and self._inside(x, y) and self.terminal.mode(1003):
            self._report("motion", None, x, y, mods)

    def pointer_scroll(self, x, y, delta, mods, rows):
        if self._attached and delta and self._inside(x, y):
            if not mods & SHIFT and self._encoders.mouse_mode():
                self._report("press", 4 if delta > 0 else 5, x, y, mods)
            else:
                self.scroll_by(-rows if delta > 0 else rows)
