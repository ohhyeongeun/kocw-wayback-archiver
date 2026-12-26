"""Resumable JSON state store for batch archiving runs."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class ArchiveState:
    """Tracks archived and failed URLs across interrupted batch runs."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.data: dict[str, dict[str, Any]] = {"archived": {}, "failed": {}}
        if path.exists():
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                self.data["archived"] = dict(loaded.get("archived", {}))
                self.data["failed"] = dict(loaded.get("failed", {}))

    def is_archived(self, url: str) -> bool:
        return url in self.data["archived"]

    def mark_archived(
        self,
        url: str,
        *,
        snapshot_url: str | None = None,
        job_id: str | None = None,
        message: str = "",
    ) -> None:
        self.data["archived"][url] = {
            "snapshot_url": snapshot_url,
            "job_id": job_id,
            "message": message,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        self.data["failed"].pop(url, None)
        self.save()

    def mark_failed(self, url: str, *, message: str = "") -> None:
        self.data["failed"][url] = {
            "message": message,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        self.save()

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(self.data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
