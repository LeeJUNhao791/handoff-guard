"""Deterministic machine output and create-only report files."""

import argparse
import html
import json
import os
from pathlib import Path
import sys

from . import __version__
from .core import check, empty_report, invalidate
from .gitio import InspectionError, checked_ancestors


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # argparse messages may quote secret-bearing arguments, so keep this fixed.
        report = invalidate(empty_report("unknown"), InspectionError("invalid_arguments", "Invalid arguments; use --help for the supported syntax."))
        print(json.dumps(report, sort_keys=True))
        raise SystemExit(2)


def markdown(report):
    def safe(value):
        return html.escape(str(value)).replace("|", "&#124;").replace("\n", "\\n").replace("\r", "\\r")
    lines = ["# handoff-guard", "", "Status: " + report["status"], "", "Mode: " + report["mode"], "",
             "| Rule | Path | Line | Severity | Origin | Reason |", "| --- | --- | --- | --- | --- | --- |"]
    for finding in report["findings"]:
        lines.append("| " + " | ".join(safe(finding[key]) for key in ("rule_id", "path", "line", "severity", "origin", "reason")) + " |")
    for error in report["errors"]:
        lines.append("\nError: " + safe(error["code"]) + " — " + safe(error["message"]))
    lines.extend(["", "Coverage exclusions: " + report["coverage"]["exclusions"], "",
                  "Binary exclusions: " + ", ".join(safe(p) for p in report["coverage"]["binary_files"]), ""])
    return "\n".join(lines)


def main(argv=None):
    parser = Parser(prog="handoff-guard", description="Static review of new host execution handoffs; no project code runs.")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True, parser_class=Parser)
    command = commands.add_parser("check")
    command.add_argument("repo")
    command.add_argument("--base", required=True, help="Base commit ref (use --base=REF for option-like refs)")
    mode = command.add_mutually_exclusive_group()
    mode.add_argument("--head", help="Committed target ref; default HEAD")
    mode.add_argument("--workspace", action="store_true", help="Inspect final working files, including index and untracked paths")
    command.add_argument("--format", choices=("json", "markdown"), default="json")
    command.add_argument("--output", help="Also create this new report file outside the inspected repository")
    args = parser.parse_args(argv)
    report = check(args.repo, args.base, head=args.head, workspace=args.workspace)
    render = markdown if args.format == "markdown" else lambda value: json.dumps(value, indent=2, sort_keys=True, ensure_ascii=True) + "\n"
    if args.output:
        try:
            output = Path(os.path.abspath(args.output))
            checked_ancestors(output)
            if output.resolve().is_relative_to(Path(args.repo).resolve()):
                raise InspectionError("unsafe_output", "Report output must be outside the inspected repository.")
            with output.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(render(report))
        except FileExistsError:
            invalidate(report, InspectionError("output_exists", "Report output already exists; nothing was overwritten."))
        except InspectionError as error:
            invalidate(report, error)
        except OSError:
            invalidate(report, InspectionError("output_error", "Report output could not be created."))
    sys.stdout.write(render(report))
    return {"clean": 0, "violation": 1, "invalid": 2}[report["status"]]
