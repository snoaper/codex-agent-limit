"""Build the portable zipapp from a fixed allowlist of runtime files."""

from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "plugins/agent-limit/skills/agent-limit/scripts"
OUTPUT = ROOT / "dist/codex-agent-limit.pyz"


def build():
    OUTPUT.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(OUTPUT, "w") as archive:
        files = {
            "__main__.py": (
                b"import sys\n"
                b"if sys.version_info < (3, 11): sys.exit('Python 3.11+ required')\n"
                b"from codex_agent_limit.cli import main\nsys.exit(main())\n"
            ),
            "LICENSE": (ROOT / "LICENSE").read_bytes(),
        }
        for name in (
            "__init__.py",
            "action.py",
            "cli.py",
            "config.py",
            "panel.py",
            "panel.html",
        ):
            path = "codex_agent_limit/" + name
            files[path] = (SOURCE / path).read_bytes()
        for name, data in files.items():
            entry = zipfile.ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED)
    print(OUTPUT)


if __name__ == "__main__":
    build()
