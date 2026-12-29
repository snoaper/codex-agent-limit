"""Command line interface for local projects."""

import argparse
import sys
from pathlib import Path

from .action import update_action
from .config import ConfigError, Project
from .panel import launch


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Adjust concurrent Codex subagents for one trusted project."
    )
    parser.add_argument(
        "--project",
        type=Path,
        default=Path.cwd(),
        help="Project root (default: current directory)",
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--show",
        action="store_true",
        help="Inspect the project override without writing",
    )
    group.add_argument(
        "--set",
        type=int,
        metavar="N",
        help="Set a concurrent subagent cap from 6 to 128",
    )
    group.add_argument(
        "--reset", action="store_true", help="Remove the project override"
    )
    group.add_argument(
        "--no-browser",
        action="store_true",
        help="Print the panel URL without opening a browser",
    )
    group.add_argument(
        "--add-action",
        action="store_true",
        help="Register the installed CLI in this project's desktop action menu",
    )
    group.add_argument(
        "--remove-action",
        action="store_true",
        help="Remove the unchanged Agent Limit shortcut",
    )
    args = parser.parse_args(argv)
    try:
        if args.add_action or args.remove_action:
            update_action(args.project, args.remove_action)
            return 0
        project = Project.load(args.project)
        if args.set is not None or args.reset:
            project.save(args.set)
            project = Project.load(args.project)
        elif not args.show:
            launch(project, not args.no_browser)
            return 0
        print(f"{project.path}\nConcurrent subagents: {project.limit or 'inherited'}")
        return 0
    except (OSError, ConfigError) as exc:
        print(f"Agent Limit: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
