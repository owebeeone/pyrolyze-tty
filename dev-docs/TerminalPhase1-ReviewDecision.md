# Phase 1 decision

Status: **accepted at 2287876714a3fb30f25ae014535287e49ae06e74 after
[Code](TerminalPhase1-ReviewCode-1.md) and [State](TerminalPhase1-ReviewState-1.md)
reported GO for R1–R2 only.**

Initial [Code](TerminalPhase1-ReviewCode.md) and [State](TerminalPhase1-ReviewState.md)
reviews at 258088d8181add1bbc790630e0efac6165068052 converged on three
defects. State found one more. One [combined correction](TerminalPhase1-RemPlan-1.md)
addressed all four. Fresh reviewers retraced the original cases. No
additional findings in that round.

## Evidence

- Mac Qt offscreen and shared tests 22 passed, Windows-only case skipped.
  Tk 13 passed. Repeated in both PyRolyze runtime modes.
- Windows desktop and WSL each passed 22 Qt/shared and 20 Tk/shared.
  Pi passed 22 Qt/shared and 19 Tk/shared. These counts repeat the eight
  shared tests per backend. Platform exclusions cover Windows or POSIX
  shells and Aqua tracking. Pi also lacked a second monospace family.
- Native Mac cross-process probe using separate Tk and Qt hosts reproduced
  keyboard leakage before the fix. After correction each became foreground,
  posted one popup, consumed arrows and Escape, received subsequent typing
  and took focus on drag. Enter delivered a synthetic three-byte Paste once.
  The held-corner test refreshed during the drag. Windows desktop probes
  confirmed both directions with real focus, Escape and typing after drag.
- Cross-process evidence applies to Mac and Windows. Pi XTest could move the
  pointer but did not reliably change compositor focus. WSL used isolated
  Xvfb. Do not infer compositor-level parity there or exhaustive native gesture
  coverage from the automated tests. Preserve these limits in subsequent gates.

No known escaped blocker. Proceed to the pane controller and input phase.
