# SharedTerminalRequirements — SAFETY-AXIS REVIEW

**Review object:** `dev-docs/SharedTerminalRequirements.md`, discussion draft dated 2026-12-21  
**Baseline:** `pyrolyze-tty` at `9451eb442318831069b73fc3170f82b9a26de25c`, clean standalone clone  
**Date:** 2026-12-21  
**Axis:** Disclosure, authority races, degradation and recovery. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: NO-GO** — Two P2 findings block. I pre-commit to GO on a revision resolving P2-1 and P2-2 as specified.

---

## 0. Evidence base

`git rev-parse HEAD` and `git status --short` confirmed the unchanged clean tuple before and after review. Read both documents with `git show HEAD:`, requirements lines 1–107 and controlling `dev-docs/SharedTerminalRequirements-Draft.md` lines 1–19. Inspected [Chiso’s resize dispatch](https://github.com/kenotron-ms/chiso/blob/115ce52139f255c152c9527abddee66c37d76f9a/internal/sessiond/server.go#L734-L760), [tmux client flags](https://github.com/tmux/tmux/blob/edb37ccecb3bac00184030dbe1592f3360cbd35b/tmux.1#L1142-L1149) and [alternate-screen capture](https://github.com/tmux/tmux/blob/edb37ccecb3bac00184030dbe1592f3360cbd35b/tmux.1#L2950-L2955). Walkthroughs only.

## Problem, requirement provenance, and scope

The operator wants durable, discoverable sessions with concurrent human and agent participation, headless sizing and private attribution. Reconnection can obscure whether a shell was created or an old action remains authorized. Local requirements and acceptance scenarios suffice. No dependency or infrastructure prerequisite is established. Only this member’s development documents and review records are authorized. Glade, Gryth, Ghostty, Chiso, tmux and MCP adapters remain reference-only.

## 1. Findings

### [P2-1] Lost creation replies leave clients unable to identify their shell

R2, D1, D3 and D8 (25–27, 35, 55–57), A1–A2. The host creates a shell and loses the reply. Another client creates an identically labeled shell under the same account. Unique session identities alone cannot identify which operation created which shell. Retrying risks a duplicate or attaching to the wrong process. D8 covers input only. Require host and client to reconcile an uncertain create with its original result or report unresolved uncertainty without automatic recreation or guessed attachment. Repeat this race with reordered replies and verify no duplicate or misdirected input.

### [P2-2] Regrant can resurrect delayed input

D4, D8, D11 and A7 (37–39, 55–57, 69, 95). Delay a writer’s first delivery in transit, revoke writing while retaining viewing, then regrant writing on that attachment after the shell changes prompts. The request was never queued at the host. A current-rights check passes and deduplication has no earlier submission. The old command can execute under the new grant. Extend the host’s stale-resize fencing principle to actions issued under withdrawn authority. Repeat across regrant and verify old input is rejected while fresh input succeeds.

## 2. Invariant analysis

D11 resists competing resizes while allowing authorized automation excluded by Chiso. D5–D7 address tmux-style paused output, alternate-screen restoration, duplicate replies and incompatible peers. D10 prohibits per-key attribution traces even when content is withheld.

## 3. Risks and next action

Snapshot fidelity and transport feasibility remain unproven. Amend the two recovery cases and rerun their walkthroughs together.
