"""Compare snapshots and retain target added-line provenance."""

import difflib

from . import __version__
from .gitio import InspectionError, Repository
from .rules import matches, redact


def empty_report(mode):
    return {"schema_version": 1, "version": __version__, "status": "invalid", "mode": mode,
            "base": None, "head": None, "findings": [], "errors": [],
            "coverage": {"text_files": 0, "binary_files": [],
                         "exclusions": "Known binary assets; ignored workspace files except fixed project agent/build config paths. No global configuration or histories."}}


def invalidate(report, error):
    report["status"] = "invalid"
    entry = {"code": error.code, "message": error.message}
    if error.path:
        entry["path"] = redact(error.path)
    report["errors"].append(entry)
    return report


def check(repo, base, *, head=None, workspace=False):
    report = empty_report("workspace" if workspace else "committed")
    try:
        source = Repository(repo)
        report["base"] = source.resolve(base)
        report["head"] = source.resolve(head or "HEAD")
        before = source.tree(report["base"])
        after = source.workspace() if workspace else source.tree(report["head"])
        renames = source.renames(report["base"], None if workspace else report["head"])
        # Unstaged exact-content moves have no index rename metadata.
        removed = {path: text for path, text in before.items() if path not in after}
        for path in sorted(after.keys() - before.keys()):
            if path not in renames:
                candidates = [old for old, text in removed.items() if text.splitlines() == after[path].splitlines()]
                if len(candidates) == 1:
                    renames[path] = candidates[0]
                    removed.pop(candidates[0])
        report["coverage"]["text_files"] = len(after)
        report["coverage"]["binary_files"] = sorted(redact(p) for p in source.binary)
        comparison_cells = 0
        for path, text in sorted(after.items()):
            old = before.get(path, before.get(renames.get(path), ""))
            lines = text.splitlines()
            old_lines = old.splitlines()
            start = 0
            while start < min(len(old_lines), len(lines)) and old_lines[start] == lines[start]:
                start += 1
            old_end, new_end = len(old_lines), len(lines)
            while old_end > start and new_end > start and old_lines[old_end - 1] == lines[new_end - 1]:
                old_end -= 1
                new_end -= 1
            comparison_cells += (old_end - start) * (new_end - start)
            if comparison_cells > 4_000_000:
                raise InspectionError("limit_exceeded", "Changed-line comparison exceeds its complexity bound.", path)
            added = set()
            # Popular-line suppression can mislabel repeated historical hazards as new.
            comparison = difflib.SequenceMatcher(None, old_lines[start:old_end], lines[start:new_end], autojunk=False)
            for tag, _, _, first, end in comparison.get_opcodes():
                if tag in {"insert", "replace"}:
                    added.update(range(start + first + 1, start + end + 1))
            for line, rule, severity, reason in matches(path, text):
                report["findings"].append({"rule_id": rule, "path": redact(path), "line": line,
                                           "severity": severity, "origin": "added" if line in added else "existing",
                                           "reason": reason})
        report["findings"].sort(key=lambda f: (f["path"], f["line"], f["rule_id"]))
        report["status"] = "violation" if any(f["severity"] == "block" and f["origin"] == "added" for f in report["findings"]) else "clean"
    except InspectionError as error:
        invalidate(report, error)
    except OSError:
        invalidate(report, InspectionError("io_error", "Local input could not be read safely; no clean result is available."))
    return report
