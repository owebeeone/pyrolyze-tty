# Shared terminals across machines

**Requirements draft · 2026-12-21 · for product and technical review**

A person opens a shell on a build machine, starts a long job, and closes the laptop. An agent continues watching the job. Later the person opens another desktop, finds the same shell, sees the current screen and recent output, and types alongside the agent. Closing either view leaves the other running.

**Decision.** Use a new host-side terminal service over Glade. The service owns each session. A Gryth pane, a standalone window and a headless client are peers viewing that session. Each may have different permissions and display dimensions.

## 1. Reading this document

**R** records requested outcomes. **D** identifies derived behavior needed to make the outcomes coherent, subject to review. **P** denotes an option or proposed default. **Q** marks a decision still open. Tests below are acceptance scenarios for future work. No implementation, wire format, dependency change or public API is approved here.

| Term | Meaning |
|---|---|
| Host | An authorized machine running the proxy. Its stable identity distinguishes machines with the same label. |
| Session | One live terminal, its foreground programs, emulation state and recent history. A new shell is a new session even if a name is reused. |
| Attachment | One connection to a session. A person or agent can hold several. A view can detach without terminating the session. |
| Writer | An authenticated principal with permission to submit input through a particular attachment. |
| Size controller | The one attachment currently allowed to change the terminal's columns and rows. It can be headless. |

## 2. Finding and using a session

**R1 — Host and session directory.** A person or agent can enumerate permitted hosts, list permitted sessions by host, and inspect a session before attaching. Distinguish an empty list from an unreachable host, a stale answer and a denied request. Show stable identity, friendly label, state, last confirmed activity, dimensions, effective actions and permitted participant information. Indicate the foreground program or task when reliably available and allowed. Explicitly show unknown or stale information. An idle screen alone says nothing about process health.

**R2 — Independent lifetime.** Create on a selected host, attach, open another view, switch, detach, reattach, and explicitly end a session. Creating from a headless client works without any UI. Detaching the last viewer, docking a pane, losing a connection, or restarting the client leaves the session running. Closing a pane detaches only that pane. A shell that exits ends its session and reports its final status when known. Other sessions and their windows stay open.

**D1 — Honest recovery.** Unreachable is a client observation. Only the host confirms exit or loss. After host or service restart, revalidate session identity and continuity. Show loss or uncertain state when continuity cannot be established. Never silently replace the old shell or redirect an old attachment to a reused name. Surviving client restarts is required. Surviving machine reboot or migrating a live process is outside the current promise.

If a create reply is lost, the client and host must reconcile the original request with its result under current permissions or explicitly report an unresolved outcome. A retry cannot create a second shell. Never guess from a label or automatically create a replacement.

**D2 — Human workflow.** The directory permits selecting host and session, choosing a new or existing pane, and opening a duplicate view. Each view shows the target host, session, connection state, write permission and current size controller outside application-controlled text. Show when scrolled back and offer return to live output. Detach is the ordinary close operation. Ending the shared session is a separate, clearly destructive action that identifies the target and affected participants and requires deliberate confirmation. Headless management uses an explicit targeted operation. On termination, deliver final output before final status or mark a gap.

Bind pending input to the host, session incarnation, attachment and write grant at initiation. If switching panes or reconnecting invalidates the action, visibly cancel it. A delayed callback must never choose its target from the new focus.

## 3. Transport, headless clients and access

**R3 — Glade transport.** Reach the proxy through Glade using its peer connectivity. Multiple sessions can coexist without requiring one SSH login per pane. A blocked session or recovering viewer must not stall unrelated sessions. Headless clients can discover, create, attach, read streams, inspect screen state, send input, request dimensions, detach and manage sessions within granted rights. Terminal activity continues with zero clients.

**D3 — Equivalent agency.** An MCP adapter must make these operations accessible to authorized agents. It may use queryable stream cursors or subscriptions. Direct clients must have a continuous ordered output path. Periodic screenshots alone cannot represent the stream. An agent can recover missed data within the retention limit, distinguish an idle poll from exit or a gap, and discover the effective limits and available operations. Preserve the distinction between an actual process exit and a guessed command completion. Terminal output is untrusted data, never authorization for further actions.

