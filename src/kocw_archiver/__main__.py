"""Allow running via `python -m kocw_archiver`."""

from kocw_archiver.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
