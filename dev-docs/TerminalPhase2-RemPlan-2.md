# Phase 2 continuation checks

Accept Code P2-4 and P2-5 and State P2-5 on 88980f4. The latter two
describe the same case. Reuse the existing epoch and dispatch checks
inside each adapter and the shared pointer press path. Stop on ownership
change across activation, pointer cancellation or a pending key release.
Keep the controller, mapping contract, bindings and native encoders unchanged.

In each adapter's test_reentrant_release, close the old binding while
flushing Up. Verify no request in the replacement binding until a fresh F9
and no extra shell bytes. Dispose of the terminal in a reported pointer
release and assert no local drag starts. Rerun the platform matrix.
