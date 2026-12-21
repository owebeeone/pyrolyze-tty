"""Text rules consume logical lines and project back onto physical cells."""

import ipaddress
import re
import unicodedata
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit

from ghostty._ffi import check, ffi, lib
from ghostty.core import read_bytes

from .matches import spans, wide
from .rule_worker import unpack


@dataclass(frozen=True)
class Style:
    foreground: str | None = None
    background: str | None = None
    underline: bool | None = None

    def __post_init__(self):
        for color in self.foreground, self.background:
            if color is not None and not re.fullmatch("#[0-9a-fA-F]{6}", color):
                raise ValueError("Expected #RRGGBB")


@dataclass(frozen=True)
class Rule:
    id: str
    kind: str
    pattern: str = ""
    style: Style = Style(underline=True)
    gestures: tuple = ()


DEFAULT_RULES = (
    Rule("hyperlink", "hyperlink", gestures=("click", "context")),
    Rule("url", "url", gestures=("click", "context")),
)


@dataclass(frozen=True)
class Decoration:
    rule: Rule
    spans: tuple
    text: str
    destination: str | None
    source: bytes = b""
    groups: tuple = ()
    names: tuple = ()

    def captures(self):
        size = sum(b - a for a, b in self.groups)
        size += sum(self.groups[i - 1][1] - self.groups[i - 1][0] for _, i in self.names)
        if size > 65536:
            raise ValueError("Capture limit exceeded")
        values = tuple(self.source[a:b].decode() if a >= 0 else None for a, b in self.groups)
        return values, tuple((name, values[i - 1]) for name, i in self.names)


def address(value):
    """Return the exact normalized web target used for both display and open."""
    if (
        not value
        or any(c.isspace() or unicodedata.category(c).startswith("C") or c in "\\<>\"'" for c in value)
        or re.search(r"%(?![a-fA-F0-9]{2})|%(?:0[0-9a-f]|1[0-9a-f]|7f)", value, re.IGNORECASE)
    ):
        return None
    try:
        p = urlsplit(value)
        if (
            p.scheme not in ("http", "https")
            or not p.hostname
            or "@" in p.netloc
            or "%" in p.netloc
            or p.netloc.endswith(":")
        ):
            return None
        host = p.hostname.encode("idna").decode("ascii")
        if ":" in host:
            if not re.fullmatch(r"\[[^\]]+\](?::[0-9]+)?", p.netloc):
                return None
            host = f"[{ipaddress.IPv6Address(host)}]"
        elif "[" in p.netloc or any(
            not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", part, re.IGNORECASE)
            for part in host.rstrip(".").split(".")
        ):
            return None
        if p.port is not None:
            host += f":{p.port}"
        return urlunsplit((p.scheme, host, p.path, p.query, p.fragment))
    except (ValueError, UnicodeError):
        return None


def _row(t, y, key):
    row = ffi.new("GhosttyRow *")
    flag = ffi.new("bool *")
    check(lib.ghostty_grid_ref_row(t.ref(0, y, "screen"), row), "row")
    check(lib.ghostty_row_get(row[0], key, flag), "flag")
    return flag[0]


def _uri(ref):
    cell = ffi.new("GhosttyCell *")
    link = ffi.new("bool *")
    check(lib.ghostty_grid_ref_cell(ref, cell), "link cell")
    check(lib.ghostty_cell_get(cell[0], lib.GHOSTTY_CELL_DATA_HAS_HYPERLINK, link), "link")
    if link[0]:
        return read_bytes(
            lambda buf, n, out: lib.ghostty_grid_ref_hyperlink_uri(ref, buf, n, out), "uri"
        ).decode("utf-8", "replace")


