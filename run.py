"""Starts Beacon from anywhere:  python run.py <command>   (the `beacon` launchers call this)."""
import pathlib
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8", errors="replace")  # Windows consoles default to an older encoding

from beacon.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
