# Phase 2 decision

Accepted for R3 and R4 at 3e7e011a3afead7f0ce5230fe44c9362d15de7dc.
[Code](TerminalPhase2-ReviewCode-2.md) and [State](TerminalPhase2-ReviewState-2.md)
both returned GO. Proceed to independent scale controls.

The [initial code](TerminalPhase2-ReviewCode.md) and
[state](TerminalPhase2-ReviewState.md) reviews identified six distinct
issues, agreeing on viewport publication. After the [first correction](TerminalPhase2-RemPlan-1.md),
[fresh code](TerminalPhase2-ReviewCode-1.md) and [state](TerminalPhase2-ReviewState-1.md)
reviews closed those and both found a pending release could redirect input.
Code also found selection could continue after disposal. The
[second correction](TerminalPhase2-RemPlan-2.md) closed both. No known
escaped ownership defect. Revision IDs determine review order where
reviewer clocks disagree.

## Verification

All probes used synthetic input. Each row counts successful tests and
excludes platform skips. The remote Tk column repeats eight viewport
checks also included under Qt. Hosted checks run separately.

| Wheel or checkout | Qt and shared | Tk | GRIP Tk and Qt |
| --- | ---: | ---: | ---: |
| Mac direct and transactional, each | 35 | 16 | 2 |
| Windows desktop | 35 | 23 | 2 |
| Raspberry Pi X11 | 34 | 22 | 2 |
| WSL under Xvfb | 35 | 23 | 2 |

Platform exclusions cover ConPTY versus POSIX shells and Aqua tracking.
Pi lacks a second monospace family. Pi lacks a vim executable for the
mouse probe. Separate Mac Tk and Qt installs loaded without the other
frontend or GRIP. The optional GRIP wheel exercised two contexts, focus,
selection, scrolling, two Copy actions and one F2 theme switch without replay.

- Expected and observed Home and End as CSI H and CSI F, F5 as CSI 15~,
  page keys as CSI 5~ and 6~, Control Left and Shift Right as CSI 1;5D
  and CSI 1;2C at a raw POSIX reader. PowerShell received corresponding
  console keys with modifier values 4 and 2. See test_transport_input.py.
- SGR left click at row five moved Vim from row one to five on native
  Windows, Mac and WSL. A separate Pi Vim Tiny probe using vi and six lines of text verified row five and reporting off. Turning off mouse reporting stopped encoding.
  Controller checks include application cursor, protocol releases, modifier
  combinations, mode changes, Shift bypass and the registration trace.
- Before correction a held F9 produced five writes per Windows adapter
  instead of two. Repeating across native Tk and Qt processes now leaves
  only the original press and the later fresh press. WSL Xvfb initially
  exposed unmarked X11 repeat pairs. With matching timestamp handling,
  three fresh F9 presses per process yielded three requests each and no
  shell input. These are desktop probes outside the automated suite.
- Continuing limits from Phase 1 apply to Pi compositor focus and WSLg.
  Xvfb exercised actual X11 clients including Qt xcb. Native IME and
  international keyboard layouts have no exhaustive platform matrix.
- Mac native repeats also yielded two mapped actions per process and zero
  bytes. One Pi Qt Vim shrink timed out during the parallel run. An isolated
  full suite plus two additional drag runs passed on the identical wheel.
  Monitor under concurrent load. There is no established root cause.
