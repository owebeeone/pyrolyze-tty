"""Bounded regex protocol. The child receives patterns and one visible logical line."""

import multiprocessing
import re
import struct
from concurrent.futures import ThreadPoolExecutor

LIMIT = 256 * 1024
PAIR = struct.Struct("<ii")


def _serve(pipe):
    pipe.send_bytes(b"ready")
    try:
        while True:
            pattern, line = pipe.recv()
            try:
                regex = re.compile(pattern)
                if line is None:
                    pipe.send_bytes(b"ok")
                    continue
                offsets = [0]
                for char in line:
                    offsets.append(offsets[-1] + len(char.encode()))
                names = repr(regex.groupindex.copy()).encode()
                header = struct.pack("<II", regex.groups + 1, len(names)) + names
                reply = bytearray(b"M" + header)
                hits = 0
                for match in regex.finditer(line):
                    if match.start() == match.end():
                        continue
                    if hits == 256:
                        reply[0] = ord("T")
                        break
                    if len(reply) + len(match.regs) * PAIR.size > LIMIT:
                        reply = b"overflow"
                        break
                    for a, b in match.regs:
                        reply.extend(PAIR.pack(offsets[a], offsets[b]) if a >= 0 else PAIR.pack(-1, -1))
                    hits += 1
                pipe.send_bytes(reply)
            except (ValueError, RecursionError, OverflowError, re.error):
                pipe.send_bytes(b"invalid")
    except (EOFError, OSError):
        pass


class Worker:
    def __init__(self):
        self.pool = ThreadPoolExecutor(1)
        self.process = None

    def _stop(self):
        if self.process:
            self.pipe.close()
            self.process.kill()
            self.process.join()
            self.process.close()
            self.process = None

    def _request(self, pattern, line):
        try:
            return self._exchange(pattern, line)
        except (OSError, EOFError) as exc:
            self._stop()
            raise ValueError("Rule worker unavailable") from exc

    def _exchange(self, pattern, line):
        if self.process is None:
            ctx = multiprocessing.get_context("spawn")
            self.pipe, child = ctx.Pipe()
            self.process = ctx.Process(target=_serve, args=(child,), daemon=True)
            self.process.start()
            child.close()
            if not self.pipe.poll(8) or self.pipe.recv_bytes(32) != b"ready":
                self._stop()
                raise ValueError("Rule worker unavailable")
        self.pipe.send((pattern, line))
        if not self.pipe.poll(0.1):
            self._stop()
            raise ValueError("Rule timed out")
        data = self.pipe.recv_bytes(LIMIT)
        if data in (b"overflow", b"invalid"):
            raise ValueError("Invalid or oversized rule result")
        return data

    def validate(self, pattern):
        self.pool.submit(self._request, pattern, None).result()

    def submit(self, pattern, line):
        return self.pool.submit(self._request, pattern, line)

    def close(self):
        self.pool.shutdown(wait=True, cancel_futures=True)
        self._stop()


def unpack(data, text):
    from ast import literal_eval

    if not 9 <= len(data) <= LIMIT or data[:1] not in (b"M", b"T"):
        raise ValueError("Invalid result frame")
    count, length = struct.unpack_from("<II", data, 1)
    if count < 1 or length > len(data) - 9 or (len(data) - 9 - length) % (count * PAIR.size):
        raise ValueError("Invalid result shape")
    names = literal_eval(data[9 : 9 + length].decode())
    if not isinstance(names, dict) or any(not 0 < i < count for i in names.values()):
        raise ValueError("Invalid group names")
    spans = list(PAIR.iter_unpack(data[9 + length :]))
    offsets = {0: 0}
    size = 0
    for i, c in enumerate(text):
        size += len(c.encode())
        offsets[size] = i + 1
    for i in range(0, len(spans), count):
        group = spans[i : i + count]
        if any(
            (a, b) != (-1, -1) and (a not in offsets or b not in offsets or b < a) for a, b in group
        ):
            raise ValueError("Invalid capture")
        a, b = group[0]
        if not 0 <= a < b:
            raise ValueError("Invalid match range")
        yield offsets[a], offsets[b], group[1:], names
