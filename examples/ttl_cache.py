"""Small JSON-file TTL cache used as a workspace code-group example."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path


class TTLCache:
    def __init__(self, path, ttl=300, clock=time.time):
        self.path = Path(path)
        self.ttl = ttl
        self.clock = clock
        self._data = {}
        self._load()

    def _load(self):
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            return
        if isinstance(raw, dict):
            self._data = {k: v for k, v in raw.items() if isinstance(v, dict)}

    def _save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(self._data, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)

    def get(self, key):
        item = self._data.get(key)
        if not item or self.clock() - item.get("stored", 0) >= self.ttl:
            return None
        return item.get("value")

    def set(self, key, value):
        self._data[key] = {"value": value, "stored": self.clock()}
        self._save()

    def purge(self):
        now = self.clock()
        self._data = {k: v for k, v in self._data.items()
                      if now - v.get("stored", 0) < self.ttl}
        self._save()
