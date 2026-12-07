"""Bounded, read-only Git snapshots; never use Git to hash working files."""

import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import threading


MAX_FILE = 1024 * 1024
MAX_TOTAL = 16 * 1024 * 1024
MAX_FILES = 2000
MAX_GIT_OUTPUT = 4 * 1024 * 1024
AGENT_FILES = frozenset({
    ".claude/settings.json", ".claude/settings.local.json", ".codex/config.toml",
    ".cursor/mcp.json", ".vscode/mcp.json", ".mcp.json", ".gemini/settings.json",
})
FIXED_WORKSPACE_FILES = AGENT_FILES | {
    "package.json", "pyproject.toml", "setup.py", "setup.cfg", "CMakeLists.txt",
    "Makefile", "GNUmakefile", "justfile", "Taskfile.yml", ".env", ".npmrc", ".pypirc",
}
BINARY_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".zip", ".gz",
                   ".7z", ".exe", ".dll", ".so", ".a", ".o", ".pyc", ".woff", ".woff2",
                   ".mp3", ".mp4", ".wav"}
TEXT_SUFFIXES = {".py", ".js", ".ts", ".tsx", ".jsx", ".sh", ".ps1", ".bat", ".cmd",
                 ".json", ".toml", ".yaml", ".yml", ".ini", ".cfg", ".env", ".cmake",
                 ".txt", ".md", ".xml", ".c", ".cpp", ".h", ".rs", ".go", ".java",
                 ".gradle", ".kts", ".rb", ".php", ".sql"}


class InspectionError(Exception):
    def __init__(self, code, message, path=None):
        super().__init__(message)
        self.code, self.message, self.path = code, message, path


def checked_ancestors(path):
    """Check before resolving, including Windows junctions and reparse points."""
    for part in reversed((path, *path.parents)):
        try:
            info = part.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise InspectionError("unsafe_path", "Links and reparse points are unsupported.")


def safe_name(raw):
    try:
        name = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise InspectionError("unsafe_path", "A Git path is not UTF-8.") from None
    parts = name.split("/")
    if (not name or PurePosixPath(name).is_absolute() or "\\" in name or ":" in name
            or any(p in {"", ".", ".."} or p.casefold() == ".git" for p in parts)):
        raise InspectionError("unsafe_path", "A Git path cannot be inspected safely.")
    return name


