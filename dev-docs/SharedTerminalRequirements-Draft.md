# Shared terminal requirements review brief

**Draft gate · 2026-12-21 · dual independent Consistency and Safety reviews**

The operator asked for a movable requirements document in PyRolyze TTY development docs, then a review loop specifically looking for substantial missing requirements, informed by Chiso and tmux. This brief records the conversation's authority and limits. Review the requirements document at the same revision as this brief.

## Operator outcomes

- Build toward a new per-machine proxy using Glade as the standard transport. Existing tools are behavioral references. Do not substitute a different foundation.
- Open and discover remote terminal sessions and see what is running per machine. Keep the session alive independently of panels, windows and client restarts. Allow multiple attached views, quick switching and enough history to restore the screen.
- Humans and headless agents can read live terminal data and type concurrently. Agents can interact directly while a person watches, including through an MCP integration. A headless client can set size. Avoid competing dimensions.
- Distinguish contributors visually, potentially with subtle per-writer backgrounds. Keep attribution honest about what can be inferred from combined shell output. Prevent the additional attribution channel from exposing hidden input.
- Identify substantive gaps in these outcomes, including the user experience. Technical approaches discussed in conversation are candidates unless stated as an outcome above.

## Boundaries

Only the requirements and review records in this member's development docs are editable. No code, publication, workspace metadata, dependency changes or implementation approval. The current UI work and all other working-tree changes are excluded. Glade, Gryth, Ghostty, tmux, Chiso and MCP adapters are reference-only. No interface freeze, new protocol mandate, or requirement to match every feature in comparison tools. Workspace rules require explicit scope, supported-route evidence for dependency prerequisites, relative paths, and separate treatment of external findings.

Review the authority, problem and necessity of each proposed constraint. Mark missing behaviors that defeat an outcome separately from enhancements. Test via concrete adversarial walkthroughs. Two independent verdicts on identical bytes are required. Resolve blockers in one combined revision per round, with at most two remediation rounds. Record unresolved product choices explicitly. The gate accepts a discussion draft only.
