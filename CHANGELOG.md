# Changelog

## Unreleased

- Add homepage CI/release/license links and a 15-second edited transcript of actual clean/violation/invalid checks, with command timings and synthetic input hashes.

## 0.1.0a1 — 2026-12-07

- Add static committed/workspace Git change inspection with six fixed rules.
- Separate added policy violations, existing hazards, and execution review information.
- Produce deterministic redacted JSON/Markdown and create-only report files.
- Bound Git/text input and reject unsupported repository/path/configuration states.
- Include real-Git contract tests and a reproducible synthetic demo.

This is the first alpha preview. Hosted CI passed installation and 27 tests on Linux/Windows with Python 3.11/3.12/3.13; broader platform and device acceptance remain separate work.
