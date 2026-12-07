# Scope decisions

| Decision | Reason / consequence |
| --- | --- |
| Default to committed HEAD; explicit workspace flag | Reproducible committed comparisons and clear coverage of local changes. |
| Workspace means final disk state | Staged intermediate bytes superseded by a later edit/deletion are outside this snapshot. |
| Include fixed ignored agent/build paths | Covers commonly ignored `.claude/settings.local.json` without reading global configuration or recursively scanning caches. |
| Fixed lexical rules | Small, explainable first release; no interpreter, plugin engine, policy DSL, or automatic remediation. |
| Review ordinary command/build entry points | CMake execution and normal install hooks need review context, not automatic maliciousness claims. |
| Existing hazards visible, nonblocking | Do not invent new risk from unchanged target lines. Renames retain baseline comparison where supported. |
| Strict error and path boundaries | Unsafe paths, malformed supported config, uninspectable text, and limits are exit 2, never clean. |
| Object/index-only Git diffs | Working-tree diffs can invoke clean filters; direct bounded workspace reads avoid that execution path. |
| Standalone repositories only | Reject linked worktrees/shared objects/includes until their wider read boundaries have a reviewed design. |
| Omit excerpts and ref arguments | Reduce secret disclosure; reports show fixed reasons and relative, pattern-redacted paths. |
| Stable-checkout assumption | Path checks are not a sandbox against a concurrent hostile actor. |

The implementation is original; no code was copied from sibling repositories. There are no inherited third-party source notices. Python's standard library and an external trusted Git executable supply runtime functionality.
