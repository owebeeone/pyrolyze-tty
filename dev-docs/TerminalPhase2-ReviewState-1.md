# TerminalPhase2 — STATE-AXIS REVIEW

**Review object:** `pyrolyze-tty` phase 2 correction `88980f428731211d1f99a70623f5a0cfbcf41d11`, committed.
**Baseline:** Member `f521306ae6f5334d789177708564544f48808755`, workspace `0c1f35c063b9f2a99fabad3a5dd689ddfbc86d3a`. Both HEADs verified unchanged at entry and exit.
**Date:** 2026-12-21
**Axis:** Ownership, teardown and recovery. Independent, adversarial, read-only. No reliance on the parallel review. Filed verbatim by the lane owner.

**Verdict: NO-GO** — One new P2 blocks. I pre-commit to GO on resolving P2-5 as specified.

## 0. Evidence base

Inspected `git diff`, numbered sources, ownership tests in `test_controller.py`, `test_shell.py`, `test_tk.py`, prior State report and remediation plan. Checked R1–R5 and frontend contracts at `a9e76269`, design §2 and plan 2A–2D at `ddcff75a`. No tests run.

## Problem, requirement provenance, and scope

Operator-authorized R3–R4 require pane-local input and callbacks. Both adapters can enforce ownership locally. Dependencies remain reference-only.

## 1. Findings

### [P2-5] NEW architectural root — flushing a pending release can redirect the incoming press

`widget.py:358–377,397–420`, `tk_widget.py:248–286`, `input.py:53–68`. Enable protocol releases with `CSI > 3 u`. Release Up, then press F9 within five milliseconds on X11. Flushing Up synchronously invokes the transport callback. Have it close B’s handle and bind C with F9 mapped to a host action. Both adapters resume and dispatch B’s F9 to C, violating design §2 generation isolation. Capture the epoch before flushing and abort continuation if retired. Regression-test both adapters for zero C requests or bytes until a fresh press.

## 2. Invariant analysis

| Prior finding | Retraced outcome |
|---|---|
| P2-1 | Closed. Focus changes invalidate Paste before reply and during retrieval. |
| P2-2 | Closed. Typing and overwrite finish viewport mutation before disposal callbacks. |
| P2-3 | Closed. Unrelated button and wheel releases preserve right drag. |
| P2-4 | Closed for reported probes. Native repeat metadata and timestamp pairing suppress orphan actions. |

## 3. Risks and next action

Pi compositor transfer remains unverified. Correct P2-5 before phase 3.
