# Changelog

## 0.1.0 — 2026-12-30

- Promote `handoff-guard` from alpha preview (`0.1.0a2`) to stable release `0.1.0` (`v0.1.0`).
- Add GitHub Actions PyPI and TestPyPI OIDC Trusted Publishing workflow (`.github/workflows/publish-pypi.yml`) with distribution checks and fresh-venv wheel CLI smoke testing.
- Update bilingual README release badges and version references while keeping scanner rules and execution behavior unchanged.

## 0.1.0a2 — 2026-12-09

- Add homepage CI/release/license links and a 15-second edited transcript of actual clean/violation/invalid checks, with command timings and synthetic input hashes.
- Include the homepage GIF and JSON evidence alongside the documentation in source distributions.
- Keep scanner rules and execution behavior unchanged from 0.1.0a1.

## 0.1.0a1 — 2026-12-07

- Add static committed/workspace Git change inspection with six fixed rules.
- Separate added policy violations, existing hazards, and execution review information.
- Produce deterministic redacted JSON/Markdown and create-only report files.
- Bound Git/text input and reject unsupported repository/path/configuration states.
- Include real-Git contract tests and a reproducible synthetic demo.

This is the first alpha preview. Hosted CI passed installation and 27 tests on Linux/Windows with Python 3.11/3.12/3.13; broader platform and device acceptance remain separate work.