**D4 — Authorization.** The host verifies the principal and delegated agent identity. Glade connectivity alone grants no shell rights. Evaluate discovery, creation under an allowed OS account, viewing live state, reading retained history, writing, controlling size, ending a session and changing access separately. Deny ungranted operations, including on resume. A viewer with live access can see the current screen, which may contain earlier output. History permission governs additional retained information. Restrict metadata and participant identity as well as content. An unauthorized principal cannot use discovery or error differences to enumerate hidden sessions.

A host-authorized administrator can grant, inspect and revoke access. Once revocation takes effect, reject newly unauthorized work, invalidate affected queued actions and stop disclosing affected data, including to existing attachments. Drop stale grants and recheck pending output before delivery. Release revoked control roles. The host must reject actions issued under withdrawn authority even on first arrival after a regrant to the same attachment. Clients must not silently relabel old actions with fresh authority. Clearly report previously delivered or already executed effects that cannot be recalled. Inputs can execute with the shell's full privileges. A write grant cannot enforce a command allowlist inside an unrestricted shell.

## 4. Live state, history and reconnect

**R4 — A useful screen immediately.** An authorized attachment receives the current terminal screen and, when permitted, bounded prior scrollback. Preserve cursor, cell content and styles, geometry, keyboard modes, active normal or alternate screen and the state needed to interpret subsequent output. Rejoining a full-screen editor must not require a keypress or manual redraw. Leaving the alternate screen must restore the correct primary screen.

**D5 — Consistent handoff.** The host maintains enough terminal state while detached. A snapshot identifies the session incarnation and an exact output and geometry boundary. Subsequent events continue strictly after that boundary in their effective order. Preserve partially received UTF-8 and escape sequences. A resize occurring during attach cannot be lost or applied twice. A new attachment may require a fresh snapshot when a cursor expires, state is incompatible or a gap occurs. Report any irretrievable range explicitly. A current screen is not a substitute for missed stream bytes.

**D6 — One terminal response.** Only the host-side session answers terminal queries, including while detached. Rendering, replay, attaching another viewer or inspecting a snapshot must not generate additional device replies or repeat clipboard, notification or other local side effects. Require explicit local permission for live external actions. A replay cannot grant it.

**D7 — Bounded resources.** Bound retained history, pending input, buffered output, attachment counts and live sessions per host. Expose effective limits, truncation and exhausted capacity. Recover a slow consumer independently via catch-up, resnapshot or explicit disconnect. Report stalled or rejected writes. Never silently discard accepted data. If control state is too old to trust, stop issuing mutations until resynchronized. Negotiate compatible features before attach and reject unsupported semantics explicitly. Silent downgrade of access, attribution or ordering is unsafe.

## 5. Multiple writers and attribution

**R5 — Concurrent writers.** An authorized person can send input while one or more headless agents do the same. Typing, pastes, control keys and application key sequences are supported. A human watching is not required. Switching pane focus does not automatically transfer any privilege.

**D8 — Ordering and outcomes.** The proxy orders submissions per session, preserves each writer's order and keeps the bytes of each accepted block contiguous even across partial writes. Publish the effective maximum block size. Reject an oversized block before writing any part. Include host-generated replies in input serialization. Two separate submissions can still edit the same command line. A block provides no shell-level isolation.

Expose whether a submission was refused, queued, fully written, partially written, or has an unknown outcome. A write acknowledgement says nothing about command success. On lost acknowledgement, do not retype automatically. Correlate retries to the original principal, session incarnation and submission identity, suppress repeats within the advertised retry window and reject ambiguous stale retries. Never complete an interrupted block by silently directing its remainder to a different target.

**R6 — Recognizable authorship.** Show who is supplying input directly in the terminal view. Distinguish humans, agents and service responses. Use a consistent accessible name or badge plus a visual cue such as color. Two attachments of one writer can be distinguished where needed. Agents receive the same permitted attribution in machine-readable form. The proxy assigns identity and ordering. Terminal escape sequences, display names and self-declared labels cannot impersonate trusted indicators.

