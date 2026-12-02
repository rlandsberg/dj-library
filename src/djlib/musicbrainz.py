"""Minimal MusicBrainz client: label lookup and full label discographies.

MusicBrainz asks for a descriptive User-Agent and at most one request a
second; both are enforced here. Responses are cached on disk as JSON.
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import httpx

BASE = "https://musicbrainz.org/ws/2"
USER_AGENT = "djlib/0.0.1 (https://github.com/rlandsberg/dj-library)"


class Client:
    def __init__(self, cache: Path, min_interval: float = 1.1) -> None:
        self.cache = cache
        self.cache.mkdir(parents=True, exist_ok=True)
        self.min_interval = min_interval
        self._last = 0.0
        self._http = httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=30)

    def get(self, path: str, **params: str | int) -> dict:
        params = {**params, "fmt": "json"}
        tag = hashlib.sha1(json.dumps([path, params], sort_keys=True).encode()).hexdigest()
        cached = self.cache / f"{tag}.json"
        if cached.exists():
            return json.loads(cached.read_text())
        for attempt in range(6):
            wait = self.min_interval - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            try:
                resp = self._http.get(f"{BASE}/{path}", params=params)
            except httpx.HTTPError:
                time.sleep(2 * (attempt + 1))
                continue
            if resp.status_code == 200:
                cached.write_text(resp.text)
                return resp.json()
            if resp.status_code in (429, 502, 503, 504):
                time.sleep(2 * (attempt + 1))
                continue
            resp.raise_for_status()
        raise RuntimeError(f"MusicBrainz kept failing for {path} {params}")

    def find_labels(self, name: str, limit: int = 5) -> list[dict]:
        return self.get("label", query=f'label:"{name}"', limit=limit).get("labels", [])

    def label_releases(self, label_id: str, page: int = 25) -> list[dict]:
        """Every release on a label, with media, tracks and artist credits."""
        out: list[dict] = []
        offset = 0
        while True:
            data = self.get("release", label=label_id, limit=page, offset=offset,
                            inc="recordings+artist-credits+labels+media+release-groups")
            batch = data.get("releases", [])
            out.extend(batch)
            offset += len(batch)
            if not batch or offset >= data.get("release-count", 0):
                return out


def credit(artist_credit: list[dict]) -> str:
    return "".join(c.get("name", "") + c.get("joinphrase", "") for c in artist_credit or [])