def lines(t, cells, urls_only):
    """Reuse painted text except for offscreen continuations and linked cells."""
    bar = t.get("scrollbar", "GhosttyTerminalScrollbar")
    cols = t.size[0]
    visible = {(y + bar.offset, x): text for x, y, text, *_ in cells if text}
    colons = {y for (y, x), text in visible.items() if ":" in text}
    y = bar.offset
    while y and _row(t, y, lib.GHOSTTY_ROW_DATA_WRAP_CONTINUATION):
        y -= 1
        if (bar.offset - y) * cols > 65536:
            yield None
            y = bar.offset
            while y < bar.offset + bar.len and _row(t, y, lib.GHOSTTY_ROW_DATA_WRAP_CONTINUATION):
                y += 1
            break
    while y < bar.offset + bar.len:
        text, points, links = [], [], []
        linked = False
        while True:
            has_links = _row(t, y, lib.GHOSTTY_ROW_DATA_HYPERLINK)
            wrap = _row(t, y, lib.GHOSTTY_ROW_DATA_WRAP)
            if urls_only and not (wrap or text or has_links or y in colons):
                y += 1
                break
            linked |= has_links
            if not bar.offset <= y < bar.offset + bar.len:
                buf, length = ffi.new("uint32_t[32]"), ffi.new("size_t *")
                for x in range(cols):
                    check(
                        lib.ghostty_grid_ref_graphemes(t.ref(x, y, "screen"), buf, 32, length), "text"
                    )
                    if length[0]:
                        visible[y, x] = "".join(chr(buf[i]) for i in range(length[0]))
            x = 0
            while x < cols:
                s = visible.get((y, x), " ")
                size = 1
                if not s.isascii() or (s == " " and x == cols - 1):
                    kind = wide(t.ref(x, y, "screen"))
                    if kind == lib.GHOSTTY_CELL_WIDE_SPACER_HEAD:
                        break
                    size = 2 if kind == lib.GHOSTTY_CELL_WIDE_WIDE else 1
                uri = _uri(t.ref(x, y, "screen")) if has_links else None
                text.append(s)
                points.extend([(y, x, x + size)] * len(s))
                links.extend([uri] * len(s))
                x += size
            y += 1
            if len(points) > 65536:
                yield None
                while y < bar.offset + bar.len and _row(t, y, lib.GHOSTTY_ROW_DATA_WRAP_CONTINUATION):
                    y += 1
                text.clear()
                break
            if not wrap or y >= bar.total:
                break
        line = "".join(text).rstrip()
        if len(line.encode()) > 65536:
            yield None
        elif line and (not urls_only or linked or "://" in line):
            yield line, points, links[: len(line)], cols


def matches(rule, row, reply=None):
    text, points, links, cols = row
    data = text.encode()
    if len(data) > 65536:
        raise ValueError("Line exceeds rule budget")

    def make(a, b, url=None, groups=(), names=()):
        area = spans(points[a][:2], (points[b - 1][0], points[b - 1][2]), cols)
        return Decoration(rule, area, text[a:b], url, data, tuple(groups), tuple(names))

    if rule.kind == "hyperlink":
        i = 0
        while i < len(text):
            j = i + 1
            while j < len(text) and links[j] == links[i]:
                j += 1
            if links[i]:
                yield make(i, j, links[i])
            i = j
    elif rule.kind == "url":
        for m in re.finditer(r"""https?://[^\s<>"'\x00-\x1f\x7f]+""", text, re.IGNORECASE):
            url = m[0].rstrip(".,;:!?")
            excess = {b: url.count(b) - url.count(a) for a, b in ("()", "[]", "{}")}
            end = len(url)
            while end:
                last = url[end - 1]
                if excess.get(last, 0) > 0:
                    excess[last] -= 1
                elif last not in ".,;:!?":
                    break
                end -= 1
            url = url[:end]
            if not any(links[m.start() : m.end()]) and address(url):
                yield make(m.start(), m.start() + len(url), url)
    elif rule.kind == "literal":
        for m in re.finditer(re.escape(rule.pattern), text):
            yield make(*m.span())
    else:
        for a, b, groups, names in unpack(reply, text):
            yield make(a, b, None, groups, names.items())
