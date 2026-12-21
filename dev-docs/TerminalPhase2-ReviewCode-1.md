# TerminalPhase2 — CODE-AXIS REVIEW

**Review object:** Proposed correction `88980f428731211d1f99a70623f5a0cfbcf41d11`  
**Baseline:** Member `f521306ae6f5334d789177708564544f48808755`, workspace `0c1f35c063b9f2a99fabad3a5dd689ddfbc86d3a`  
**Date:** 2026-12-19  
**Axis:** Interfaces and ownership. Independent, adversarial, read-only. No reliance on the parallel review. Filed verbatim by the lane owner.

**Verdict: NO-GO** — Two new P2 findings block.

## 0. Evidence base

Verified both HEADs twice. Read README first, correction diff, adapter tests, original Code review and remediation plan. Checked R1–R5, FrontendBoundary and README at `a9e76269`, design §2, plan 2A–2D and decision at `ddcff75a` via `git show`. No tests run.

## Problem, requirement provenance, and scope

The operator authorized member-local R3–R4 mapping and pane control. Design §2 requires ownership checks after callbacks. Both remedies fit existing adapters. Dependencies remain reference-only.

## 1. Findings

### [P2-4] NEW architectural root — cancellation falls through to local selection

`input.py:113–117`, `widget.py:261–274`, `tk_widget.py:180–183`. Hold reported right, then press left. Detach and close the terminal in the synthetic right-release callback. `pointer_press` returns false, so Qt reads disposed geometry and Tk enters `select_at` on the closed terminal. Distinguish cancellation from local handling. Test both adapters with disposal on release and reject subsequent reads.

### [P2-5] NEW architectural root — deferred release can redirect the next press

`widget.py:364–377,415–420`, `tk_widget.py:264–286`. Enable `CSI >3u` on X11. Release Up then immediately press F9 within 5 ms. Flushing Up calls the transport, which can close A’s handle and bind B. F9 then invokes B’s mapping. Recheck epoch and owner after flushing. Test both adapters with synchronous rebinding and expect zero B requests or shell fallback.

## 2. Invariant analysis

| Prior | Closure |
|---|---|
| P2-1 | Closed. First-release detach stops second encoding. |
| P2-2 | Closed. Typing and overwrite finish before Copy callbacks. |
| P2-3 | Closed. Both adapters normalize Shift+1 and Shift+/, retaining unmapped text. |

## 3. Risks and next action

Pi compositor transfer remains unverified. Correct both continuations and repeat focused ownership tests.
