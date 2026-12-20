# PyRolyze TTY platform support plan

Selected binding: `libghostty-py==0.3.3`. Keep one distribution, `pyrolyze-tty`. Prioritize Qt on
Linux and native Windows, keep macOS passing, and defer Tk and AppKit.
Changes would stay in this member. PyRolyze backends, Ghostty, GWZ, Gadren
and Gyldan are reference-only. Dependency changes outside this member,
publishing and remote machine configuration need separate decisions.

## Implementation checkpoint

The Qt demo uses libghostty-py 0.3.3 across the four tested targets.
POSIX and Windows process ownership are separate. Qt still supplies
the event loop. Windows uses the explicit ConPTY backend in pywinpty.
The Windows resize request is queued in order with input. The native
shell and Vim tests verify the resulting dimensions.

## One package, independent choices

The UI draws the terminal. The transport connects to a process. Ghostty
interprets the bytes between them. A Windows Qt app needs both a working
Ghostty binding and ConPTY. A GUI running inside WSL uses Linux PTYs.

| Proposed installation | Dependencies and behavior |
|---|---|
| `pyrolyze-tty[qt]` | PySide6 and pyrolyze-qt6, first supported UI |
| `pyrolyze-tty[tk]` | Later, pyrolyze-tk and an interpreter with working tkinter |
| `pyrolyze-tty[appkit]` | Later, macOS only, pyrolyze-appkit and PyObjC |
| `pyrolyze-tty[qt,tk]` | Later, both installed, choose at runtime |

