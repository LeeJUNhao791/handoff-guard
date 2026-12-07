"""Fixed lexical rules, not a shell interpreter or complete credential detector."""

import json
from pathlib import PurePosixPath
import re
import tomllib

from .gitio import AGENT_FILES, InspectionError


PROVIDER_TOKEN = re.compile(r"(?:sk-(?:proj-)?[A-Za-z0-9_-]{20,}|AKIA[A-Z0-9]{16}|gh[pousr]_[A-Za-z0-9]{20,})")
DOWNLOAD = re.compile(r"\b(?:curl|wget|iwr|irm|Invoke-WebRequest|Invoke-RestMethod)\b", re.I)
PIPE_SHELL = re.compile(r"\|\s*(?:&\s*)?(?:/\w+/)?(?:sh|bash|zsh|pwsh|powershell|iex|Invoke-Expression)\b", re.I)
THEN_SHELL = re.compile(r"(?:&&|;)\s*(?:sh|bash|zsh|pwsh|powershell|python[\d.]*|\.\.?/[^\s;]+)\b", re.I)
ENTRY = re.compile(r"\b(?:execute_process|add_custom_command|add_custom_target|os\.system|subprocess\.(?:run|Popen|call|check_call|check_output)|child_process\.(?:exec|execFile|spawn)|eval|exec)\s*\(", re.I)
HOOK = re.compile(r'''["'](?:preinstall|install|postinstall|prepare|prepublish|prepack)["']\s*:|^\s*build-backend\s*=''')
PERMISSIVE = re.compile(r"Bash\(\*\)|bypassPermissions|danger-full-access|(?:approval_policy\s*[=:]\s*[\"']never[\"'])|[\"'](?:Bash|Edit\(\*\))['\"]")
CREDENTIAL = re.compile(r'''(?i)["']?\b(?:[\w-]*[_-])?(?:api[_-]?key|token|secret|password|passwd|access[_-]?key)["']?\s*[:=]\s*["']?([^\s"',;}]+)''')
CONFIG_SUFFIXES = {".json", ".toml", ".yaml", ".yml", ".ini", ".cfg", ".env"}


def redact(value):
    return PROVIDER_TOKEN.sub("[REDACTED]", value)


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _invalid_constant(value):
    raise ValueError("nonfinite JSON constant")


def validate_agent_config(path, text):
    if path not in AGENT_FILES:
        return
    try:
        parsed = tomllib.loads(text) if path.endswith(".toml") else json.loads(text, object_pairs_hook=_unique_object, parse_constant=_invalid_constant)
        if not isinstance(parsed, dict):
            raise ValueError("object required")
    except (ValueError, RecursionError):
        raise InspectionError("invalid_config", "Project agent configuration is malformed or has duplicate keys.", path) from None


def matches(path, text):
    validate_agent_config(path, text)
    config = PurePosixPath(path).suffix.lower() in CONFIG_SUFFIXES or PurePosixPath(path).name.startswith((".env", ".npmrc", ".pypirc"))
    for number, line in enumerate(text.splitlines(), 1):
        if DOWNLOAD.search(line) and PIPE_SHELL.search(line):
            yield number, "HG001", "block", "A download command is piped to a shell or expression evaluator."
        if ENTRY.search(line):
            yield number, "HG002", "review", "An execution entry point needs human review; ordinary build commands are allowed."
        decoded = line
        if path in AGENT_FILES and path.endswith(".json"):
            # Decode string escapes for broad permission literals while preserving line provenance.
            for token in re.findall(r'"(?:[^"\\]|\\.)*"', line):
                decoded += " " + json.loads(token)
        if path in AGENT_FILES and PERMISSIVE.search(decoded):
            yield number, "HG003", "block", "Project agent configuration contains a broad execution or approval permission."
        if PurePosixPath(path).name in {"package.json", "pyproject.toml"} and HOOK.search(line):
            yield number, "HG004", "review", "An install/build lifecycle hook is declared; review its command before execution."
        credential = CREDENTIAL.search(line) if config else None
        literal = credential.group(1) if credential else ""
        if config and (PROVIDER_TOKEN.search(line) or (len(literal) >= 12 and not re.search(r"\$|\{|<|example|placeholder|redacted", literal, re.I))):
            yield number, "HG005", "block", "Configuration contains a possible literal credential; value omitted."
        if DOWNLOAD.search(line) and THEN_SHELL.search(line):
            yield number, "HG006", "block", "A download command is followed on the same line by a shell/interpreter execution."
