# Contributing

Use Python 3.11+ and trusted Git. Set `PYTHONPATH=src`, then run:

```sh
python -B -m unittest discover -s tests -v
```

On PowerShell, use `$env:PYTHONPATH = 'src'` before the test command. The suite creates real temporary Git repositories under the system temporary directory. Set TEMP/TMP to an approved local directory if required. Tests use synthetic credentials and example.invalid payloads; do not add real secrets, network requests, or execution of target example commands.

For a behavior change, first add a failing contract test. Keep fixes small and retain exit 2 for incomplete inspection. Do not turn unsupported inputs into clean results or broaden a lexical finding into a malware verdict. New detection needs a documented scope, a benign control, an added-line test, redaction checks, and an existing-hazard control.

Build distributions in a dedicated environment with `python -m pip install build setuptools wheel`, followed by `python -m build`. Install the wheel in a fresh environment and invoke from outside this checkout before claiming packaging works. Do not track build outputs, environments, generated scan reports, caches, absolute local paths, or real target material.

The workflow under `.github/workflows` runs installation and tests on Linux/Windows with Python 3.11/3.12/3.13. Report local test evidence separately from actual hosted CI results. Do not publish, push, create a release, or send messages as part of a scan.
