---
name: agent-limit
description: Open the local agent limit slider or show, set or reset the concurrent subagent limit for a Codex project. Use when the user asks to configure the per-thread subagent cap.
---

Use Python 3.11+ and the bundled script at `scripts/agent_limit.py`, relative to this skill. Use an absolute script path. Run in the intended trusted project root or pass its absolute path with `--project`. If the intended project is ambiguous, ask which one. Never target the home directory or global Codex settings.

- To open the slider on a local desktop, run `python3 -I /path/to/scripts/agent_limit.py` in a terminal that stays alive. On Windows use `py -3 -I`. It opens a browser on the same computer. If it does not open, the terminal prints a local link. Keep the process alive until the user saves, cancels or it times out. Never expose the listener over a network.
- For a read-only check, add `--show`. An inherited value means the project has no explicit override.
- For an explicit integer request from 6 to 128, add `--set N`. To remove the project override when requested, add `--reset`. Do not silently round or clamp. Report errors and leave other settings alone.
- In a remote session without access to the user's local project, explain where the command would run. Offer the local command instead of editing an unrelated checkout.

After a change, verify with `--show`. Explain that new sessions in the trusted project can use the cap. The primary agent is excluded. This does not grant additional capacity or launch agents.

If the user asks for a desktop project shortcut, the optional `--add-action` command registers an Agent Limit action in `.codex/environments/environment.toml`. It requires the separately installed `codex-agent-limit` CLI on PATH. Use `--remove-action` to remove the unchanged shortcut on request. For a manual action, use the absolute Python launcher command above in the desktop Add action form. This opens the panel in a local browser.
