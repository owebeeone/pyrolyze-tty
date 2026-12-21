# Phase 1 · remediation 1

Review of 258088d8181add1bbc790630e0efac6165068052 identified four local
defects. Both reviewers independently identified the first three. Treat
the drag defect at the higher severity. Apply one member patch.

| IDs | Accepted correction | Regression |
|---|---|---|
| Code P2-1, State P2-1 | Own context activation in the Tk widget. Delegate popup presentation. | Right-click B from A with and without a menu. Preserve selection and type only in B. |
| Code P2-2, State P2-2 | Suppress only Qt context events already replaced. | Test subclass, native actions and single custom popup. |
| Code P3-1, State P2-3 | End active drag on Select All. | Move while holding after ordinary or word drag. Selection remains whole until a fresh drag. |
| State P2-4 | Gate Tk keyboard bindings during modal interaction and teardown. | Paste, paging and selection shortcuts must not dispatch during a menu, confirmation or after detach. |

R1 and R2 already require these behaviors. No external prerequisites.
Recheck on fresh axes because gesture ownership moves into the bare adapter.
