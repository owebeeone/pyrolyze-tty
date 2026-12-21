# TerminalPhase2 — CODE-AXIS REVIEW

**Review object:** `pyrolyze-tty` Phase 2 at `f521306ae6f5334d789177708564544f48808755`, proposed implementation.
**Baseline:** Member `ee6de64bee7ee9b417706418c63beb291a894cb6`, workspace `e2f5f7e369fc94d47d95d95e38949e2c0977f399`.
**Date:** 2026-12-19
**Axis:** Architecture, interfaces, compatibility and first use. Independent, adversarial, read-only. No reliance on the parallel review. Filed verbatim by the lane owner.

**Verdict: NO-GO** — Three P2 findings block.

---

## 0. Evidence base

Both HEADs matched before and after inspection. Read README first, then `git diff`, numbered sources, tests and examples. Used `git show` for R1–R5, FrontendBoundary and README at `a9e76269`, design §2, plan 2A–2D and review decision at `ddcff75a`. No tests run.

## Problem, requirement provenance, and scope

The operator authorized member-local implementation of R3–R4 to replace inconsistent input handling and expose pane-specific GRIP control. Existing Ghostty encoders and optional GRIP integration suffice. Dependencies remain reference-only. No infrastructure prerequisite or scope expansion identified.

## 1. Findings

### [P2-1] Architectural root — input retirement can reuse freed native encoders

`pyrolyze_tty/input.py:22–36`, `encoding.py:42–49`, `controller.py:300–306`. Design §2 requires reentrant teardown safety. Enable `CSI >3u`, hold two arrow keys and transfer focus. Have the transport callback detach on the first release. The nested stop frees both encoders. The outer loop then passes the released key encoder to Ghostty for the second release. Guard retirement against teardown after each external send or defer freeing until retirement unwinds. Test with a release callback that detaches and an encoder spy rejecting calls after close.

### [P2-2] Architectural root — selection notifications interrupt unfinished viewport operations

`pyrolyze_tty/viewport.py:75–78,137–142,182–189`, `input.py:38–43`. Select text, then type. A `copy_available=False` callback may detach and dispose of the caller-owned terminal. `follow_input` still refreshes or scrolls through that terminal before the ownership check. Overwriting a selection during `feed` similarly reaches unconditional refresh. Defer publication until viewport work finishes or guard every continuation. Test both paths with a callback detaching and a terminal double rejecting subsequent reads.

### [P2-3] Shifted punctuation bypasses accepted mappings

`pyrolyze_tty/widget.py:28–37`, `tk_widget.py:11–16,262–269`, `encoding.py:7–18`. Bind `Chord("1", SHIFT)` to a host action on a US layout. Qt `Key_Exclam` becomes `!` and Tk `exclam` remains `exclam`. Neither matches the accepted chord. The printable character reaches the shell instead, violating R3. Normalize shifted symbols consistently while preserving committed text. Test actual Shift+1 and Shift+/ dispatch in both adapters with zero shell bytes and unchanged unmapped output.

## 2. Invariant analysis

Token identity, duplicate rejection, registration replacement and local restoration survive inspection. The GRIP example separates facts from commands. Its Copy test injects requests directly.

## 3. Risks and next action

Native cross-process lost-release verification remains open. Correct the three member-local defects and repeat the dispatch and lost-release gates before Phase 3.
