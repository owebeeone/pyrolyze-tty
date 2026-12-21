"""Per-terminal libghostty input encoders. All coordinates are grid-local pixels."""
from ghostty._ffi import check, ffi, lib
from ghostty.core import init_sized

# GhosttyMods is a packed uint16. The Python binding omits the C macros.
SHIFT, CTRL, ALT, SUPER = 1, 2, 4, 8
KEYS = {
    **{name: "ARROW_" + name.upper() for name in ("Left", "Right", "Up", "Down")},
    **{name: name.upper() for name in ("Home", "End", "Tab", "Delete", "Insert",
                                       "Backspace", "Escape", "Enter")},
    **{f"F{i}": f"F{i}" for i in range(1, 13)},
    **{str(i): f"DIGIT_{i}" for i in range(10)},
    **{chr(i): chr(i) for i in range(65, 91)},
    "PageUp": "PAGE_UP", "PageDown": "PAGE_DOWN", " ": "SPACE", "=": "EQUAL",
    "-": "MINUS", ",": "COMMA", ".": "PERIOD", "/": "SLASH", ";": "SEMICOLON",
    "'": "QUOTE", "[": "BRACKET_LEFT", "]": "BRACKET_RIGHT", "\\": "BACKSLASH",
    "`": "BACKQUOTE",
}


def _allocate(name, create, free):
    ptr = ffi.new(name + " *")
    check(create(ffi.NULL, ptr), name)
    return ffi.gc(ptr[0], free)


def _encode(function, encoder, event, capacity):
    # Mouse encoding is stateful. Do not query the size by encoding twice.
    buf, length = ffi.new("uint8_t[]", capacity), ffi.new("size_t *")
    check(function(encoder, event, buf, capacity, length), "encode input")
    return ffi.buffer(buf, length[0])[:]


class Encoders:
    def __init__(self, terminal):
        self.terminal = terminal
        self.keys = _allocate("GhosttyKeyEncoder", lib.ghostty_key_encoder_new,
                              lib.ghostty_key_encoder_free)
        self.mouse = _allocate("GhosttyMouseEncoder", lib.ghostty_mouse_encoder_new,
                               lib.ghostty_mouse_encoder_free)

    def close(self):
        ffi.release(self.keys)
        ffi.release(self.mouse)

    def key(self, name, mods=0, text="", action="press"):
        event = _allocate("GhosttyKeyEvent", lib.ghostty_key_event_new, lib.ghostty_key_event_free)
        with event:
            check(lib.ghostty_key_encoder_set_from_terminal(self.keys, self.terminal._t[0]), "key mode")
            if mods & ALT:
                check(lib.ghostty_key_encoder_set(self.keys, lib.GHOSTTY_KEY_ENCODER_OPT_ALT_ESC_PREFIX,
                                                   ffi.new("bool *", True)), "Alt prefix")
                option = ffi.new("GhosttyOptionAsAlt *", int(text.isascii()))
                check(lib.ghostty_key_encoder_set(self.keys, lib.GHOSTTY_KEY_ENCODER_OPT_MACOS_OPTION_AS_ALT,
                                                   option), "Option key")
            key = getattr(lib, "GHOSTTY_KEY_" + KEYS.get(name, "UNIDENTIFIED"))
            check(lib.ghostty_key_event_set_key(event, key), "key")
            check(lib.ghostty_key_event_set_action(event, getattr(lib, "GHOSTTY_KEY_ACTION_" + action.upper())), "action")
            check(lib.ghostty_key_event_set_mods(event, mods), "modifiers")
            if len(name) == 1 and name.isascii():
                check(lib.ghostty_key_event_set_unshifted_codepoint(event, ord(name.lower())), "codepoint")
            data = text.encode()
            check(lib.ghostty_key_event_set_utf8(event, {"ptr": ffi.from_buffer(data), "len": len(data)}), "text")
            return _encode(lib.ghostty_key_encoder_encode, self.keys, event, 128 + 12 * len(data))

    def mouse_mode(self):
        mode = next((n for n in (1003, 1002, 1000, 9) if self.terminal.mode(n)), None)
        if mode:
            return mode, next((n for n in (1016, 1006, 1015, 1005) if self.terminal.mode(n)), 0)

    def pointer(self, action, button, x, y, mods, cw, ch, *, refresh=True):
        event = _allocate("GhosttyMouseEvent", lib.ghostty_mouse_event_new, lib.ghostty_mouse_event_free)
        with event:
            if refresh:
                check(lib.ghostty_mouse_encoder_set_from_terminal(self.mouse, self.terminal._t[0]), "mouse mode")
            size = init_sized("GhosttyMouseEncoderSize")
            cols, rows = self.terminal.size
            size.screen_width, size.screen_height = cols * cw, rows * ch
            size.cell_width, size.cell_height = cw, ch
            check(lib.ghostty_mouse_encoder_set(self.mouse, lib.GHOSTTY_MOUSE_ENCODER_OPT_SIZE, size), "grid")
            held = ffi.new("bool *", bool(button))
            check(lib.ghostty_mouse_encoder_set(self.mouse, lib.GHOSTTY_MOUSE_ENCODER_OPT_ANY_BUTTON_PRESSED,
                                                held), "button state")
            kind = getattr(lib, "GHOSTTY_MOUSE_ACTION_" + action.upper())
            check(lib.ghostty_mouse_event_set_action(event, kind), "pointer")
            if button:
                check(lib.ghostty_mouse_event_set_button(event, button), "button")
            check(lib.ghostty_mouse_event_set_mods(event, mods), "modifiers")
            pos = {"x": min(max(x, 0), size.screen_width - 1), "y": min(max(y, 0), size.screen_height - 1)}
            check(lib.ghostty_mouse_event_set_position(event, pos), "coordinates")
            return _encode(lib.ghostty_mouse_encoder_encode, self.mouse, event, 128)
