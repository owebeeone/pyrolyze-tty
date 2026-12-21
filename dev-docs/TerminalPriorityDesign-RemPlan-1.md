# Design remediation 1

Initial object 2e058498c3f45a05e3985dd6487947f6c35ac84e. Both axes returned
NO-GO on separate defects. All three are local design correctness gaps
under R1, R3–R5. No additional independent verifier or dependency change
is necessary in the product. One combined revision, no implementation.

| Origin | Disposition | Closure trace on revised design |
|---|---|---|
| Consistency P2-1 | Accept. Supply per-binding host IDs in the atomic configuration. | Install build on B only, misspell it on update, invoke intact binding once without shell bytes, remove ID and mapping together. |
| Safety P2-1 | Accept. Retire keyboard ownership across focus and lifecycle transitions. | Hold shortcut, switch focus, release elsewhere, return and press again. Inspect both invocation counts and zero bytes. |
| Safety P2-2 | Accept. Keep pending geometry with the surface. | Close before timeout, with and without immediate rebind, then hold bounds stationary. Verify final metrics, hits and one necessary PTY notification. |

The host configuration contract changes, so a fresh pair replaces the
original reviewers and inherits the corresponding open findings. Trace
the original sequences on paper and verify the future regression cases
are specified. Actual runtime checks belong to implementation.
