"""POSIX controlling terminal and bounded nonblocking reads."""
import errno
import os
import pty
import shutil
import subprocess
import sys
import termios
from contextlib import contextmanager


def read_output(fd):
    # PTYs can return only a kilobyte per read. Paint one snapshot per
    # bounded batch while leaving time for keyboard and resize events.
    data = bytearray()
    eof = False
    while len(data) < 65536:
        try:
            chunk = os.read(fd, 65536 - len(data))
        except BlockingIOError:
            break
        except OSError as exc:
            if exc.errno != errno.EIO:
                raise
            chunk = b""
        if not chunk:
            eof = True
            break
        data.extend(chunk)
    return bytes(data), eof


@contextmanager
def spawn(size, shell):
    # Set the controlling terminal in a fresh interpreter, avoiding Python
    # callbacks between fork and exec in the GUI process.
    shell = shutil.which(shell) if shell else shutil.which("zsh") or shutil.which("sh")
    if not shell:
        raise FileNotFoundError("No supported shell found")
    master, slave = pty.openpty()
    try:
        os.set_blocking(master, False)
        termios.tcsetwinsize(slave, size[::-1])
        child = subprocess.Popen(
            [sys.executable, "-S", "-c",
             "import os, sys; os.login_tty(int(sys.argv[1])); os.execv(sys.argv[2], sys.argv[2:])",
             str(slave), shell, "-fi" if shell.endswith("zsh") else "-i"],
            pass_fds=(slave,),
            env=dict(os.environ, TERM="xterm-256color", PS1="%F{cyan}%1~%f %# " if shell.endswith("zsh") else "tty $ "),
        )
    except BaseException:
        os.close(master)
        raise
    finally:
        os.close(slave)
    try:
        yield child, master
    finally:
        os.close(master)
        try:
            child.wait(timeout=1)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()
