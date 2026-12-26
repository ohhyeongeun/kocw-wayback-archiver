# Contributing to kocw-wayback-archiver

Thank you for your interest in preserving open Korean university courseware!

## Development Setup

```bash
git clone https://github.com/ohhyeongeun/kocw-wayback-archiver.git
cd kocw-wayback-archiver
pip install -e .
python -m unittest discover -s tests -v
```

## Guidelines

1. Keep runtime dependencies minimal (prefer Python 3.10+ standard library).
2. Always respect rate limits on both `kocw.net` and `web.archive.org`.
3. Add or update unit tests in `tests/` for any new parser, CLI flag, or API behavior.
4. Open an issue first for large architectural changes (such as full-catalog pagination crawlers).
