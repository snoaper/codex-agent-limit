"""Launch directly from the plugin or a downloaded checkout."""

import sys
from pathlib import Path

if sys.version_info < (3, 11):
    sys.exit("Agent Limit requires Python 3.11 or newer.")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from codex_agent_limit.cli import main

if __name__ == "__main__":
    sys.exit(main())