class Repository:
    def __init__(self, root):
        self.root = Path(os.path.abspath(root))
        checked_ancestors(self.root)
        self.gitdir = self.root / ".git"
        checked_ancestors(self.gitdir)
        if not self.root.is_dir() or not self.gitdir.is_dir():
            raise InspectionError("invalid_repository", "Supply a standalone non-bare Git repository root.")
        # Git may consult these files before any plumbing command is dispatched.
        count = 0
        for folder, dirs, files in os.walk(self.gitdir, followlinks=False):
            for name in dirs + files:
                count += 1
                if count > 20000:
                    raise InspectionError("limit_exceeded", "Git metadata exceeds the entry limit.")
                checked_ancestors(Path(folder) / name)
        for name in ("objects/info/alternates", "commondir"):
            if (self.gitdir / name).exists():
                raise InspectionError("unsupported_repository", "Shared or alternate Git object stores are unsupported.")
        for name in ("config", "config.worktree"):
            config = self.gitdir / name
            if config.exists():
                data = self._read_file(config).removeprefix(b"\xef\xbb\xbf")
                if (re.search(rb"(?im)^\s*\[\s*include(?:if)?\b", data)
                        or re.search(rb"(?im)^\s*(?:partialclone|worktreeconfig)\s*=", data)):
                    raise InspectionError("unsupported_repository", "Git includes, partial clones, and worktree configuration are unsupported.")
        executable = shutil.which("git")
        if not executable:
            raise InspectionError("git_unavailable", "A trusted Git executable must be installed on PATH.")
        self.executable = str(Path(executable).resolve())
        if Path(self.executable).is_relative_to(self.root):
            raise InspectionError("git_unavailable", "Git must be installed outside the inspected repository.")
        self.env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
        self.env.update({"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                         "GIT_CONFIG_SYSTEM": os.devnull, "GIT_ATTR_NOSYSTEM": "1",
                         "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1",
                         "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0", "GIT_PAGER": ""})
        self.cache = {}
        self.total = 0
        self.binary = set()
        if self.run("rev-parse", "--is-bare-repository").strip() != b"false":
            raise InspectionError("invalid_repository", "Bare repositories are unsupported.")

    def run(self, *args, limit=MAX_GIT_OUTPUT, error="git_inspection_failed"):
        argv = [self.executable, "--no-optional-locks", "--literal-pathspecs",
                "--git-dir=" + str(self.gitdir), "--work-tree=" + str(self.root),
                "-c", "core.fsmonitor=false", "-c", "core.hooksPath=" + os.devnull,
                "-c", "core.excludesFile=" + os.devnull, "-c", "core.attributesFile=" + os.devnull,
                "-c", "core.untrackedCache=false", "-c", "diff.external=",
                "-c", "core.pager=", "-c", "protocol.allow=never", *args]
        with subprocess.Popen(argv, cwd=self.root, env=self.env, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as process:
            timed_out = threading.Event()

            def stop():
                timed_out.set()
                try:
                    process.kill()
                except OSError:
                    pass

            timer = threading.Timer(15, stop)
            timer.start()
            try:
                data = process.stdout.read(limit + 1)
                if len(data) > limit:
                    process.kill()
                code = process.wait()
            finally:
                timer.cancel()
            if timed_out.is_set() or len(data) > limit:
                raise InspectionError("limit_exceeded", "Git inspection exceeded its time or output bound.")
            if code:
                message = "The requested commit ref cannot be resolved." if error == "invalid_ref" else "Git could not inspect the requested local data."
                raise InspectionError(error, message)
            return data

    def resolve(self, ref):
        if not ref or ref.startswith("-") or len(ref) > 1024 or any(c in ref for c in "\r\n\x00"):
            raise InspectionError("invalid_ref", "The requested commit ref is invalid.")
        oid = self.run("rev-parse", "--verify", "--end-of-options", ref + "^{commit}", error="invalid_ref").strip()
        if not re.fullmatch(rb"[0-9a-f]{40}|[0-9a-f]{64}", oid):
            raise InspectionError("invalid_ref", "The requested commit ref is invalid.")
        return oid.decode("ascii")

    def _read_file(self, path):
        checked_ancestors(path)
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode):
            raise InspectionError("unsafe_path", "An in-scope input is not a regular file.")
        if info.st_size > MAX_FILE:
            raise InspectionError("limit_exceeded", "An in-scope file exceeds 1 MiB.")
        with path.open("rb") as stream:
            data = stream.read(MAX_FILE + 1)
        if len(data) > MAX_FILE or path.stat().st_size != info.st_size:
            raise InspectionError("limit_exceeded", "An input changed or exceeded its read bound.")
        return data

    def _accept(self, name, data, executable=False):
        self.total += len(data)
        if self.total > MAX_TOTAL:
            raise InspectionError("limit_exceeded", "Snapshot reads exceed 16 MiB.")
        expected = (name in FIXED_WORKSPACE_FILES or Path(name).suffix.lower() in TEXT_SUFFIXES
                    or Path(name).name.startswith((".env", ".npmrc", ".pypirc")) or executable)
        try:
            text = data.decode("utf-8-sig")
            if "\x00" in text:
                raise UnicodeError
        except UnicodeError:
            if expected:
                raise InspectionError("unsupported_text", "In-scope text must be UTF-8 without NUL bytes.", name) from None
            self.binary.add(name)
            return None
        if len(text.splitlines()) > 10000:
            raise InspectionError("limit_exceeded", "An in-scope file exceeds 10,000 lines.", name)
        return text

    def tree(self, oid):
        result = {}
        records = self.run("ls-tree", "-r", "-z", "-l", oid).split(b"\0")
        if len(records) - 1 > MAX_FILES:
            raise InspectionError("limit_exceeded", "A snapshot exceeds 2,000 files.")
        for record in records:
            if not record:
                continue
            metadata, raw = record.split(b"\t", 1)
            mode, kind, blob, size = metadata.split()
            name = safe_name(raw)
            if mode not in {b"100644", b"100755"} or kind != b"blob":
                raise InspectionError("unsafe_path", "Symlinks and submodules are unsupported.", name)
            if Path(name).suffix.lower() in BINARY_SUFFIXES:
                self.binary.add(name)
                continue
            if int(size) > MAX_FILE:
                raise InspectionError("limit_exceeded", "An in-scope file exceeds 1 MiB.", name)
            if blob not in self.cache:
                self.cache[blob] = self.run("cat-file", "blob", blob.decode("ascii"), limit=MAX_FILE)
            text = self._accept(name, self.cache[blob], executable=mode == b"100755")
            if text is not None:
                result[name] = text
        return result

    def workspace(self):
        names = set()
        executable = set()
        for record in self.run("ls-files", "--stage", "-z").split(b"\0"):
            if not record:
                continue
            meta, raw = record.split(b"\t", 1)
            mode, _, stage = meta.split()
            name = safe_name(raw)
            if stage != b"0":
                raise InspectionError("unsupported_repository", "Resolve index conflicts before inspection.", name)
            if mode not in {b"100644", b"100755"}:
                raise InspectionError("unsafe_path", "Symlinks and submodules are unsupported.", name)
            names.add(name)
            if mode == b"100755":
                executable.add(name)
        names.update(safe_name(raw) for raw in self.run("ls-files", "--others", "--exclude-standard", "-z").split(b"\0") if raw)
        names.update(FIXED_WORKSPACE_FILES)
        if len(names) > MAX_FILES:
            raise InspectionError("limit_exceeded", "A workspace exceeds 2,000 candidate files.")
        result = {}
        for name in sorted(names):
            path = self.root / name
            checked_ancestors(path)
            if not path.exists():
                continue
            if Path(name).suffix.lower() in BINARY_SUFFIXES:
                if not path.is_file():
                    raise InspectionError("unsafe_path", "An in-scope input is not a regular file.", name)
                self.binary.add(name)
                continue
            text = self._accept(name, self._read_file(path), executable=name in executable)
            if text is not None:
                result[name] = text
        return result

    def renames(self, base, head=None):
        # Object-to-object or object-to-index only: worktree diffs may run clean filters.
        args = ("diff-tree", "--no-commit-id", "-r", base, head) if head else ("diff", "--cached", base)
        parts = self.run(*args, "--name-status", "-z", "--find-renames=50%", "--no-ext-diff", "--no-textconv", "--").split(b"\0")
        result = {}
        index = 0
        while index < len(parts) and parts[index]:
            status = parts[index]
            index += 1
            old = safe_name(parts[index])
            index += 1
            if status.startswith((b"R", b"C")):
                new = safe_name(parts[index])
                index += 1
                if status.startswith(b"R"):
                    result[new] = old
        return result
