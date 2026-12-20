"""A deterministic byte producer. Pipe stdout into probe.py."""
import sys

STREAM = (
    b"\x1b[2J\x1b[H"
    b"\x1b[96m~/gadren\x1b[0m  $ tty-probe --check\r\n\r\n"
    b"\x1b[1mTerminal preview\x1b[0m\r\n"
    b"\x1b[90mGhostty VT  /  Qt 6  /  byte stream\x1b[0m\r\n\r\n"
    b"\x1b[41m    \x1b[43m    \x1b[42m    \x1b[46m    "
    b"\x1b[44m    \x1b[45m    \x1b[47m    \x1b[0m\r\n\r\n"
    b"\x1b[92m  ok\x1b[0m   ANSI foreground and background\r\n"
    b"\x1b[92m  ok\x1b[0m   Cursor addressing\r\n"
    b"  ..   \x1b[38;2;255;174;95m24-bit color\x1b[0m"
    b"\x1b[10;3H\x1b[92mok\x1b[0m"
    b"\x1b[12;1H\x1b[96m~/gadren\x1b[0m  $ "
)

if __name__ == "__main__":
    sys.stdout.buffer.write(STREAM)