Use [optional dependencies and platform markers](https://packaging.python.org/en/latest/specifications/dependency-specifiers/).
Extras add dependencies. They cannot remove mandatory Qt requirements or
select the active UI. While Qt is the sole UI, preserve the current bare
install and CLI. Before offering another UI, move Qt requirements into
the Qt extra, document the bare-install change, and test each extra in
isolation. Bare installs would then expose the core. Keep the existing
Qt widget import lazy for compatibility. Prefer an explicit `--backend`
choice, otherwise use Qt if installed or the only available UI. Explain
missing extras and unsupported OS combinations at startup. No automatic
installs. Verify the selected PyRolyze backends themselves do not pull
in Qt before promising a Qt-free install.

## Ghostty version mapping

The fork is in the Python wrapper. Both wrappers use the upstream Ghostty
engine. These results came from calling `ghostty_build_info` with
`GHOSTTY_BUILD_INFO_VERSION_STRING` in the two macOS ARM64 wheels and
checking the corresponding release metadata.

| Wrapper | Bundled libghostty-vt | Upstream source |
|---|---|---|
| [pyghostty 0.1.4](https://github.com/AnswerDotAI/pyghostty/blob/v0.1.4/pyproject.toml) | `0.1.0-dev` | [6467b1d](https://github.com/ghostty-org/ghostty/commit/6467b1dab0be087fa8f0a7ccc7b3c5b88b9be7a5), 2026-09-30 |
| [libghostty-py 0.3.3](https://pypi.org/project/libghostty-py/0.3.3/) | `1.1.0` | [vt-1.1.0](https://github.com/ghostty-org/ghostty/tree/vt-1.1.0), 2026-12-10 |

The [upstream history](https://github.com/ghostty-org/ghostty/compare/6467b1dab0be087fa8f0a7ccc7b3c5b88b9be7a5...vt-1.1.0)
shows the original pin is an ancestor of the release. Switching wrappers
would also upgrade the engine. Repeat the runtime check on each target
and record the wheel name and upstream pin. A development version string
alone cannot identify an exact commit. The isolated macOS ARM64 trial changed only
the Python imports to `ghostty`. All six tests passed, including the Vim
resize regression, and the rendered PNG matched byte for byte. The old
wrapper was absent from the test environment.

## Scope and readiness check

- First change the dependency pins, imports and README together. Verify a
  clean wheel install without the old wrapper. The private CFFI access
  needs a regression check whenever the binding changes.
- Keep the current Qt rendering API for the platform work. Isolate the
  process transport now. Defer toolkit-neutral rendering and optional
  UI installs until another toolkit is scheduled.
- Review the ConPTY implementation for shutdown under load, correct
  output ordering and handle cleanup. Require target-machine evidence
  before claiming platform support.

## 1. Establish feasibility before refactoring

- Build once and install the wheel outside the checkout in a fresh Python
  3.12 environment per target. Record OS, architecture, Python, libc on
  Linux, display server, dependency versions and failures. First run a
  fixed stream through Ghostty without a shell. Check styled cells, cursor,
  replies, alternate screen, split Unicode and resize.
- [pyghostty 0.1.4](https://pypi.org/project/pyghostty/0.1.4/#files)
  has macOS and Linux x64 and ARM64 wheels. No Windows wheel was listed.
  On native Windows x64, test [libghostty-py](https://pypi.org/project/libghostty-py/0.3.3/#files)
  against that same fixture in isolation. Verify actual DLL loading,
  graphemes, color and style access, reply callbacks and teardown. A wheel
  alone does not establish API parity. If it fails, document the missing
  API and evaluate a matching libghostty-vt build before changing the pin.
  Do not assume that different bindings share an ABI.
- Check the Pi's OS and wheel compatibility before choosing a Qt pin.
  [PySide6 Essentials 6.12.1](https://pypi.org/project/PySide6-Essentials/6.12.1/#files)
  lists a Linux ARM64 wheel targeting glibc 2.39. Try a compatible supported
  Qt release if needed. Record 32-bit systems separately.
- Independently test a native ConPTY child with a maintained binding
  such as [pywinpty](https://pypi.org/project/pywinpty/). Require explicit
  ConPTY selection, reliable UTF-8 round trips, resize and exit. If the
  binding cannot preserve required behavior, evaluate a small Win32 adapter.

## 2. Separate the process transport from Qt

- Deferred until a second UI is scheduled. Replace eager UI imports in `__init__.py` and isolate binding-specific
  calls in `widget.py`. Expose immutable snapshots containing cell positions,
  graphemes, styles, RGB values and cursor state. Keep Qt fonts, colors,
  painting, key translation and event scheduling in the Qt adapter.
- Split process ownership out of `app.py`. Define start, write, resize in
  columns and rows, close, output bytes, exit and error notifications.
  Route terminal replies through the same ordered input path as keys.
  Keep Ghostty mutations on the UI thread. Batch reads before taking a
  snapshot and bound queued data so high output cannot starve keyboard input.
- Retain the 24-pixel copper margins and partial-cell clipping. After a
  60 ms resize pause, apply the final whole-cell size to Ghostty and the
  transport in one UI turn. Ignore unchanged sizes. Cancel pending work
  on close. Surface failures if the peer rejects the final geometry.

## 3. Exercise both transports

**POSIX** — Keep PTY and termios imports platform-local. Preserve nonblocking
reads, partial writes, foreground process groups and child reaping. Cover
Linux end-of-stream behavior and both zsh and sh. Verify native Linux and
WSL independently.

**Native Windows** — Attach PowerShell and cmd to a real pseudoconsole.
Keep blocking reads and writes off the GUI thread. Test output drainage
during shutdown, broken pipes, startup failure, repeated close and
handle cleanup. Pass the final dimensions in columns and rows. Follow
[Microsoft's session lifecycle](https://learn.microsoft.com/en-us/windows/console/creating-a-pseudoconsole-session)
and [resize API](https://learn.microsoft.com/en-us/windows/console/resizepseudoconsole).
If launching WSL from a Windows-hosted window, exercise that separately
through ConPTY.

## 4. Acceptance matrix

| Target | Required evidence |
|---|---|
| macOS Apple Silicon | Existing six tests, packaged CLI and visual baseline |
| Linux x64 | Clean wheel install, offscreen suite and visible desktop run |
| Raspberry Pi ARM64 | Same checks on hardware, typing, sustained output and drag responsiveness |
| The Beast | Confirm host OS and architecture, then run the matching native checks and sustained-output stress test |
| Native Windows | Confirm architecture, Ghostty and ConPTY probes, Qt shell, PowerShell and cmd, close under load |
| WSL on Windows | Linux wheel, PTY suite and a visible WSLg run where available |

Run the same byte fixtures everywhere. Use platform-tolerant glyph checks
and exact flat-color checks. Verify arrow keys, Tab, Backspace, interrupt,
Unicode, ANSI colors, shell exit and window close. Repeat shrink and rapid
growth from 62 × 13 to 122 × 43 in 30 steps. With the existing Vim fixture
require all 40 filler rows in both the snapshot and painted grid without
Ctrl-L. On Windows use native Vim where available and also query the
console dimensions from the child. Record unavailable tests explicitly.
Only claim support for combinations that pass on the target.

## 5. Deferred UI work

After the transport tests pass, prototype a Tk Canvas and an AppKit NSView
using the same snapshots and session contract. Schedule updates on each
toolkit's main loop. Test focus, keyboard mapping, font metrics, high DPI,
resize and teardown in each host. Reuse the same fixtures. Keep these
adapters in this distribution and add their extras only when usable.


## Deferred UI estimate

For one engineer at demo parity, allow roughly 6–10 engineering days.
This source-based estimate assumes the existing PyRolyze mounting hooks
suffice. It excludes IME, complex shaping, clipboard and scrollback work.

| Work | Days | Main risk |
|---|---:|---|
| Shared core | 2–3 | Remove Qt event loop, signal and color assumptions from shared code |
| Tk first | 1–2 | Canvas styled runs, focus and redraw speed on the Pi |
| AppKit | 2–3 | NSView drawing, first responder, Retina scaling and teardown |
| Verification | 1–2 | Isolated installs without Qt, key events, Vim resize and shutdown |

## Platform verification and follow-up findings

All targets loaded libghostty-vt 1.1.0. Test the installed wheel outside
the source tree with the native Windows Qt plugin on the Beast and
offscreen Qt on POSIX. Use a separate Wayland smoke test for Pi and WSLg.

| Target | Environment | Editor and resize coverage |
|---|---|---|
| Apple Silicon macOS | Python 3.12, zsh and sh | Vim, 40 filler rows |
| Raspberry Pi Linux ARM64 | Python 3.12, sh, glibc 2.41 | Vim Tiny, 40 filler rows |
| Ubuntu WSL x64 | Python 3.12, sh | Vim, 40 filler rows |
| Windows x64 | Python 3.13, PowerShell and cmd | Native Vim, 25 filler rows to fit the 1024 × 768 desktop |

- In an isolated native ConPTY loop with pywinpty 3.1.2 and no Qt,
  process handle counts increased by five on each cycle. Hosts opening
  many sessions could exhaust handles. A dedicated helper kept the GUI
  at a constant handle count across 12 alternating window closes and shell exits (338 in the source run and 340 in the wheel run).
  Consider reporting the minimal reproduction upstream. This does not
  block the isolated helper implementation.
- Git for Windows' MSYS Vim retained the old dimensions under ConPTY
  while native Vim resized correctly. Recommend native Vim and investigate
  the MSYS signal path separately if compatibility is required. This
  limits MSYS applications, not native Windows support.
- The Windows Qt offscreen plugin lacked fonts on the test machine.
  Use the Windows plugin there. It emitted a DPI awareness warning over SSH.
  Manual multi-monitor and high-DPI interaction remain unverified.
