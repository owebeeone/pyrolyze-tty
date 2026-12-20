"""One-shot timers for the nested AppKit event loop during an Aqua resize."""
import _tkinter
import ctypes as c
from ctypes.util import find_library

# Enter through the same Tcl library as Tk. Calling Python widget methods
# directly in the nested loop can deadlock on _tkinter's interpreter lock.
_eval = c.CDLL(_tkinter.__file__).Tcl_EvalEx
_size = c.c_ssize_t if int(_tkinter.TCL_VERSION.split(".")[0]) >= 9 else c.c_int
_eval.argtypes = (c.c_void_p, c.c_char_p, _size, c.c_int)
_cf = c.CDLL(find_library("CoreFoundation"))
_tracking = c.c_void_p.in_dll(c.CDLL(find_library("AppKit")), "NSEventTrackingRunLoopMode")
_ptr = c.c_void_p
_callback = c.CFUNCTYPE(None, _ptr, _ptr)
_cf.CFAbsoluteTimeGetCurrent.restype = c.c_double
_cf.CFRunLoopGetMain.restype = _ptr
_cf.CFRunLoopTimerCreate.argtypes = (
    _ptr, c.c_double, c.c_double, c.c_ulong, c.c_long, _callback, _ptr,
)
_cf.CFRunLoopTimerCreate.restype = _ptr
_cf.CFRunLoopAddTimer.argtypes = (_ptr, _ptr, _ptr)
_cf.CFRunLoopAddTimer.restype = None
_cf.CFRunLoopTimerInvalidate.argtypes = (_ptr,)
_cf.CFRunLoopTimerInvalidate.restype = None
_cf.CFRelease.argtypes = (_ptr,)
_cf.CFRelease.restype = None

# Keep the native callback alive even when a widget cancels its own timer.
_callbacks = {}


@_callback
def _fire(timer, context):
    callback = _callbacks.pop(timer, None)
    if callback:
        interp, command = callback
        _eval(interp, command, len(command), 0)


def schedule(milliseconds, interp, command):
    """Run only the fixed command name registered by the widget on the Tk thread."""
    deadline = _cf.CFAbsoluteTimeGetCurrent() + milliseconds / 1000
    timer = _cf.CFRunLoopTimerCreate(None, deadline, 0, 0, 0, _fire, None)
    if not timer:
        return None
    _callbacks[timer] = (interp, command)
    _cf.CFRunLoopAddTimer(_cf.CFRunLoopGetMain(), timer, _tracking)
    _cf.CFRelease(timer)  # The run loop now owns the timer.
    return timer


def cancel(timer):
    if _callbacks.pop(timer, None) is not None:
        _cf.CFRunLoopTimerInvalidate(timer)
