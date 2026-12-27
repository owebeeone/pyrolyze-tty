# Shared terminal requirements revision 1

Baseline `9451eb442318831069b73fc3170f82b9a26de25c`. Both reviews found ways to deliver input outside the writer's intent. The failure points differ, so every finding has its own check. Accept all three P2 findings. Apply one documentation patch within the existing brief. No dependency changes or protocol choices.

| Finding | Disposition | Closure walkthrough |
|---|---|---|
| Consistency P2-1 | Bind input at initiation in D2 | A10 checks delayed paste across hosts |
| Safety P2-1 | Reconcile uncertain creation in D1 | A11 checks reordered results for duplicate names |
| Safety P2-2 | Reject actions under withdrawn authority in D4 | A12 checks delayed first delivery after regrant |

Include two incidental coverage improvements. Consistency P3-1 splits A3 into independent CSI and UTF-8 runs. Consistency P3-2 adds A13 for MCP replay of overwritten output. Recheck the revised draft with both original reviewers.
