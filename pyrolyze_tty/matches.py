"""Own Ghostty search handles only while a scan is running."""

from ghostty._ffi import check, ffi, lib


def wide(ref):
    cell = ffi.new("GhosttyCell *")
    width = ffi.new("GhosttyCellWide *")
    check(lib.ghostty_grid_ref_cell(ref, cell), "cell")
    check(lib.ghostty_cell_get(cell[0], lib.GHOSTTY_CELL_DATA_WIDE, width), "width")
    return width[0]


def position(terminal, ref):
    pos = ffi.new("GhosttyPointCoordinate *")
    check(
        lib.ghostty_terminal_point_from_grid_ref(
            terminal._t[0], ref, lib.GHOSTTY_POINT_TAG_SCREEN, pos
        ),
        "match location",
    )
    return pos.y, pos.x


def spans(start, end, cols):
    y0, x0 = start
    y1, x1 = end
    return tuple((row, x0 if row == y0 else 0, x1 if row == y1 else cols) for row in range(y0, y1 + 1))


def scan(terminal, query):
    """Yield between ticks. Borrowed ranges never survive a terminal write."""
    if not query:
        return
    handle = ffi.new("GhosttySearch *")
    check(lib.ghostty_search_new(ffi.NULL, handle, terminal._t[0]), "search")
    search = handle[0]
    try:
        buf = ffi.new("uint8_t[]", query.encode())
        needle = ffi.new("GhosttyString *", [buf, len(buf) - 1])
        check(lib.ghostty_search_set(search, lib.GHOSTTY_SEARCH_OPT_NEEDLE, needle), "query")
        scroll = ffi.new("GhosttySearchScroll *", lib.GHOSTTY_SEARCH_SCROLL_NONE)
        check(lib.ghostty_search_set(search, lib.GHOSTTY_SEARCH_OPT_SELECT_SCROLL, scroll), "scroll")
        status = ffi.new("GhosttySearchStatus *")
        while True:
            check(lib.ghostty_search_tick(search, status), "tick")
            if status[0] == lib.GHOSTTY_SEARCH_STATUS_COMPLETE:
                break
            if status[0] == lib.GHOSTTY_SEARCH_STATUS_FEED_REQUIRED:
                check(lib.ghostty_search_feed(search), "search feed")
            yield
        n = ffi.new("size_t *")
        check(lib.ghostty_search_get(search, lib.GHOSTTY_SEARCH_DATA_TOTAL_MATCHES, n), "count")
        if not n[0]:
            return
        arr = ffi.new("GhosttySelection[]", n[0])
        results = ffi.new("GhosttySelectionBuffer *", [arr, n[0], 0])
        check(lib.ghostty_search_get(search, lib.GHOSTTY_SEARCH_DATA_MATCHES, results), "matches")
        cols, _ = terminal.size
        found = []
        for i in reversed(range(results.len)):
            first = position(terminal, ffi.addressof(arr[i], "start"))
            last = ffi.addressof(arr[i], "end")
            y, x = position(terminal, last)
            end = min(cols, x + (2 if wide(last) == lib.GHOSTTY_CELL_WIDE_WIDE else 1))
            found.append(spans(first, (y, end), cols))
            if len(found) == 128:
                yield found
                found = []
        if found:
            yield found
    finally:
        lib.ghostty_search_free(search)
