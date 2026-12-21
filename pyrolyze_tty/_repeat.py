"""Preserve Win32's previous-down bit across native focus transfers."""
import sys

if sys.platform == "win32":
    import ctypes as c
    from ctypes import wintypes as w

    _get_focus = c.WINFUNCTYPE(w.HWND)(("GetFocus", c.windll.user32))
    _com = c.WinDLL("comctl32")
    _args = w.HWND, w.UINT, w.WPARAM, w.LPARAM
    _proc = c.WINFUNCTYPE(c.c_ssize_t, *_args, c.c_size_t, c.c_size_t)
    _next = c.WINFUNCTYPE(c.c_ssize_t, *_args)(("DefSubclassProc", _com))
    _install = c.WINFUNCTYPE(w.BOOL, w.HWND, _proc, c.c_size_t, c.c_size_t)(
        ("SetWindowSubclass", _com))
    _remove = c.WINFUNCTYPE(w.BOOL, w.HWND, _proc, c.c_size_t)(
        ("RemoveWindowSubclass", _com))
    _active = {}

    @_proc
    def _message(hwnd, kind, vk, flags, owner, data):
        state = _active.get(owner)
        if state is not None:
            if kind in (0x100, 0x104):  # WM_KEYDOWN, WM_SYSKEYDOWN
                state.last = vk, bool(flags & (1 << 30))
            elif kind in (0x08, 0x82):  # WM_KILLFOCUS, WM_NCDESTROY
                state.stop()
        return _next(hwnd, kind, vk, flags)


class Repeat:
    """Observe only the focused native window on this GUI thread."""
    hwnd = last = None

    def start(self):
        if sys.platform == "win32":
            self.stop()
            hwnd = _get_focus()
            if hwnd and _install(hwnd, _message, id(self), 0):
                self.hwnd = hwnd
                _active[id(self)] = self

    def stop(self):
        if self.hwnd:
            _remove(self.hwnd, _message, id(self))
            _active.pop(id(self), None)
            self.hwnd = self.last = None

    def consume(self, vk):
        last, self.last = self.last, None
        return last is not None and last == (vk, True)
