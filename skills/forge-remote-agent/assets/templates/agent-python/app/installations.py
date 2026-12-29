"""Installation records from Forge lifecycle events, kept in a JSON file.

Run `python -m app.installations configure <cloudId>` to mark a site as set up when
TENANT_SETUP_REQUIRED=true; a real agent does this from its admin configuration page.
"""
from __future__ import annotations

import json
import sys
import threading
from pathlib import Path

from .config import load_settings

_lock = threading.Lock()


class Installations:
    def __init__(self, data_dir: Path):
        self.path = data_dir / "installations.json"

    def _read(self) -> dict:
        return json.loads(self.path.read_text()) if self.path.exists() else {}

    def _write(self, records: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(records, indent=2, sort_keys=True))
        tmp.replace(self.path)

    def record_event(self, event: dict) -> dict:
        context = event.get("context") or ""
        cloud_id = context.rsplit("/", 1)[-1] if context.startswith("ari:cloud:") else context
        with _lock:
            records = self._read()
            rec = records.get(cloud_id, {"configured": False})
            rec.update({
                "cloudId": cloud_id,
                "installationId": event.get("id"),
                "environmentId": (event.get("environment") or {}).get("id"),
                "appVersion": (event.get("app") or {}).get("version"),
                "installerAccountId": event.get("installerAccountId"),
                "lastEvent": event.get("eventType"),
            })
            records[cloud_id] = rec
            self._write(records)
        return rec

    def is_configured(self, cloud_id: str | None) -> bool:
        return bool(cloud_id) and bool(self._read().get(cloud_id, {}).get("configured"))

    def configure(self, cloud_id: str) -> None:
        with _lock:
            records = self._read()
            records.setdefault(cloud_id, {"cloudId": cloud_id})["configured"] = True
            self._write(records)

    def unconfigure(self, cloud_id: str) -> None:
        with _lock:
            records = self._read()
            if cloud_id in records:
                records[cloud_id]["configured"] = False
                self._write(records)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "configure":
        sys.exit("usage: python -m app.installations configure <cloudId>")
    Installations(load_settings().data_dir).configure(sys.argv[2])
    print(f"{sys.argv[2]} marked as configured")
