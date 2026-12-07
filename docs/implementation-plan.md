# handoff-guard MVP implementation plan

**Goal:** detect newly added, recognizable host execution handoffs in Git changes without executing project content.

**Architecture:** `gitio.py` reads bounded snapshots using hardened Git plumbing and direct, checked workspace reads. `rules.py` supplies six fixed lexical rules and validates the explicitly supported project agent JSON/TOML files. `core.py` maps findings to added lines; `cli.py` emits deterministic redacted JSON or Markdown.

**Tech stack:** Python 3.11+, standard library runtime and unittest; setuptools packaging. Execution is inline in the existing isolated repository, as authorized. No subagents or additional checkout.

## Assumptions and scope decisions

- `check REPO --base REF` compares the resolved base commit with committed HEAD. `--head REF` selects another committed target. `--workspace` selects the final working files plus staged, unstaged, and untracked files. Ignored files are excluded except the documented fixed project agent/build configuration paths; ignored caches and histories are not traversed. The report records this exclusion.
- New means a target line added by a textual comparison. Existing target hazards remain visible as `existing` and do not cause exit 1. A new copy of an old risky line remains new. Rename mapping uses object-only Git diffs and exact-content workspace rename matching.
- Normal execution entry points and lifecycle hooks are `review` information. Concrete download-to-shell/download-then-shell patterns, broad agent execution permissions, and literal credentials in configuration are policy violations only on added lines.
- This is bounded lexical review, not language execution or dataflow analysis. Comments and documentation are text; matches are reported as lexical evidence. No plugins, remediation, sandboxing, remote operations, or paid APIs.
- Only standalone non-bare Git repositories are supported. Links/reparse points, submodules, alternate object stores, includes/partial clones in local Git configuration, unsupported encodings in recognized text files, and exceeded bounds produce exit 2. Ordinary binary blobs are explicitly excluded; relevant configuration/executable text cannot silently become binary.

## Task 1: define acceptance behavior before implementation

Files: `tests/test_cli.py`, `tests/__init__.py`.

- [ ] Build real temporary standalone Git repositories with `git init`, a local identity, and a committed baseline. CLI invocations use `python -B -m handoff_guard check <repo> --base <oid>` from outside the fixture repository.
- [ ] Assert clean/no-change and benign CMake execute_process return 0; new pipe-to-shell returns 1 with HG001 and its added target line; pre-existing hazards remain existing and return 0.
- [ ] Assert broad project agent configuration and synthetic credential assignments return 1, malformed project config/bad refs/outside roots return structured exit 2, and binary/space-containing paths are handled explicitly.
- [ ] Assert workspace staged, unstaged, and untracked changes are scanned while committed mode ignores them. Assert rename line mapping, create-only output, deterministic redacted output, and unchanged input bytes/HEAD/status.
- [ ] Install canary hooks, textconv, external diff, clean filter, and fsmonitor settings; assert the marker is absent after scans.
- [ ] Record the failing command and actual output as `red-*.json`/`.log` in the owned external validation directory. Expected failure: the missing package, then behavior assertions until implementation exists.

## Task 2: implement only the tested contract

Files: `src/handoff_guard/{__init__,__main__,cli,core,gitio,rules}.py`, `pyproject.toml`.

- [ ] Add version `0.1.0a1`; expose `python -m handoff_guard` and the `handoff-guard` entry point.
- [ ] Make trusted Git commands use explicit git/work-tree paths, an environment without inherited GIT settings or global configuration, disabled external diff/textconv/fsmonitor/hooks, timeout/output bounds, and fixed errors that never echo target data.
- [ ] Read commit snapshots and checked workspace files, rejecting path escapes and unsupported repository forms before Git inspection. Use no worktree diff/add/checkout or project executable.
- [ ] Compare bounded decoded lines, retain added-line provenance, redact findings and errors, and emit sorted deterministic reports with exits 0/1/2. Output paths use exclusive creation and never overwrite files.
- [ ] Run `python -B -m unittest discover -s tests -v`; fix only failures of the approved contract. Preserve GREEN logs outside source control.

## Task 3: documentation, reproducible example, and packaging

Files: `README.md`, `README.zh-CN.md`, `LICENSE`, `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`, `.github/*`, `examples/make_demo.py`, `docs/scope.md`.

- [ ] Document each rule, supported agent configurations, modes, schema, bounds, exclusions, error semantics, trust boundaries, and known detection limits in both READMEs.
- [ ] Provide a synthetic local demo generator; it creates its own repository and never executes example payloads. Add minimal Python 3.11/3.12/3.13 CI without claiming hosted CI execution.
- [ ] Run the complete suite using the supplied Python 3.12 and 3.13 executables, with TEMP/TMP and bytecode writes confined to the owned E paths. Preserve argv, cwd, exit, duration, logs, and hashes externally.
- [ ] Build wheel and sdist with a dedicated E environment; install the wheel in a fresh E environment; invoke from outside the source checkout and exercise real fixture exits 0, 1, and 2.
- [ ] Inspect archive contents for generated artifacts, absolute paths, credentials, and unrelated files. Confirm input preservation and source diff. Commit explicit project files on `codex/initial-mvp` only after fresh verification.

## Verification commands

The external evidence runner records exact interpreter and arguments; portable source commands are:

```text
python -B -m unittest discover -s tests -v
python -B -m build --no-isolation --outdir <external-artifacts>
python -B -m pip install --no-deps <wheel>
python -B -m handoff_guard check <demo-repo> --base <base-oid>
python -B -m handoff_guard check <demo-repo> --base <base-oid> --workspace
```

Success requires assertions over actual outputs and preservation snapshots, not just successful process launch. No CI, device, malicious-code containment, or real-secret detection claims follow from these local checks.
