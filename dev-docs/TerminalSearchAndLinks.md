# Terminal search and links · design and implementation plan

**Review draft · R6–R8.** The requested outcome is one design and delivery
plan for scrollback search, concurrent terms across terminals, URLs and
host-defined text rules. [Follow-up requirements](TerminalFollowUpRequirements.md#r6--search-within-one-terminal)
govern behavior, including R4 for GRIP. This document proposes defaults for
Q1–Q3. It leaves cursor policy and other existing behavior intact.

## First use

In Tk or Qt, choose **Find** in the terminal menu or press Command-F on
macOS or Ctrl-Shift-F elsewhere. The declarative PyRolyze Find panel opens
on the current terminal. Type `timeout` and press Enter to reveal the first
match. Enter advances, Shift-Enter goes back. Next and Previous wrap. The
panel shows the pane name, term and position, for example **Build · timeout ·
3 of 4**. Click a visible match to make it current, including when Find is hidden.

Add a term with **+**, choose its highlight or keep the assigned color,
and remove it with **Remove**. Choose **All terminals** in an embedded host
to search its open panes. The default navigation scope is the active term
in the opening pane. Scope selectors independently choose a pane or all
participating panes, and one term or all terms. Standalone has one pane.
**Escape** or **Close** hides Find and returns focus to its invoking pane if
still present. Queries remain active. **Clear all** removes this search's
terms and highlights across its targets, leaving text rules and selection
intact. Reopen Find to resume. An empty query removes that term's results.

Click or right-click an underlined URL to inspect its destination in a
PyRolyze menu. Choose **Copy Link Address**, **Open Link**, or dismiss.
Normal text selection and copying always use the displayed text. No menu
choice is pre-executed. Standalone supports web URLs by default. An embedded
host can disable links, replace the menu and add rules such as source locations.

## Scope and evidence

Only TTY developer documents and review records change now. Future work
below stays within this member, its standalone apps, Gryth plugin and
examples. PyRolyze, Gryth, GRIP, Ghostty and toolkit libraries are reference
dependencies. No new service, runtime dependency change, release, AppKit
frontend, global renderer rewrite or shared session is assumed.

A local macOS probe used the installed libghostty-py 0.3.3 CFFI interface.
On a 14 × 3 terminal feed these lines separated by CRLF, without a final newline.

```text
error warning
error timeout
retry retry
retry
last line
click
```

Wrap `click` in OSC 8 with destination `https://example.org/a`. Create one
`ghostty_search_new` per term on the same terminal, set NEEDLE, run, and
read TOTAL_MATCHES. In order, error, warning, timeout and retry returned
**2, 1, 1, 3** including offscreen history. Append CRLF followed by
`error warning retry`, then feed and run each search again. Counts became
**3, 2, 1, 4**. The grid reference on the second cell of click yielded the
destination via `ghostty_grid_ref_hyperlink_uri`. Separate probes found
`error` across a soft wrap after twelve digits, excluded `time` + CRLF +
`out` for timeout, and matched all four ASCII case variants of error.

These checks establish independent searches and URI lookup. They leave
range extraction, streaming latency, Unicode behavior, navigation, reflow
and platform parity for the first implementation step. One native search
per active nonempty term is the starting choice. Do not rely on a combined
multi-pattern query or scrape the rendered widget.

## Ownership and interfaces

```mermaid
flowchart LR
    Host[Pane model and search coordinator] -->|configuration and commands| Session[TTY session]
    Session -->|facts and requests| Host
    Host -->|summary taps| GRIP
    GRIP -->|use_grip| UI[PyRolyze Find and menus]
    UI -->|intents| Host
    Session -->|visible spans| View[Tk and Qt painters]
    View -->|cell gestures| Session
    Session <--> VT[Ghostty terminal]
```

The session owns search handles, query state, rules and current results.
In Gryth tie this lifetime to [Shell](../pyrolyze_tty/gryth_plugin.py), which
owns the terminal across view replacements. Standalone ties it to the open
terminal context. Use the same session with a local model when GRIP is absent.
The host owns aggregation, pane labels and ordering. Keep one coordinator
per desk, with one active search set. Only explicitly included panes
participate. All terminals means the desk's current open panes at selection
time. Refresh the target set explicitly to include later arrivals.

Extend the existing [controller](../pyrolyze_tty/controller.py) with typed
payloads and validated actions. Names below describe proposed contracts.

| Surface | Behavior |
|---|---|
| Search configuration | Ordered collection of terms with stable ID, literal query and optional style. Default empty. Reject duplicate IDs atomically. Diff by ID. A style change only repaints. A query change increments its revision and clears only that term's current hit. |
| Rule configuration | Ordered rules with unique ID, literal, regex or hyperlink matcher, optional foreground, background and underline, and supported gestures. Built-in HTTP(S) detection and OSC 8 start enabled. Explicit empty rules disables them. Replacing rules expires old interactions. |
| Commands | Show or hide Find, set targets, upsert or remove a term, clear search, next, previous, reveal a specific match, inspect a result page, and choose or cancel a menu item. The host can issue all independently of panel visibility. |
| Facts | Per pane and term report progress (searching, complete or failed), count so far, current ordinal and range, query revision and result generation. Publish activation with pane, term, local ordinal, count, range and match token. Publish empty or failed state explicitly. |
| Rule request | Pane, binding generation, rule ID and revision, displayed match, named and numbered captures, optional destination, range, gesture, modifiers and pointer coordinates. Deliver only to the registered handler for this pane. |

Use [the pane example](../examples/panes_ui.py) for input taps and
`use_grip`. Persist configuration and summary state in memory only. Deliver
individual commands through the live handle and existing request serial
mechanism for synchronous replies only. A rule interaction is a notification
carrying a separate opaque menu token. It never extends the callback's
reply lifetime. The pane model registers one pending menu before notifying
the host. The host binds its allowed action IDs to that token before display.
Recheck liveness after callbacks, including callbacks that close a pane.
A later PyRolyze choice submits a fresh command via the current handle,
with the token and chosen ID, without the original request event.
Cancellation uses the token alone. Two Next presses advance twice. A render or configuration echo
never replays a command. Do not put shell streams, whole histories or raw
native references in GRIP. Supply paged results on demand as ranges and
opaque tokens. Host calls can select a token without driving the UI.

## Search and lifetime

1. Scan retained main-screen history and live rows in logical lines. Join
   soft wraps only. Default to case-insensitive literal matching, with the
   same case behavior on both frontends. Verify non-ASCII against the pinned
   engine and document its semantics. Use original grapheme-to-cell offsets,
   including combining characters and double-width cells. Report zero-based
   screen-relative row and column ranges with exclusive ends, split into
   half-open spans per physical row. Row zero is the oldest retained row.
2. Drive native work on the terminal's owning event loop. Interleave bounded
   search ticks round-robin across terms and panes, yielding to input and PTY
   reads. On output request another feed pass. Coalesce changes, finish a
   pass before consuming the next batch and publish progress even during
   continuous writes. Use full runs only in probes. Disable implicit native
   scrolling so only an explicit reveal changes the viewport.
3. Give each session an immutable identity independent of a recycled pane
   label. Scope tokens to session, screen, term ID, query revision, result
   generation and occurrence. Never recycle revisions after remove/re-add.
   Treat ranges as snapshots. At each mutation expire stale coordinates
   before dispatch, revalidate tracked anchors and matching text, and rebuild
   affected ranges. Use [viewport tracking](../pyrolyze_tty/viewport.py) for
   the current match. Preserve it through scroll, append or reflow if its
   referenced text survives. Drop overwritten or evicted hits and renumber.
   Clear the current hit if lost. Next then starts at the first remaining hit.
4. On alternate-screen entry suspend main-screen search and invalidate its
   pending interactions. Search the active alternate buffer alone. On return
   rebuild the main results from the retained queries, invalidating alternate
   tokens. Never combine the two buffers. Scrolling only changes projection.
5. Order by host pane registration order, then retained row, column and term
   order. Keep counts and the current hit independently per pane and term.
   An aggregate view additionally shows the global ordinal and total in its
   chosen scope. Count each term's hit separately. With no current hit,
   Previous starts at the last. Skip empty panes. While incomplete show
   provisional counts, enable navigation only over validated published hits
   and label partial results. Wrap within the selected scope. Direct reveal
   scrolls just enough to expose the hit, focusing its pane on host navigation
   while Find retains keyboard focus for repeated steps from its controls.
6. Moving a tab retains the session, searches and shell. Remove view timers,
   menus and callbacks before replacing the view, then reproject into the
   new grid. Feed session invalidation from Shell.poll even when it writes
   directly to the terminal between views. Test output and eviction in that gap.
   Route by session identity and check the current binding generation
   for UI requests. Closing a pane removes it from aggregates, cancels work,
   frees search handles and tracked references before terminal disposal.
   Return STALE for expired commands. Never silently retarget by ordinal.
   A term failure clears its unsafe results, leaves other terms usable and
   offers retry. No search failure should stop the shell.

If native ranges, progress or stable navigation fail the feasibility tests,
use a TTY-local scan of immutable logical-line snapshots with cell maps.
Copy in bounded slices on the owner thread, validate against intervening
edits and rescan changed lines. Reuse the same mapping for text rules.
Choose the working route before expanding dependencies.

## Links, text rules and shared painting

Read OSC 8 metadata from cells, including links whose labels differ from
their target. Recognize ordinary HTTP(S) URLs on logical lines using a
bounded scanner. Stop at whitespace, controls and quotes. Trim trailing
sentence punctuation and unmatched closing brackets. An explicit hyperlink
takes precedence over a guessed URL on the same cells, including when its
scheme is blocked. Preserve balanced URL parentheses.

Run host rules on logical lines intersecting the viewport, including
offscreen wrap continuations. Match literals exactly and regexes with
explicit pattern flags. Ignore zero-length hits. Supply captures from
the original text. Use a killable, reusable worker for host regex compilation
and matching with immutable inputs only. Initial proposed limits per rule
are 4 KiB of pattern, 64 KiB per logical line, 256 hits per line and 100 ms
of worker time per batch. Bound the queue to the latest visible work.
Reject invalid configurations before replacing the prior set. Skip oversize
lines with a visible diagnostic, report truncation and stop a timed-out rule
until edited or retried. Reap workers on close.

Keep one immutable line snapshot per job. Send only fixed-width UTF-8
byte offset pairs for matches and groups, with unmatched groups marked
absent. Reuse a bounded group-name table per pattern. Limit each entire
encoded worker reply to 256 KiB including metadata. Check sizes before
appending to the buffer, send a small overflow diagnostic instead of an
oversize batch, and enforce the frame limit before decoding. Keep at most
one batch in flight per worker. Validate all offsets against that same
live snapshot. Only materialize captures for the activated hit. Sum their
byte lengths first, counting repeated spans and aliases. If the total
exceeds 64 KiB, reject the interaction with a diagnostic before allocating
strings or notifying the host. Other matches remain usable.

Match budgets apply to
rules only. For search, page history and results without silently truncating
the retained buffer or fixing the number of terms at four.

Both painters consume one viewport projection keyed by content, viewport,
geometry, rules, queries and theme. Clip to visible rows and share those
same cell spans with hit testing. Base program colors come first. Apply
rule styles per attribute, earlier rules winning ties. Then draw term
highlights in configured order with the active hit strongest. Keep the
active hit distinct by outline, even under selection. Selection owns its
text and fill, cursor draws last. Resolve colors against the live theme.
Never mutate terminal cells, scrollback, clipboard text or selection to
paint a hit. Render only affected visible overlays within the existing
paint cycle.

| Input | Owner and outcome |
|---|---|
| Keyboard | An open menu or focused Find field handles its own keys first. Otherwise honor the pane keymap before defaults. Consume handled keys, including release and repeat, without shell input. |
| Mouse reporting | Keep [current routing](../pyrolyze_tty/input.py). Forward reported gestures to the application unless Shift requests local handling. Decide ownership on press and keep it through release. |
| Local drag or double-click | Preserve normal range and word selection. Delay single-click activation until double-click ambiguity clears. Cancel on drag, target invalidation or view teardown. |
| Local single click | Focus the terminal. A search hit wins over rules. Prefer the current hit, then active term, then configured order. Otherwise use the first clickable rule. |
| Local right-click | Activate and focus the pane. Offer the first applicable rule menu, including on a search hit. Styling-only rules never intercept. Fall back to the terminal menu if unhandled. Restore focus on dismissal if the pane is still active. |

When hits coincide, expose all through navigation. Use earliest start then
shortest range for remaining ties. An explicit link suppresses automatic
URL detection, while the host controls ordering of its own rules.

Treat terminal content as untrusted. Display the actual destination as plain
text with controls escaped. Use a single parsed absolute HTTP(S) destination
with a host, no embedded credentials, raw controls, whitespace, ambiguous
backslashes or invalid escapes for the built-in Open action. Show its
normalized host and full destination before confirmation. Reject malformed
and other schemes for opening. Allow copying a valid address as plain text.
No implicit launch, shell interpolation, executable actions from output or
network previews. Only the host registers action IDs. Use the platform URL
opener on an explicit, validated choice and surface failure. Bind each menu
to its session, binding, content, rule and original target. Revalidate on
selection, check the offered ID, and consume the menu token before invoking
any action. Invalidate on dismissal, replacement, rebind or close. A replay
or expired choice returns STALE. An unoffered ID returns INVALID. Never execute stale captures. Keep queries, URLs and captures out
of logs and persisted preferences.

### Required boundary tests

- Let the rule notification return, then choose Open. One fresh command
  succeeds. Duplicate submission, dismissal before choice and rebinding
  before choice each produce zero additional opens. Include a reentrant
  host callback and check ordinary synchronous controller replies.
- Repeat `(?=(.*))` 100 times followed by a dot on a 60 KiB ASCII line.
  For 256 hits, 101 offset pairs of two 32-bit integers per hit take
  206,848 bytes before framing. Check the encoded cap and diagnostic path
  with additional groups. The first hit alone exceeds the activation cap.
  Verify rejection without expanded capture strings, responsive shell
  input and successful subsequent activation of a small safe match.

## Delivery order and exit tests

Each step starts with a failing case in the appropriate existing harness.
Steps 3 and 4 share step 2 and can proceed independently. These are future
implementation tests. The feasibility observations above are the only
runtime evidence for this design.

| Step | Member work | Evidence to advance |
|---|---|---|
| 1 · Verify engine | Isolate native search and URI reads behind a small adapter. Check lifetime, indexing, backing buffer ownership, viewport and all-match ranges, selection scrolling, tick/feed and build availability. | Reproduce the fixture above on each platform. Test soft versus hard breaks, wide cells, combining marks, case, overlap, hidden links, deletion and resize during search. Record native or fallback decision for each missing capability. |
| 2 · Session and projection | Add pane-scoped search state, revision checks and projection. Integrate viewport mutations, both painters and gesture arbitration. | Replay the same log in Tk and Qt. Compare visible spans, pixels and click targets after reflow, eviction, overwrite and alternate-screen return. Assert unchanged selection, copied bytes and explicit ANSI colors after clear. |
| 3 · Find and GRIP | Extend controller validation and request dispatch, pane taps, both declarative Find surfaces, keymaps and menus. Include standalone defaults. | Run a 23-hit log with continuing output. Click hit seven and observe 7 of 23 in Find and the host. Hide Find, issue Next twice from the host, then clear. Check offscreen reveal, wrapping, Escape, no shell leakage and no replay on theme changes. |
| 4 · Links and rules | Add OSC 8 and URL recognition, rule worker, host action provider and declarative context menus. | Exercise a disguised URL, wrapped URL and named path and line captures for src/main.py:42. Select Open once with a fake opener, dismiss another, copy unchanged display text, reject unsafe targets, test stale clicks, ordinary menu fallback and timeout recovery. |
| 5 · Multiple panes | Wire Gryth sessions and the GRIP example to a coordinator. Expose independent term editing, combined ordering and target selection. | Search Build and Test for error, warning, timeout and retry with distinct styles. Click Build timeout 3 of 4, jump into Test, remove warning alone, add a fifth term, detach and redock. Close and replace a pane during a scan. Reject old tokens and confirm no false activation or shell restart. |
| 6 · Compatibility | Document commands, defaults, API examples and fallback behavior. Extend the existing Gryth and GRIP integration examples. | Run mapped Tk and Qt on macOS, Windows, Pi Linux and WSL in transactional and Direct modes. Check focus, selection, Vim mouse input, held resize, ongoing output, cancellation and shutdown. Record elapsed search time, input latency and memory for large histories against search off. Mark unavailable combinations explicitly. |

Use [the existing examples](../examples/README.md) for launches and
per-backend processes. Include a no-GRIP install check. Exercise the host
without opening Find. Repeat menu dispatch with a callback that closes the
pane, and verify cleanup when no frontend remains. No performance threshold
is claimed before measurement.
