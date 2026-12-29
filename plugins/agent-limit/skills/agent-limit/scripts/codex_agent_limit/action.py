"""Opt-in Codex desktop project action. Never execute project scripts here."""

from __future__ import annotations

import shutil
import tomllib
from pathlib import Path

from .config import ConfigError, check_path, read, write_if_unchanged

HEADER = 'version = 1\nname = "Local"\n\n[setup]\nscript = ""\n'
BLOCK = """
# Added by codex-agent-limit
[[actions]]
name = "Agent Limit"
icon = "run"
command = "codex-agent-limit"
"""
ACTION = tomllib.loads(BLOCK)["actions"][0]


def edit_action(raw: bytes, remove: bool) -> bytes:
    try:
        text = raw.decode("utf-8")
        data = tomllib.loads(text)
    except (UnicodeError, tomllib.TOMLDecodeError) as exc:
        raise ConfigError("Cannot parse the existing Codex environment.") from exc
    if text.strip() and data.get("version") != 1:
        raise ConfigError(
            "Only version 1 environments are supported. Use Add action in Codex."
        )
    actions = data.get("actions", [])
    if not isinstance(actions, list) or not all(
        isinstance(item, dict) for item in actions
    ):
        raise ConfigError("Unexpected actions format. Use the desktop action editor.")
    named = [item for item in actions if item.get("name") == ACTION["name"]]
    nl = "\r\n" if "\r\n" in text else "\n"
    block = BLOCK.replace("\n", nl)
    if remove:
        if not named:
            return raw
        if named != [ACTION] or text.count(block) != 1:
            raise ConfigError(
                "Remove this customized action in Codex to preserve your other edits."
            )
        candidate = text.replace(block, "", 1)
        expected = data.copy()
        expected["actions"] = [item for item in actions if item != ACTION]
        if not expected["actions"]:
            del expected["actions"]
    else:
        if named == [ACTION]:
            return raw
        if named:
            raise ConfigError(
                "An action named Agent Limit already exists. No changes made."
            )
        if not text.strip():
            text += HEADER.replace("\n", nl)
            data = tomllib.loads(text)
        candidate = text + ("" if text.endswith("\n") else nl) + block
        expected = dict(data, actions=[*actions, ACTION])
    try:
        if tomllib.loads(candidate) != expected:
            raise ConfigError(
                "Cannot safely edit this environment. Use the desktop action editor."
            )
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(
            "Cannot preserve this environment. Use the desktop action editor."
        ) from exc
    return candidate.encode()


def update_action(root: Path, remove: bool) -> None:
    root = root.expanduser().resolve(strict=True)
    if not root.is_dir():
        raise ConfigError("Choose a project directory.")
    path = root / ".codex/environments/environment.toml"
    check_path(path)
    if not remove:
        if not shutil.which("codex-agent-limit"):
            raise ConfigError(
                "Install the codex-agent-limit command on PATH first, or use Add action in Codex."
            )
        if any(item != path for item in path.parent.glob("*.toml")):
            raise ConfigError(
                "Multiple environment choices. Use Add action in your preferred environment."
            )
    raw = read(path)
    result = edit_action(raw or b"", remove)
    changed = write_if_unchanged(path, raw, result)
    print(f"{'Updated' if changed else 'No change to'} {path}")
