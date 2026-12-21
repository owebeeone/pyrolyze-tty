"""Check synthetic navigation input at the foreground process boundary."""
import shlex
import shutil
import subprocess
import sys
import time
import unittest

from pyrolyze_tty import Terminal
from pyrolyze_tty.encoding import CTRL, SHIFT, Encoders
from pyrolyze_tty.transport import open_port


class ForegroundInputTest(unittest.TestCase):
    def test_navigation(self):
        windows = sys.platform == "win32"
        if windows:
            # ConPTY converts VT sequences to native console key records.
            program = (
                "Write-Host ('IN'+'PUTREADY'); "
                "$keys=1..7 | ForEach-Object { $k=[Console]::ReadKey($true); "
                "'{0}/{1}' -f $k.Key,[int]$k.Modifiers }; Write-Host ($keys -join ',')"
            )
            expected = "Home/0,End/0,F5/0,PageUp/0,PageDown/0,LeftArrow/4,RightArrow/2"
        else:
            # A raw reader avoids interpretation by the shell line editor.
            expected = b"\x1b[H\x1b[F\x1b[15~\x1b[5~\x1b[6~\x1b[1;5D\x1b[1;2C".hex()
            script = ("import sys,tty; tty.setraw(0); print('IN'+'PUTREADY',flush=True); "
                      f"print(sys.stdin.buffer.read({len(expected) // 2}).hex(),flush=True)")
            program = "exec " + shlex.join([sys.executable, "-I", "-c", script])

        with Terminal(cols=100, rows=20) as terminal, open_port(terminal.size, "powershell" if windows else "sh") as port:
            terminal.on_reply(port.send)

            def wait_for(marker):
                deadline = time.monotonic() + 12
                while time.monotonic() < deadline:
                    data = port.poll()
                    if data is None:
                        break
                    if data:
                        terminal.feed(data)
                        if marker in terminal.text():
                            return
                    time.sleep(.01)
                self.fail(f"Foreground program did not report {marker}")

            port.send(program.encode() + b"\r")
            wait_for("INPUTREADY")
            encoder = Encoders(terminal)
            try:
                for name, mods in (("Home", 0), ("End", 0), ("F5", 0), ("PageUp", 0),
                                   ("PageDown", 0), ("Left", CTRL), ("Right", SHIFT)):
                    port.send(encoder.key(name, mods))
                wait_for(expected)
            finally:
                encoder.close()
                terminal.on_reply(None)

    @unittest.skipUnless(shutil.which("vim"), "requires Vim")
    def test_vim_pointer(self):
        windows = sys.platform == "win32"
        version = subprocess.run(["vim", "--version"], capture_output=True, timeout=5).stdout
        if windows and b"MS-Windows" not in version:
            self.skipTest("requires native Windows Vim")
        with Terminal(cols=80, rows=16) as terminal, open_port(terminal.size, "powershell" if windows else "sh") as port:
            terminal.on_reply(port.send)
            encoder = Encoders(terminal)
            try:
                def wait(predicate):
                    deadline = time.monotonic() + 8
                    while time.monotonic() < deadline:
                        data = port.poll()
                        if data is None:
                            break
                        if data:
                            terminal.feed(data)
                        if predicate():
                            return
                        time.sleep(.01)
                    self.fail(f"Vim at {predicate.__code__.co_firstlineno}, mode {encoder.mouse_mode()}")

                port.send(b"vim -Nu NONE -i NONE -n -c 'set mouse=a laststatus=2 statusline=ROW%l' "
                          b"-c 'call setline(1,range(1,10))'\r")
                wait(lambda: "ROW1" in terminal.text() and encoder.mouse_mode())
                for action in ("press", "release"):
                    port.send(encoder.pointer(action, 1, 1, 81, 0, 10, 20))
                wait(lambda: "ROW5" in terminal.text())
                port.send(b":set mouse=\r")
                wait(lambda: not encoder.mouse_mode())
                self.assertFalse(encoder.pointer("press", 1, 1, 1, 0, 10, 20))
                port.send(b":qa!\r")
            finally:
                encoder.close()
                terminal.on_reply(None)
