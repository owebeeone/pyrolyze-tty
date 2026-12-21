# TerminalPhase2 — STATE-AXIS REVIEW

**Review object:** `pyrolyze-tty` correction `3e7e011a3afead7f0ce5230fe44c9362d15de7dc`  
**Baseline:** Member `88980f428731211d1f99a70623f5a0cfbcf41d11`, workspace `18ea480a3b6b89636efcf39702de03eec8c7195e`. Both HEADs verified unchanged at entry and exit.  
**Date:** 2026-12-21  
**Axis:** State ownership. Independent, adversarial, read-only. Filed verbatim by the lane owner.

**Verdict: GO** — No open findings.

## 0. Evidence base

Inspected `TerminalPhase2-RemPlan-2.md`, changed input paths and both `test_reentrant_release` regressions. No tests run.

## Problem, requirement provenance, and scope

R3–R4 require generation isolation. Local guards reuse existing epochs without changing dependencies or controller contracts.

## 1. Closure

| Finding | Result |
|---|---|
| State P2-5 | Closed. Flushing Up and rebinding during F9 now aborts dispatch in both adapters. Fresh F9 reaches the replacement exactly once. |

## 2. Invariant analysis

Qt propagates cancellation through `_x_repeat`. Tk checks pending and current epochs. Activation and pointer cancellation stop after ownership changes or disposal. Regression assertions cover zero extra bytes and no resumed drag. No new architectural roots identified.

## 3. Risks and next action

Pi compositor transfer remains unverified. Proceed through the phase gate.
