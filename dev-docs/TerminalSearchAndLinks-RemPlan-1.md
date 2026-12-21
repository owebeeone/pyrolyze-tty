# Search and links · remediation 1

Baseline `50b0375c5e72124f387ef76182ba668fd1e01b5e`. Both reviews returned
NO-GO. The two P2s are distinct. One combined documentation patch addresses
them. The owner accepts both findings under R4, R8 and Q3. No expansion of
repository scope or dependency changes.

| Finding | Disposition | Required closure trace |
|---|---|---|
| Consistency P2-1 | Separate a menu's single-use token from the short-lived event reply. Submit a new command after the callback. | Open after return succeeds once, replay fails, dismissal or rebinding before choice produces no action. Check synchronous replies stay unchanged. |
| Safety P2-1 | Bound worker output and activated capture bytes independently of execution time. | Trace 100 overlapping captures on a 60 KiB line. No expanded transport, oversized activation rejected with diagnostic, input and next safe match still work. |

Recheck the shared choice contract with fresh reviewers. Also cover writes
while a grid is absent in the move test. This is a design review. The
regression cases are specified for future implementation.
