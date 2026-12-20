"""Private ConPTY helper. Only raw terminal output goes to stdout."""
import ctypes
import json
import os
import signal
import sys
import threading
import time
from pathlib import Path

from winpty import Backend, PTY


def main(shell, cols, rows):
    # The helper, not the embedding GUI, owns the console control policy.
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    if not kernel.SetConsoleCtrlHandler(None, False):
        error = ctypes.get_last_error()
        if error != 6:  # ERROR_INVALID_HANDLE for a GUI launch without a console
            raise ctypes.WinError(error)

    system = Path(os.environ["SystemRoot"]) / "System32"
    if shell == "cmd":
        executable, args = system / "cmd.exe", " /D"
    else:
        executable = system / "WindowsPowerShell" / "v1.0" / "powershell.exe"
        args = " -NoLogo -NoProfile"
    pty = PTY(cols, rows, backend=Backend.ConPTY)
    if not pty.spawn(str(executable), cmdline=args, cwd=os.getcwd()):
        raise OSError(f"Could not start {executable.name} in ConPTY")

    stopped = threading.Event()
    failures = []

    def write_input():
        try:
            # A private buffered reader avoids holding sys.stdin’s lock at
            # interpreter shutdown if the shell exits before GUI input ends.
            with os.fdopen(0, "rb", closefd=False) as stream:
                for line in stream:
                    value = json.loads(line)
                    if isinstance(value, str):
                        pty.write(value)
                    else:
                        pty.set_size(*value)
        except Exception as exc:
            if pty.isalive():
                failures.append(exc)
        finally:
            stopped.set()

    try:
        threading.Thread(target=write_input, daemon=True).start()
        while not stopped.is_set():
            try:
                data = pty.read(blocking=False)
            except EOFError:
                break
            if data:
                sys.stdout.buffer.write(data.encode("utf-8"))
            elif not pty.isalive() or pty.iseof():
                break
            else:
                stopped.wait(0.005)
        if failures:
            raise failures[0]
    finally:
        if pty.isalive():
            try:
                os.kill(pty.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        deadline = time.monotonic() + 2
        while pty.isalive() and time.monotonic() < deadline:
            time.sleep(0.01)
    if pty.isalive():
        raise RuntimeError("ConPTY child failed to exit")
    return pty.get_exitstatus()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3])))
