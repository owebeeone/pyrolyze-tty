"""Application activation for native user gestures on macOS."""
import sys

if sys.platform == "darwin":
    import ctypes as c
    from ctypes.util import find_library

    # Both Aqua and Cocoa have loaded AppKit by the first mapped gesture.
    # objc_msgSend requires an exact signature per selector on Apple Silicon.
    _objc = c.CDLL(find_library("objc"))
    _ptr = c.c_void_p
    _class = c.CFUNCTYPE(_ptr, c.c_char_p)(("objc_getClass", _objc))
    _sel = c.CFUNCTYPE(_ptr, c.c_char_p)(("sel_registerName", _objc))
    _current = c.CFUNCTYPE(_ptr, _ptr, _ptr)(("objc_msgSend", _objc))
    _event_type = c.CFUNCTYPE(c.c_ulong, _ptr, _ptr)(("objc_msgSend", _objc))
    _active = c.CFUNCTYPE(c.c_bool, _ptr, _ptr)(("objc_msgSend", _objc))
    _activate = c.CFUNCTYPE(c.c_bool, _ptr, _ptr, c.c_ulong)(("objc_msgSend", _objc))


def application_active(*, request=False):
    """A toolkit's remembered focus is insufficient when another app is frontmost."""
    if sys.platform != "darwin":
        return True
    app = _current(_class(b"NSRunningApplication"), _sel(b"currentApplication"))
    active = _active(app, _sel(b"isActive"))
    if request and not active:
        _activate(app, _sel(b"activateWithOptions:"), 2)  # NSApplicationActivateIgnoringOtherApps
        active = _active(app, _sel(b"isActive"))
    return active


def aqua_key_repeat():
    """Read Cocoa's current key-down flag where Tk omitted repeat metadata."""
    if sys.platform == "darwin":
        app = _current(_class(b"NSApplication"), _sel(b"sharedApplication"))
        event = _current(app, _sel(b"currentEvent"))
        # isARepeat is valid only for NSEventTypeKeyDown/Up.
        if event and _event_type(event, _sel(b"type")) == 10:
            return bool(_active(event, _sel(b"isARepeat")))
    return None
