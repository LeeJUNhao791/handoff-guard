# handoff-guard

[English](README.md) · [简体中文](README.zh-CN.md)

[![CI](https://github.com/LeeJUNhao791/handoff-guard/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/LeeJUNhao791/handoff-guard/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/LeeJUNhao791/handoff-guard?include_prereleases)](https://github.com/LeeJUNhao791/handoff-guard/releases)
[![MIT License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**A small static CLI for reviewing new host execution handoffs in Git changes.**

![15-second edited transcript of actual clean, violation and invalid CLI checks](docs/assets/terminal-demo.gif)

[Actual command timings, synthetic inputs and complete result summaries](docs/demo.md).
This is a 15-second edited transcript, not a real-time screen recording. The
synthetic payload files are inspected as text and are never executed.

Version `0.1.0a2` is an alpha preview. Python 3.11+ and a trusted Git installation are required. The runtime uses only the Python standard library. Historical [hosted CI for the original alpha implementation](https://github.com/LeeJUNhao791/handoff-guard/actions/runs/47843251164) passed all six Linux/Windows and Python 3.11/3.12/3.13 jobs, including installation and the 27-test suite.

Before running a repository's build, install hooks, or project agent configuration, inspect recognizable new handoff risks:

```sh
python -m pip install .
python -m handoff_guard check /path/to/repo --base main
python -m handoff_guard check /path/to/repo --base main --head feature
python -m handoff_guard check /path/to/repo --base HEAD --workspace
python -m handoff_guard check /path/to/repo --base main --format markdown --output /outside/repo/review.md
```

Installing this package is a separate trusted action; the scanner never installs or executes the target repository. For development, set `PYTHONPATH=src` and run `python -B -m unittest discover -s tests -v`.

## What a result means

| Exit | Status | Meaning |
| --- | --- | --- |
| 0 | `clean` | Inspection completed; no **added blocking** finding matched. Review information or existing hazards may still be present. |
| 1 | `violation` | Inspection completed; at least one blocking rule matched an added target line. |
| 2 | `invalid` | Invalid/unsupported input, exceeded bounds, or inability to inspect. This is not a pass. |

Default output is deterministic JSON. Each finding has `rule_id`, repository-relative `path`, target `line` (1-based), `severity`, `origin`, and a fixed `reason`. No source excerpts, credential values, absolute repository paths, raw Git errors, or supplied ref arguments are emitted. Recognizable provider tokens in paths are redacted too. Markdown escapes path markup. `--output` also writes the report to a **new** file outside the target repository; it refuses overwrites and writes inside the target. JSON still goes to stdout unless Markdown was selected.

```json
{
  "rule_id": "HG001",
  "path": "install.sh",
  "line": 2,
  "severity": "block",
  "origin": "added",
  "reason": "A download command is piped to a shell or expression evaluator."
}
```

`origin: existing` means the target line was retained from the base, including recognized renames. Existing hazards are visible and do not by themselves cause exit 1. Removed hazards are absent from target findings. A copied risky line counts as added. These are textual comparisons, not claims about author intent or runtime reachability.

## Rules

| ID | Level | Recognizable surface |
| --- | --- | --- |
| HG001 | block | Same-line `curl`/`wget`/PowerShell download command piped to a shell or expression evaluator. |
| HG002 | review | Python/JavaScript execution calls and CMake `execute_process`/custom command/target declarations. Ordinary build execution is not automatically a violation. |
| HG003 | block | Broad permission literals in supported project agent configuration: `Bash(*)`, unrestricted `Bash`, `Edit(*)`, `bypassPermissions`, `danger-full-access`, or TOML `approval_policy = "never"`. |
| HG004 | review | npm lifecycle hook declarations or a Python `build-backend` declaration. |
| HG005 | block | Provider-shaped tokens or sufficiently long literal credential assignments in configuration. Values are omitted. This is a limited heuristic, not a complete secret detector. |
| HG006 | block | Same-line download followed by `&&`/`;` and a shell/interpreter or relative executable invocation. |

Rules operate on text, including comments and documentation examples. A match requests review; it does not establish maliciousness. The six fixed rules have no configuration/plugin/automatic remediation mechanism. Multi-line flows, aliases, encoded commands, indirect downloads, platform-specific semantics, and many credential types can be missed. Short credentials and placeholder-like values may be missed. HG003 recognizes a narrow set of literals, not the full semantics of each agent's evolving policy format.

## Committed and workspace modes

- Default: compare resolved `--base REF` with committed `HEAD`. `--head REF` selects another committed target. Uncommitted data is excluded.
- `--workspace`: compare base with final working files for index-tracked paths plus untracked paths listed by Git's standard ignore rules. This includes staged files still present on disk, unstaged edits, and untracked files. A staged version subsequently changed or deleted is **superseded by the final disk state**, not scanned as a separate snapshot.
- Supported project agent files: `.claude/settings.json`, `.claude/settings.local.json`, `.codex/config.toml`, `.cursor/mcp.json`, `.vscode/mcp.json`, `.mcp.json`, `.gemini/settings.json`. JSON/TOML syntax must be valid and JSON roots must be objects; duplicate JSON keys are rejected. Full vendor schema validation is not provided.
- In workspace mode, those exact agent files are included **even if ignored**, as are root `package.json`, `pyproject.toml`, `setup.py`, `setup.cfg`, `CMakeLists.txt`, `Makefile`, `GNUmakefile`, `justfile`, `Taskfile.yml`, `.env`, `.npmrc`, and `.pypirc` when present.
- Other ignored files and generic `.venv`, `node_modules`, caches, and histories excluded by repository ignore rules are not recursively scanned. No home-directory agent configuration, credentials, or conversation history is read. Tracked files are always in scope, even in a normally ignored directory.
- Committed and staged renames use Git's 50% similarity mapping. Unstaged moves with identical text and one unambiguous removed source are recognized. Edited unstaged/untracked moves without index rename metadata are treated as new files.

The JSON `coverage` object records text-file count, binary exclusions across inspected snapshots, and the general exclusion policy. A clean result is meaningful only for this documented coverage.

## Boundaries and safety

Only standalone, non-bare repository roots are supported. Linked worktrees, submodules, symlinks, Windows junctions/reparse points, alternate/shared object stores, Git configuration includes, partial clones, index conflicts, and unsupported text encodings produce exit 2 when encountered in scope. Arbitrary non-UTF-8 Git path bytes are unsupported. Names with spaces, tabs, newlines, Unicode, and ordinary binary assets are supported subject to path safety checks; paths containing backslashes, colons, or traversal components are rejected for portable safety.

Git subprocesses use resolved commit IDs, explicit repository paths, no inherited `GIT_*` settings, no global/system Git configuration, no replace refs or lazy network fetch, disabled fsmonitor/hooks/external diff/textconv, and a denied protocol policy. Workspace content is read directly; **Git never hashes working files**, so clean/smudge filters are not invoked. The scanner makes no network request and runs no project scripts, installers, builds, or agent instructions. The Git executable and Python runtime must already be trusted.

Bounds: 2,000 files per tree/workspace candidate list; 1 MiB per inspected file; 10,000 lines per text file; 16 MiB of accepted reads across snapshots; 20,000 Git metadata entries; 4 MiB output and 15 seconds per Git subprocess. After equal prefixes/suffixes are removed, the sum of old-line × new-line comparison sizes may not exceed 4,000,000 per scan. Known binary suffixes are excluded without decoding; other binary blobs are explicitly excluded. Binary data in recognized text/configuration/executable files is invalid. Limits are fixed in this alpha. Work on a stable local checkout: concurrent hostile filesystem changes are not contained.

This tool is **not a sandbox, malware proof, CVE remediation, complete secret detector, or authorization to run code**. Exit 0 is not proof that a repository is safe. See [security scope](SECURITY.md) and [scope decisions](docs/scope.md).

## Reproduce the synthetic demo

```sh
python examples/make_demo.py /new/empty/demo-path
python -m handoff_guard check /new/empty/demo-path --base demo-base --head demo-clean
# exit 0
python -m handoff_guard check /new/empty/demo-path --base demo-base
# exit 1; synthetic example.invalid payload text is never executed
python -m handoff_guard check /new/empty/demo-path --base missing-ref
# exit 2
```

The example generator creates and commits synthetic local files using trusted Git; scanning does not mutate the fixture. [Implementation plan](docs/implementation-plan.md), [contributing](CONTRIBUTING.md), and [changelog](CHANGELOG.md) are included. The linked hosted CI result is separate from the retained local verification; neither establishes malicious-code containment or device acceptance.
