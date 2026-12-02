"""Minimal Discogs client: label search, label discographies, release details.

The token is read from the DISCOGS_TOKEN environment variable or from a file
(default ``~/.config/djlib/discogs_token``). It is never logged. Requests are
paced to stay under the authenticated limit of 60 a minute, and responses are
cached on disk as JSON.
"""

from __future__ import annotations

import hashlib
import re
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


ARCHIVE_FORMATS = {"Memory Stick", "Hard Drive", "USB"}


def _tracks(release: dict):
    for t in release.get("tracklist", []):
        if t.get("type_", "track") == "track":
            yield t
        for s in t.get("sub_tracks", []) or []:
            yield s


def duration_s(text: str) -> int | None:
    m = re.match(r"^(?:(\d+):)?(\d+):(\d{2})$", (text or "").strip())
    if not m:
        return None
    h, mnt, sec = int(m.group(1) or 0), int(m.group(2)), int(m.group(3))
    return h * 3600 + mnt * 60 + sec


FULL_LENGTH = {"original", "extended", "extended version", "original extended"}


def find_original(client: "Client", artist: str, title: str, mix: str, length_s: float | None = None,
                  max_fetch: int = 8) -> dict | None:
    """Earliest release containing this exact track, preferring originals.

    Searches Discogs across all labels, then opens the candidates' tracklists to
    confirm title and mix. "Extended Mix" and "Original Mix" are treated as the
    same full-length version, which is how labels named it before and after the
    download era. When the file's length is known, a listed track more than four
    seconds away is a different version and is rejected; a listed track within
    that tolerance confirms the match. Compilations, DJ mixes and archive sets
    are used only if nothing else has the track.
    """
    from .inventory import norm
    from .match import mix_key, split_title

    title = strip_feat(title)
    lead = re.split(r"\s*(?:,|&| vs\.? | feat\.? | ft\.? )\s*", artist, flags=re.I)[0] or artist
    results = client.get("database/search", type="release", artist=lead, track=title, per_page=50).get("results", [])
    if not results:
        return None

    def rank(r: dict) -> tuple:
        fm = set(r.get("format") or [])
        secondary = bool(fm & {"Compilation", "Mixed"}) or bool(fm & ARCHIVE_FORMATS)
        return (secondary, "Promo" in fm, str(r.get("year") or "9999"))

    want_t, want_m = norm(title), mix_key(mix)
    found: list[dict] = []
    for r in sorted(results, key=rank)[:max_fetch]:
        rel = client.release(r["id"])
        for t in _tracks(rel):
            t_title, t_mix = split_title(strip_feat(t.get("title", "")))
            if norm(t_title) != want_t:
                continue
            have_m = mix_key(t_mix) if t_mix else "original"
            same_mix = have_m == want_m or (have_m in FULL_LENGTH and want_m in FULL_LENGTH) or \
                (want_m != "original" and want_m in mix_key(t.get("title", "")))
            if not same_mix:
                continue
            listed = duration_s(t.get("duration", ""))
            if length_s and listed and abs(listed - length_s) > 4:
                continue
            fm = {f.get("name") for f in rel.get("formats", [])} | \
                 {d for f in rel.get("formats", []) for d in f.get("descriptions", []) or []}
            lab = (rel.get("labels") or [{}])[0]
            catno = lab.get("catno", "")
            found.append(dict(
                release_id=rel["id"], release=rel.get("title", ""),
                label=re.sub(r"\s+\(\d+\)$", "", lab.get("name", "")),
                catno="" if catno.lower() == "none" else catno,
                date=rel.get("released") or str(rel.get("year") or ""),
                compilation=bool(fm & {"Compilation", "Mixed"} or fm & ARCHIVE_FORMATS),
                promo="Promo" in fm,
                mix=t_mix or "Original Mix",
                duration_confirmed=bool(length_s and listed),
                release_artist=credit(rel.get("artists")),
                url=rel.get("uri", ""),
                image=(rel.get("images") or [{}])[0].get("uri", "")))
            break
    if not found:
        return None
    # Earliest commercial release first; among same-date copies prefer one with a
    # catalogue number and a confirmed running time.
    found.sort(key=lambda f: (f["compilation"], f["promo"], (f["date"] or "9999")[:4],
                              not f["catno"], not f["duration_confirmed"], f["date"] or "9999"))
    best = found[0]
    if not best["catno"]:
        best["catno"] = next((f["catno"] for f in found if f["catno"] and f["label"] == best["label"]
                              and f["release"].lower() == best["release"].lower()), "")
    return best


FEAT = re.compile(r"\s+(?:feat\.?|ft\.?|featuring)\s+(.+?)(?=\s*[\(\[]|$)", re.I)


def strip_feat(title: str) -> str:
    return FEAT.sub("", title).strip()
