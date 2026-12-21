# TerminalPhase2 — CODE-AXIS REVIEW

**Review object:** `pyrolyze-tty` correction `3e7e011a3afead7f0ce5230fe44c9362d15de7dc`  
**Baseline:** Member `88980f428731211d1f99a70623f5a0cfbcf41d11`, workspace `18ea480a3b6b89636efcf39702de03eec8c7195e`  
**Date:** 2026-12-19  
**Axis:** Independent, adversarial, read-only code review.

**Verdict: GO** — Both outstanding findings closed.

## 0. Evidence base

Verified both HEADs before and after inspection. Read `TerminalPhase2-RemPlan-2.md`, correction diff, both `test_reentrant_release` cases and adjacent ownership checks. No tests run.

## Problem, requirement provenance, and scope

Operator-authorized R3–R4 and design §2 require callback-safe input ownership. Member-local guards reuse existing epochs. Dependencies remain reference-only.

## 2. Invariant analysis

| Finding | Closure |
|---|---|
| P2-4 | Closed. Right-release disposal consumes the incoming left press before geometry access or selection (`input.py:113–120`). |
| P2-5 | Closed. Rebinding during Up release increments the epoch. Qt returns before F9 dispatch (`widget.py:375–378,422–424`), Tk breaks (`tk_widget.py:254–260,282–283`). |

Both regression cases check disposal, zero redirected requests, no extra bytes and successful fresh F9 dispatch. Activation guards also stop stale continuations. No new architectural roots identified.

## 3. Risks and next action

Retain platform verification evidence. Pi compositor transfer remains unverified.