**D9 — Honest highlighting.** Associate attribution with accepted input, delivery outcome and session order. Separate it from terminal output. Show subtle background tint for a reliably attributed echo when possible. If ownership is uncertain, use a writer indicator outside the cell grid. Erase invalid overlays on overwrite, reflow, scroll, alternate-screen changes and replay. Never attribute arbitrary command output to the last writer. Labels must remain readable without color, and a concurrent writer must not erase evidence of the other participant's activity.

**D10 — Privacy.** Attribution must never copy raw input, hidden characters, key counts, password length or per-key timestamps into metadata, logs, history, diagnostics or MCP responses. Where sensitivity is unknown, do not infer echoed content. Coarsen or suppress activity events that could disclose individual keystrokes. Avoid retaining raw input for deduplication. Distinguish participant presence from input details. Ordinary visible output can contain secrets. Apply history controls to it and make this limitation clear before sharing. Never claim that all sensitive programs can be detected from terminal echo flags.

## 6. One terminal size, many views

**R7 — Independent size authority.** The session has one authoritative size in whole columns and rows. A headless creator can supply it. A permitted agent can later acquire size authority and resize without a visible window. Multiple writers can keep typing regardless of who controls size. Changing focus, attaching, typing and local window resizing by a non-controller cannot silently change the shared dimensions.

**D11 — Transfer and failure.** Advertise the current controller or unowned state, effective dimensions and limits. Permit eligible clients to claim unowned control, request transfer, grant or decline a pending request, and release control. Serialize competing claims at the host. Only one wins. Require a current grant for each change and fence stale requests after transfer, revocation or disconnection. Detect lost controllers within a published bound. Preserve the last size while unowned. Reconnecting requires a new claim. Reject invalid sizes. Report the actual applied size to every client. If the process and terminal model diverge, signal degraded state and resynchronize before claiming success.

**D12 — View behavior.** A controller can fit the session to its pane or choose fixed dimensions. A smaller independent view can pan to every cell and follow the cursor. A larger view marks unused space. Preserve line boundaries, avoid independent reflow of full-screen applications and show both shared and local sizes when they differ. Coalesce resize drags and apply the last valid size. A passive viewer must not induce resize oscillation.

## 7. Lessons from existing tools

These are comparison points for decision-making, not dependencies or claims of feature parity.

