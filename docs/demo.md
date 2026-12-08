# Three actual CLI outcomes in a 15-second edited transcript

![Edited transcript of three actual CLI checks](assets/terminal-demo.gif)

This is a **15-second edited transcript rendering**, not a real-time screen recording. Each result is held for five seconds for readability; JSON fields are selected from actual captured stdout. The three checks took **1.349 seconds combined**, excluding fixture creation and bookkeeping. The displayed commands and exits were actually executed on Windows Python 3.11.4. Timings describe one local run, not a benchmark.

Runtime source: `aee50eb70dc27dbc5d6d3af2d6dcdeb1dba487f7`. Documentation and media were added afterward; no runtime source changed during recording.

## Inputs and commands

The trusted `examples/make_demo.py` generator created a fresh standalone Git fixture. Its `install.sh` and broad-permission configuration are synthetic text controls. No payload, build or project hook was executed.

Set `PYTHONPATH` to the source checkout's `src` directory, then run the generator from a new demo working directory:

```sh
python -B /path/to/handoff-guard/examples/make_demo.py fixture
```

The three checks below ran from that directory. The `python` executable was the retained Python 3.11.4 environment, not the target fixture.

```sh
python -B -m handoff_guard check fixture --base demo-base --head demo-clean
python -B -m handoff_guard check fixture --base demo-base
python -B -m handoff_guard check fixture --base missing-ref
```

| JSON status | Actual exit | Actual elapsed |
| --- | --- | --- |
| `clean` | `0` | 0.671 s |
| `violation` | `1` | 0.477 s |
| `invalid` | `2` | 0.201 s |

`clean` still contains one `HG002` review finding for an ordinary CMake execution entry point. `violation` adds two blocking findings (`HG003`, `HG001`). `invalid` uses a deliberately missing ref and reports `invalid_ref`. Exit 0 is limited to documented static coverage; it is not permission to execute the repository.

## Evidence and reproduction

[Edited evidence summary](demo-evidence.json) records the exact relative commands, statuses, stdout/stderr hashes, timings, source commit and input hashes. The maintainer retains the generator/recording/rendering scripts, full stdout/stderr, original command records and unchanged fixtures in `portfolio-execution-20261208/maintenance/handoff-guard` under the validation archive. The full records include local interpreter/source paths and are not bundled here. The GIF and public summary are edited presentation artifacts, not authenticated provenance.

The source-run environment used `PYTHONPATH`; it is separate from installed-wheel acceptance. Recreate fixtures in a new directory, select the same source commit and use the commands above. Actual timings may differ. The source fixtures, Git refs and working-tree status were unchanged by inspection.

| Synthetic input | SHA-256 before and after |
| --- | --- |
| `CMakeLists.txt` | `2302dc656b5837d367d0d9fd61c79d367f6f51b08f509e3e02e86a98af704681` |
| `install.sh` | `67581ec9d7a581b8231cea4b919f329334266c7b4b3fcf447b39fb6992f453fe` |
| `README.md` | `103f2399eacb19e0330dac131b96661f9ff77960e0ed000331826c83915124d8` |
| `.claude/settings.local.json` | `dea5aa39f81c2758605705ee7b095cd53b6d5adbb0e043d3a2dd89bfceca58fb` |
