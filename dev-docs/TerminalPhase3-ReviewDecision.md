# Phase 3 decision

Accepted for R5 at 2e86776a84d989c07dc5445d3fbd7a738fe0cad2.
[Code](TerminalPhase3-ReviewCode-1.md) and [State](TerminalPhase3-ReviewState-1.md)
both returned GO after one [combined correction](TerminalPhase3-RemPlan-1.md).

The [first code review](TerminalPhase3-ReviewCode.md) found misleading
success on failed geometry updates and hidden shortcut overrides. The
[first state review](TerminalPhase3-ReviewState.md) identified a distinct
ordering defect when the host requested another resize before writing
the original dimensions. Fresh reviewers closed all three findings.
No known escaped defect. Host callbacks that continually change the target
stop after 16 attempts with the same visible error as a failed resize.

## Final verification

Counts show passing tests. The two remote columns share eight viewport
tests. Two additional GRIP tests per platform exercise the Tk and Qt hosts.

| Platform | Qt and shared | Tk | Unique suite passes | GRIP |
| --- | ---: | ---: | ---: | ---: |
| Mac direct and transactional, each | 42 | 19 | 61 | 2 |
| Native Windows desktop | 42 | 26 | 60 | 2 |
| Pi Linux | 41 | 25 | 58 | 2 |
| WSL | 42 | 26 | 60 | 2 |

- Both backends passed live shell dimension checks, menu and mapped
  zoom, cursor and selection checks, handoff, scrolling and Vim redraw.
  The two-pane GRIP examples followed independent base changes, retained
  overrides and returned to the latest host values on reset.
- Outside the checkout, the Tk-only and Qt-only Mac wheel installations
  launched and exited with synthetic shells. A separate live shell probe
  closed a binding during a pending drag, then repeated with immediate
  rebind at layout 125% and font 13. Each step issued one resize. The
  shell reported the same grid as Ghostty, Tk 87×19 then 74×17 and
  Qt 95×19 then 80×17. Both children stayed alive.
- Qt passed geometry, hit, resize failure and live menu tests at 2×
  pixel density. During an Aqua Tk held-corner probe the 30 ms pause
  started two redraws about 31 and 32 ms after movement, before release.
- The Windows desktop delivered increase and decrease. Neither toolkit
  received Ctrl+Shift+0. Reset from the menu and an explicit Ctrl+Shift+F8
  worked in both. Mac delivered Command with equals, minus and zero.
- Resize failures reported by synchronous callbacks show a warning and
  suspend input. Recovery and obsolete failures are covered. The existing
  Windows helper has no asynchronous success acknowledgement. No PTY
  protocol change was made. Only Qt adapter callback wiring changed.
- Platform exclusions remain native ConPTY versus POSIX shell and
  Aqua-only tests. Pi also lacks a second family and the vim command.
  See the [Phase 2 decision](TerminalPhase2-ReviewDecision.md) for the
  separate Pi vi check and platform-specific focus limitations. WSL used
  an isolated display. No broader desktop or compositor claim.