| Evidence | Lesson applied here |
|---|---|
| [Chiso session daemon](https://github.com/kenotron-ms/chiso/blob/115ce52139f255c152c9527abddee66c37d76f9a/internal/sessiond/server.go#L734-L760) and [resize rationale](https://github.com/kenotron-ms/chiso/blob/115ce52139f255c152c9527abddee66c37d76f9a/docs/designs/2026-07-31-multi-client-resize-focus-authority-design.md) | One authority avoids competing resizes. Chiso excludes automation from taking control. Here an authorized headless participant must be eligible. Cursor restoration matters as well as cell contents. |
| [tmux manual](https://github.com/tmux/tmux/blob/edb37ccecb3bac00184030dbe1592f3360cbd35b/tmux.1) and [tmux MCP adapter](https://github.com/bnomei/tmux-mcp/tree/c4762ea36b1a288a95ba5cc125154fae65a60ad5) | Separate sessions from clients. Study read-only attachment, clients ignored for sizing, control mode output, pause and recovery, pane capture and explicit targeting. MCP control of an existing pane differs from a continuous byte subscription. |
| PyRolyze TTY local demo (`pyrolyze_tty/app.py` and `pyrolyze_tty/widget.py`) | Keep program lifetime and terminal replies outside individual views. A local view's exit policy cannot close the entire shared desktop. |

**Feasibility boundary.** Glade's Iroh carrier opens bidirectional links. That fact alone does not establish an application channel, appropriate flow control, identity mapping or a persistent session API. First test two independent streams, revocation and reconnect through the supported Glade path. Measure snapshot fidelity with a split escape sequence, an alternate buffer and a saved cursor. Record gaps separately before proposing dependency changes.

## 8. Acceptance scenarios

| ID | Exercise | Observable pass condition |
|---|---|---|
| A1 · R1–R3 | Create same-named shells on two hosts. Duplicate a pane, move it between windows, close the desktop and reopen it. | Authorized inventory identifies the original live processes. A stale or offline host differs from an empty one. A sibling session is unaffected. |
| A2 · R2, D1–D2 | Disconnect every client, let a job finish, then reconnect. Repeat with shell exit, a lost proxy and a new session reusing the name. | Output or an explicit history gap is available. Final status, lost continuity and a new identity remain distinguishable. No implicit replacement or replayed command. |
| A3 · R4, D5–D6 | Snapshot Vim during resize in two runs. Cut once inside CSI parameters and separately inside a multibyte UTF-8 character. Query cursor position with zero, one and three viewers. | Compare against an uninterrupted reference, including saved cursor, styles, filler rows and the restored primary screen. Exactly one reply per query and no replayed local effects. |
| A4 · R5, D8 | Two agents and a human alternate multi-byte blocks, a paste and Ctrl-C. Interrupt a write and lose an acknowledgement. | Each delivered block is contiguous, order agrees across permitted clients, and ambiguity is explicit. Retry never duplicates an effect. |
| A5 · R6, D9–D10 | Type identical strings from different clients, then redraw in Vim, enter a hidden password, and inspect UI, agent replies and logs. | Reliable identity badges survive color collisions. No guessed cell ownership, forged badge, hidden text, length or per-key trace. |
| A6 · R7, D11–D12 | A headless controller sets size. Two viewers resize independently. Race a transfer, an old delayed resize and a partition. | One accepted geometry, stale update refused, every cell accessible. After controller loss the size remains stable and a new authorized claimant can take over. |
| A7 · D3–D4 | Revoke one agent during catch-up with pending input, then reuse its old credentials and resume cursor. | No unauthorized disclosure or further writes after revocation. Other clients continue. A read-only client cannot write, resize or end a session without separate grants. |
| A8 · D5–D7 | Hold one viewer offline past retention while another follows live output. Flood a separate terminal. | Live clients continue. The slow client receives a specific gap and a consistent replacement screen. No unbounded queue or silent omission. |
| A9 · D2–D4 | An agent alone creates a session, then a person joins. Attempt detach and explicit termination from each. | Both see the same target and permitted actions. Only authorized end requests terminate the session. A closed panel never acts as termination. |
| A10 · D2, D8 | Start a delayed paste in A, switch to a same-named session B on another host, then finish the clipboard callback. | Only the original valid attachment receives the paste or the user sees cancellation. B receives nothing. |
| A11 · D1, D3 | Two clients under one account create same-named shells on one host. Lose the first reply, retry and reorder late replies. | Each client resolves its own result or sees explicit uncertainty. No third shell, guessed attachment or misdirected input. |
| A12 · D4, D8 | Delay first delivery of input, revoke writing while preserving viewing, change prompts, then restore writing on the same attachment. Deliver old and new input. | Host refuses the old action. Fresh input succeeds. Viewing continues. |
| A13 · D3, D5 | Pause an authorized MCP reader. Emit text and overwrite it before the next poll. Resume within retention from the prior cursor. | The adapter returns both versions in stream order even though the current screen contains only the second. |

## 9. Product decisions still open

| Question | Proposed starting point for discussion |
|---|---|
| Q1. What survives host restart or shell exit? | Preserve disconnected live sessions. Offer a short, policy-limited record of exit and history. Do not promise recovery of a dead OS process. |
| Q2. Who can share, transfer or revoke access? | Start private to the creator. Require explicit grants and a host-level recovery path. Decide whether grants expire and how participants are notified. |
| Q3. Should exclusive typing be available? | Keep concurrent typing as the normal shared mode. Consider an optional visible, time-limited exclusive grant with release and recovery. |
| Q4. How much history and what size limits? | Select bounded host defaults after measuring large builds, slow links and memory pressure. Publish effective limits and truncation before clients depend on them. |
| Q5. How should the service be packaged? | Decide after a Glade feasibility test. This document's temporary home does not dictate process, repository, storage engine, toolkit or wire encoding. |
