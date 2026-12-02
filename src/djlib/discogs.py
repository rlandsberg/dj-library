"""Minimal Discogs client: label search, label discographies, release details.

The token is read from the DISCOGS_TOKEN environment variable or from a file
(default ``~/.config/djlib/discogs_token``). It is never logged. Requests are
paced to stay under the authenticated limit of 60 a minute, and responses are
cached on disk as JSON.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

import httpx

BASE = "https://api.discogs.com"
USER_AGENT = "djlib/0.0.1 +https://github.com/rlandsberg/dj-library"
TOKEN_FILE = Path("~/.config/djlib/discogs_token").expanduser()


def load_token(path: Path = TOKEN_FILE) -> str:
    token = os.environ.get("DISCOGS_TOKEN") or (path.read_text().strip() if path.exists() else "")
    if not token:
        raise RuntimeError("No Discogs token: set DISCOGS_TOKEN or create " + str(path))
    return token


class Client:
    def __init__(self, cache: Path, token: str | None = None, min_interval: float = 1.05) -> None:
        self.cache = cache
        self.cache.mkdir(parents=True, exist_ok=True)
        self.min_interval = min_interval
        self._last = 0.0
        self.requests = 0
        self._http = httpx.Client(
            headers={"User-Agent": USER_AGENT,
                     "Authorization": f"Discogs token={token or load_token()}"},
            timeout=30,
        )

    def _path(self, path: str, params: dict) -> Path:
        tag = hashlib.sha1(json.dumps([path, params], sort_keys=True).encode()).hexdigest()
        return self.cache / f"{tag}.json"

    def cached(self, path: str, **params: str | int) -> bool:
        return self._path(path, params).exists()

    def get(self, path: str, **params: str | int) -> dict:
        cached = self._path(path, params)
        if cached.exists():
            return json.loads(cached.read_text())
        for attempt in range(6):
            wait = self.min_interval - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            try:
                resp = self._http.get(f"{BASE}/{path.lstrip('/')}", params=params)
            except httpx.HTTPError:
                time.sleep(3 * (attempt + 1))
                continue
            self.requests += 1
            if resp.status_code == 200:
                cached.write_text(resp.text)
                return resp.json()
            if resp.status_code == 404:
                cached.write_text("{}")
                return {}
            if resp.status_code in (429, 500, 502, 503, 504):
                time.sleep(10 if resp.status_code == 429 else 3 * (attempt + 1))
                continue
            resp.raise_for_status()
        raise RuntimeError(f"Discogs kept failing for {path}")

    def find_labels(self, name: str, limit: int = 5) -> list[dict]:
        return self.get("database/search", q=name, type="label", per_page=limit).get("results", [])

    def label_releases(self, label_id: int) -> list[dict]:
        out: list[dict] = []
        page = 1
        while True:
            data = self.get(f"labels/{label_id}/releases", page=page, per_page=100)
            out.extend(data.get("releases", []))
            if page >= data.get("pagination", {}).get("pages", 1):
                return out
            page += 1

    def release(self, release_id: int) -> dict:
        return self.get(f"releases/{release_id}")


def credit(artists: list[dict]) -> str:
    """Join a Discogs artist list, dropping the "(2)" disambiguation suffixes."""
    import re

    parts = []
    for a in artists or []:
        name = re.sub(r"\s+\(\d+\)$", "", a.get("anv") or a.get("name", ""))
        join = a.get("join", "")
        parts.append(name + (f" {join} " if join and join != "," else (", " if join == "," else "")))
    return "".join(parts).strip().rstrip(",")
