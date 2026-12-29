"""Edit a single project setting, preserving unrelated TOML and comments."""

from __future__ import annotations

import copy
import os
import re
import stat
import tempfile
import tomllib
from dataclasses import dataclass
from pathlib import Path

KEY = "max_concurrent_threads_per_session"
LEGACY = "max_threads"
MIN, MAX = 6, 128


class ConfigError(ValueError):
    pass


def validate(value: int | None) -> None:
    if value is not None and (type(value) is not int or not MIN <= value <= MAX):
        raise ConfigError(f"Choose a whole number from {MIN} to {MAX}.")


def parse(raw: bytes) -> dict:
    try:
        data = tomllib.loads(raw.decode("utf-8"))
    except (UnicodeError, tomllib.TOMLDecodeError) as exc:
        raise ConfigError(
            "Invalid UTF-8 or TOML in .codex/config.toml. Check the file first."
        ) from exc
    agents = data.get("agents", {})
    if not isinstance(agents, dict):
        raise ConfigError("Expected an [agents] table.")
    if KEY in agents and LEGACY in agents:
        raise ConfigError(
            "Both agent limit keys are present. Resolve the duplicate manually."
        )
    value = agents.get(KEY, agents.get(LEGACY))
    if value is not None and (type(value) is not int or value < 1):
        raise ConfigError("The existing agent limit must be a positive integer.")
    return data


def current(data: dict) -> int | None:
    agents = data.get("agents", {})
    return agents.get(KEY, agents.get(LEGACY))


def edit(raw: bytes, limit: int | None) -> bytes:
    """Try targeted edits. Accept only the expected parsed result.

    This guards against matching the same key in other tables, comments or
    multiline strings. Unusual inline forms are left untouched on failure.
    """
    validate(limit)
    original = parse(raw)
    previous = current(original)
    if previous == limit:
        return raw
    text = raw.decode("utf-8")
    nl = "\r\n" if "\r\n" in text else "\n"
    expected = copy.deepcopy(original)
    agents = expected.setdefault("agents", {})
    key = LEGACY if LEGACY in agents else KEY
    if limit is None:
        del agents[key]
    else:
        agents[key] = limit

    def matches(candidate: str) -> bool:
        try:
            parsed = tomllib.loads(candidate)
            # Removing the only dotted assignment also drops its implicit table.
            if limit is None and not agents and "agents" not in parsed:
                parsed["agents"] = {}
            return parsed == expected
        except tomllib.TOMLDecodeError:
            return False

    if previous is not None:
        # Preserve the spelling of existing keys, including the legacy alias.
        pattern = (
            r"""(?m)^(?P<indent>[ \t]*)(?:["']?agents["']?[ \t]*\.[ \t]*)?"""
            rf"""["']?{key}["']?[ \t]*=[ \t]*(?P<number>[+\w]+)"""
            r"""[ \t]*(?P<comment>#[^\r\n]*)?(?P<end>\r?\n|\Z)"""
        )
        for m in re.finditer(pattern, text):
            if limit is None:
                replacement = ""
                if m["comment"]:
                    replacement = m["indent"] + m["comment"] + m["end"]
                candidate = text[: m.start()] + replacement + text[m.end() :]
            else:
                candidate = (
                    text[: m.start("number")] + str(limit) + text[m.end("number") :]
                )
            if matches(candidate):
                return candidate.encode()
    else:
        assignment = f"{KEY} = {limit}{nl}"
        header = r"""(?m)^[ \t]*\[[ \t]*["']?agents["']?[ \t]*\][ \t]*(?:#[^\r\n]*)?(?:\r?\n|\Z)"""
        for m in re.finditer(header, text):
            prefix = text[: m.end()]
            candidate = (
                prefix
                + ("" if prefix.endswith("\n") else nl)
                + assignment
                + text[m.end() :]
            )
            if matches(candidate):
                return candidate.encode()
        prefix = text + (nl if text and not text.endswith("\n") else "")
        candidate = prefix + (nl if prefix and not prefix.endswith(nl * 2) else "")
        candidate += "[agents]" + nl + assignment
        if matches(candidate):
            return candidate.encode()
        candidate = "agents." + assignment + text
        if matches(candidate):
            return candidate.encode()
    raise ConfigError(
        "Cannot safely edit this TOML layout. Use a separate [agents] table."
    )


def check_path(path: Path) -> None:
    base = path.parent.parent if path.parent.name == "environments" else path.parent
    for item in (base, path.parent, path):
        if item.is_symlink() or getattr(item, "is_junction", lambda: False)():
            raise ConfigError("Refusing a linked .codex directory or config file.")
    global_dirs = {Path.home() / ".codex"}
    if "CODEX_HOME" in os.environ:
        global_dirs.add(Path(os.environ["CODEX_HOME"]).expanduser())
    if base.resolve() in {p.resolve() for p in global_dirs}:
        raise ConfigError("Refusing to edit global Codex settings.")


def read(path: Path) -> bytes | None:
    check_path(path)
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ConfigError("Expected a regular, unlinked config file.")
    if info.st_size > 2_000_000:
        raise ConfigError("This config file is too large for the project editor.")
    return path.read_bytes()


@dataclass(frozen=True)
class Project:
    path: Path
    raw: bytes | None
    limit: int | None

    @classmethod
    def load(cls, root: Path) -> Project:
        root = root.expanduser().resolve(strict=True)
        if not root.is_dir():
            raise ConfigError("Choose a project directory.")
        path = root / ".codex" / "config.toml"
        raw = read(path)
        return cls(path, raw, current(parse(raw or b"")))

    def save(self, limit: int | None) -> bool:
        result = edit(self.raw or b"", limit)
        return write_if_unchanged(self.path, self.raw, result)


def write_if_unchanged(path: Path, raw: bytes | None, result: bytes) -> bool:
    directory = path.parent
    changed = "Project settings changed. Reload the settings and try again."
    if read(path) != raw:
        raise ConfigError(changed)
    if result == (raw or b""):
        return False
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    check_path(path)
    lock = directory / ".agent-limit.lock"
    try:
        handle = lock.open("x")
    except FileExistsError as exc:
        raise ConfigError(
            "Another edit holds .codex/.agent-limit.lock. Try again later."
        ) from exc
    temp = None
    try:
        with handle:
            handle.write(str(os.getpid()))
        with tempfile.NamedTemporaryFile(dir=directory, delete=False) as f:
            temp = Path(f.name)
            f.write(result)
            f.flush()
            os.fsync(f.fileno())
        if read(path) != raw:
            raise ConfigError(changed)
        if raw is not None:
            temp.chmod(stat.S_IMODE(path.stat().st_mode) & 0o777)
        os.replace(temp, path)
        return True
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
        lock.unlink(missing_ok=True)
