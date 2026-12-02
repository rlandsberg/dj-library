"""Match parsed tracks against a catalogue of releases and pick the original.

The catalogue is a flat list of release tracks (one dict per track) from any
source. Matching is by normalised artist, title and mix, with the folder's
catalogue number used as confirmation when there is one.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass
from difflib import SequenceMatcher

from .inventory import TRAILING_PARENS, Entry, norm

MIX_NOISE = {"mix", "remix", "rmx", "version", "edit", "the", "club"}
NOT_ORIGINAL = {"compilation", "dj-mix", "mixtape/street", "live"}
SPLIT_ARTISTS = re.compile(r"\b(?:and|vs|feat|meets|presents|pres|with|x)\b|,")


def catno_key(catno: str) -> str:
    key = re.sub(r"[^A-Z0-9]", "", catno.upper())
    return re.sub(r"(?<=[A-Z])0+(?=\d)", "", key)


def mix_key(mix: str) -> str:
    words = [w for w in norm(mix).split() if w not in MIX_NOISE]
    return "original" if not words or words == ["original"] else " ".join(words)


def split_title(title: str) -> tuple[str, str]:
    m = TRAILING_PARENS.match(title.strip())
    return (m["title"], m["mix"]) if m else (title.strip(), "")


def artist_tokens(artist: str) -> frozenset[str]:
    return frozenset(a.strip() for a in SPLIT_ARTISTS.split(norm(artist)) if a.strip())


def similar(a: str, b: str) -> float:
    if a == b:
        return 1.0
    return SequenceMatcher(None, a, b).ratio()


@dataclass
class Candidate:
    row: dict
    title: str
    mix: str
    artists: frozenset[str]
    catno: str


@dataclass
class Match:
    score: float
    status: str  # matched | review | unmatched
    row: dict | None
    reason: str = ""
    alternatives: int = 0


class Catalogue:
    def __init__(self, rows: list[dict]) -> None:
        self.by_title: dict[str, list[Candidate]] = defaultdict(list)
        self.by_catno: dict[str, list[Candidate]] = defaultdict(list)
        for row in rows:
            title, mix = split_title(row.get("title", ""))
            cand = Candidate(row, norm(title), mix_key(mix),
                             artist_tokens(row.get("artist", "")), "")
            self.by_title[cand.title].append(cand)
            for cat in filter(None, (row.get("catno") or "").split(";")):
                self.by_catno[catno_key(cat)].append(cand)

    def score(self, entry: Entry, cand: Candidate, same_cat: bool) -> float:
        t = similar(norm(entry.title), cand.title)
        want, have = artist_tokens(entry.artist), cand.artists
        if not want or not have:
            a = 0.5
        elif want == have:
            a = 1.0
        else:
            overlap = len(want & have) / len(want | have)
            a = 0.8 if overlap >= 0.5 else (0.6 if overlap > 0 else similar(" ".join(sorted(want)), " ".join(sorted(have))) * 0.5)
        em, cm = mix_key(entry.mix), cand.mix
        if em == cm:
            m = 1.0
        elif "original" in (em, cm):
            m = 0.3
        else:
            m = similar(em, cm) if similar(em, cm) >= 0.8 else 0.0
        score = 0.4 * t + 0.3 * a + 0.3 * m
        if same_cat and t >= 0.85 and m >= 0.8:
            score = max(score, 0.97)
        return round(score, 3)

    def match(self, entry: Entry, accept: float = 0.90, floor: float = 0.70) -> Match:
        cat = catno_key(entry.catno) if entry.catno else ""
        pool: dict[int, tuple[Candidate, bool]] = {}
        for cand in self.by_title.get(norm(entry.title), []):
            pool[id(cand)] = (cand, False)
        for cand in self.by_catno.get(cat, []) if cat else []:
            pool[id(cand)] = (cand, True)
        if not pool:
            return Match(0.0, "unmatched", None, "no candidate with this title or catalogue number")
        scored = sorted(((self.score(entry, c, same), same, c) for c, same in pool.values()),
                        key=lambda x: -x[0])
        best = scored[0][0]
        if best < floor:
            return Match(best, "unmatched", None, "candidates found but none close enough")
        top = [(same, c) for s, same, c in scored if s >= best - 0.03]
        same, pick = min(top, key=lambda sc: self.release_rank(sc[1], sc[0]))
        secondary = {s.strip().lower() for s in pick.row.get("rg_sec", "").split(",") if s.strip()}
        reason = []
        if cat and not same:
            reason.append("folder catalogue number not confirmed by source")
        if secondary & NOT_ORIGINAL:
            reason.append("only found on a compilation or DJ mix")
        status = "matched" if best >= accept and not reason else "review"
        return Match(best, status, pick.row, "; ".join(reason), len(top) - 1)

    @staticmethod
    def release_rank(cand: Candidate, same_cat: bool) -> tuple:
        row = cand.row
        secondary = {s.strip().lower() for s in row.get("rg_sec", "").split(",") if s.strip()}
        return (
            0 if same_cat else 1,
            1 if secondary & NOT_ORIGINAL else 0,
            0 if row.get("rg_type") in ("Single", "EP") else 1,
            row.get("date") or "9999",
        )
