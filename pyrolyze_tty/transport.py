"""Nonblocking session for hosts that drive I/O from their own event loop."""
import os
import subprocess
import sys
import time
from contextlib import contextmanager


class Port:
    """Queue input, flush as space permits and return one bounded output batch."""

    def __init__(self, child, read, write, resize, encode=bytes):
        self.child = child
        self.read = read
        self.write = write
        self.resize = resize
        self.encode = encode
        self.pending = bytearray()

    def send(self, data):
        self.pending.extend(self.encode(data))

    def flush(self):
        """Keep input flowing even between search batches."""
        if self.pending:
            try:
                count = self.write(self.pending)
            except BlockingIOError:
                count = 0
            except BrokenPipeError:
                self.pending.clear()
                count = 0
            if count:
                del self.pending[:count]

    def poll(self):
        """Return bytes, or None once the final output has drained."""
        self.flush()
        return self.read()


@contextmanager
def open_port(size, shell=None):
    if sys.platform == "win32":
        from .conpty_protocol import command_line, message

        with subprocess.Popen(command_line(shell, size), bufsize=0, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, creationflags=subprocess.CREATE_NO_WINDOW) as child:
            try:
                for stream in (child.stdin, child.stdout):
                    os.set_blocking(stream.fileno(), False)

                def read():
                    chunk = child.stdout.read(65536)
                    if chunk is None:
                        return b""  # No bytes ready yet.
                    return chunk or None

                def resize(cols, rows):
                    port.send((cols, rows))

                port = Port(child, read, child.stdin.write, resize, message)
                yield port
            finally:
                child.stdin.close()
                # The helper can be blocked writing a full output pipe. Drain
                # until its input thread observes EOF and releases the child.
                deadline = time.monotonic() + 3
                while child.poll() is None:
                    if time.monotonic() >= deadline:
                        child.kill()
                        child.wait()
                        raise RuntimeError("ConPTY helper failed to stop")
                    if not child.stdout.read(65536):
                        time.sleep(0.01)
    else:
        import termios
        from .posix_session import read_output, spawn

        with spawn(size, shell) as (child, master):
            def read():
                data, eof = read_output(master)
                return None if eof and not data else data

            def resize(cols, rows):
                termios.tcsetwinsize(master, (rows, cols))

            yield Port(child, read, lambda data: os.write(master, data), resize)
