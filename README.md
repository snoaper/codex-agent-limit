# Codex Agent Limit

Give each trusted project its own limit on **concurrent subagents per thread**. Turn the override on, drag the slider from **6 to 128** or type a number, then save. Switch it off and save to inherit the default again.

![Local settings panel showing the project path, switch, exact number, slider and save button](docs/slider.png)

This independent plugin opens a local browser panel. You can launch it from a Codex project action or through the bundled skill. Codex's documented plugin interface does not expose a place to embed custom controls directly in **Local Project Settings**.

## Quick start

[Download the portable app](https://raw.githubusercontent.com/snoaper/codex-agent-limit/v1.0.1/downloads/codex-agent-limit.pyz) · [Download the plugin ZIP](https://github.com/snoaper/codex-agent-limit/archive/refs/tags/v1.0.1.zip)

Use Python 3.11 or newer. The control has no third-party runtime dependencies or API keys. Choose one of the following ways to launch it.

### From the downloaded source

Extract the ZIP. Open a terminal in the project you want to configure, then run the script from the extracted folder. Replace the path with your own.

```sh
python3 -I "/path/to/codex-agent-limit/plugins/agent-limit/skills/agent-limit/scripts/agent_limit.py"
```

On Windows, use `py -3 -I` in place of `python3 -I`. You can also run the portable build with `python3 -I /path/to/codex-agent-limit.pyz`. Pass `--project "/path/to/project"` to target a different directory.

### As a Codex plugin

Use a current Codex CLI with support for custom plugin marketplaces. Run these commands in a terminal:

```sh
codex plugin marketplace add snoaper/codex-agent-limit
codex plugin add agent-limit@snoaper-tools
```

For a local installation from the extracted repository root, replace the first command with `codex plugin marketplace add .`. The plugin is distributed through this repository's marketplace. Availability on managed devices depends on policy.

Open a new local thread in the intended project, select **Agent Limit**, and ask:

- “Open the agent limit slider for this project.”
- “Show this project’s subagent limit.”
- “Set this project’s concurrent subagent limit to 24.”
- “Restore the default agent limit for this project.”

The plugin runs in the environment hosting the thread. For local files and a local browser, use a local thread. Use the direct command below if the client blocks browser launches or long-running commands.

### As a desktop project action

Install the command once with [uv](https://docs.astral.sh/uv/) from GitHub.

```sh
uv tool install git+https://github.com/snoaper/codex-agent-limit.git@v1.0.1
```

From the **target project root**, register the shortcut:

```sh
codex-agent-limit --add-action
```

Reopen the local project if needed. Select **Agent Limit** from the desktop app's action menu. Your desktop terminal must be able to find `codex-agent-limit` on PATH. If needed, use `uv tool update-shell` and restart your shell and app.

To add it manually, use **Add action** in the project's local environment settings. Enter **Agent Limit** as the name and `codex-agent-limit` as the command. You can also enter the portable Python command above with its full path.

Only `--add-action` and `--remove-action` manage the shortcut in `.codex/environments/environment.toml`. If you have multiple environments or the desktop editor has customized the action, manage it through the desktop UI. Review project files before committing them. Collaborators need the CLI to run a shared action.

## Commands

| Command | Effect |
| --- | --- |
| `codex-agent-limit` | Open the panel for the current directory |
| `codex-agent-limit --project ./example --show` | Inspect a project override without writing |
| `codex-agent-limit --set 32` | Set the cap to 32 |
| `codex-agent-limit --reset` | Remove the local cap |
| `codex-agent-limit --no-browser` | Print a temporary local link |
| `codex-agent-limit --remove-action` | Remove the shortcut created by this tool |

## What changes

The panel shows the selected project path. Check it before saving. The tool writes the following entry in that project's `.codex/config.toml`, creating the file as needed.

```toml
[agents]
max_concurrent_threads_per_session = 32
```

- The cap counts open subagent threads, excluding the primary agent. Six is the slider's starting value. The actual inherited default can vary.
- A higher cap can increase usage. Account, runtime, policy, and service limits still apply. Saving does not spawn agents, grant quota or enable disabled capabilities.
- Start a new thread in a trusted project to pick up changes. Codex ignores project settings in untrusted directories. Other overrides may take precedence. The panel shows this project's setting only.
- Existing `agents.max_threads` entries keep their legacy spelling. Reset leaves other settings and comments intact. Empty tables or files can remain. Unsupported layouts such as inline tables fail safely.
- Use the tool only in trusted directories. It rejects linked config paths and conflicting edits, checks the resulting TOML and uses atomic replacement. Review any diff before sharing a checkout.
- The panel binds to `127.0.0.1` on a random port. Its private URL expires on save, cancel or after ten minutes. Keep the terminal open while editing. No telemetry, external scripts, or project contents are sent to a remote service by the editor.

## Remove

First run `codex-agent-limit --reset` and `codex-agent-limit --remove-action` in each project whose changes you want to undo. Then remove whichever installation you used.

```sh
codex plugin remove agent-limit@snoaper-tools
codex plugin marketplace remove snoaper-tools
uv tool uninstall codex-agent-limit
```

## Development

```sh
python3 -m unittest discover -s tests -v
python3 tools/build.py
python3 -I dist/codex-agent-limit.pyz --help
```

The build script creates a portable Python zip application from an explicit list of files. Compare it with the [published checksum](downloads/SHA256SUMS) or run the script from source. See the [Codex configuration reference](https://developers.openai.com/codex/config-reference/), [local environments](https://developers.openai.com/codex/app/local-environments/), and [plugin packaging guide](https://developers.openai.com/codex/plugins/build/).

Released under the [MIT License](LICENSE). Independent community project.
