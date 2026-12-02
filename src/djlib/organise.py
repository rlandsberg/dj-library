"""Decide the final tags, folder and file name for a track, and apply them to a copy.

Inputs are the file name, the tags already in the file, and the release match
(if any). The source file is never modified: ``apply`` copies it to the new
path and rewrites only release-level tags there, keeping cue points, beat grids,
key, BPM, artwork and every other frame.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .inventory import split_name

COMPILATION = re.compile(
    r"\b(vol(ume)?\.? ?\d+|collection|anthems|bible|mixed by|showcase|best of|tunes|"
    r"global hard dance|platinum|keep it tidy|stream)\b", re.I)
ARCHIVE_CATNO = re.compile(r"TIDYBOYSHD|HDD|USB", re.I)
# Catalogue-number suffixes for promos and CD issues of a vinyl release.
SECONDARY_SUFFIX = re.compile(r"(PR|PROMO|CD|CDS|DJ)$")
DISTRIBUTORS = {"glamzoo"}


def catfmt(catno: str) -> str:
    return re.sub(r"\s+", "", catno or "").upper()


def cat_base(catno: str) -> str:
    m = re.match(r"^([A-Z]+\d+)", catfmt(catno))
    return m.group(1) if m else catfmt(catno)


def choose_catno(existing: str, matched: str) -> str:
    """Pick the catalogue number of the original issue.

    ``matched`` may hold several numbers separated by ';'. When the file's own
    number names the same release (same prefix and number) it is usually the
    more specific vinyl number (TIDY106T2 rather than TIDY106CD), so it wins
    unless it is itself a promo or CD number.
    """
    options = [catfmt(c) for c in (matched or "").split(";") if c.strip()]
    ex = catfmt(existing)
    if ex and not ARCHIVE_CATNO.search(ex) and not SECONDARY_SUFFIX.search(ex):
        if any(cat_base(ex) == cat_base(o) for o in options):
            return ex
    if not options:
        return ex
    return sorted(options, key=lambda o: (bool(SECONDARY_SUFFIX.search(o)), not re.match(r"[A-Z]", o), len(o)))[0]


def year(date: str) -> int | None:
    m = re.match(r"(\d{4})", date or "")
    return int(m.group(1)) if m else None


def clean_stem(stem: str) -> str:
    stem = re.sub(r"\s+\(\d\)$", "", stem)
    stem = re.sub(r"(?<=\))\s+\d$", "", stem)
    stem = re.sub(r"^[A-Z]{1,5}\d+[A-Z0-9]*\s+-\s+(?=.+\s-\s)", "", stem)
    stem = re.sub(r"(?<=\w)_(?=[st]\b)", "'", stem)
    stem = re.sub(r"_(?=\s|$|\()", "?", stem)
    return re.sub(r"\s{2,}", " ", stem).strip()


def tidy_mix(mix: str) -> str:
    return re.sub(r"\b(original mix|remix|mix|dub|edit|extended)\b",
                  lambda m: m.group(0).title(), mix, flags=re.I)


def safe(text: str) -> str:
    text = re.sub(r"\s*/+\s*", " - ", text).replace("?", "").replace(":", " -")
    return re.sub(r'[\\*"<>|]+', "", text).strip(" .")


@dataclass
class Plan:
    artist: str
    title: str
    mix: str
    label: str
    catno: str
    album: str
    date: str
    album_artist: str
    basis: str
    ref: str = ""
    flags: list[str] = field(default_factory=list)

    @property
    def path(self) -> str:
        y = (self.date or "")[:4]
        folder = safe(self.label or "Unknown Label") + "/" + \
            (f"[{safe(self.catno)}] " if self.catno else "") + \
            safe(self.album or self.title) + (f" ({y})" if y else "")
        name = f"{safe(self.artist)} - {safe(self.title)}" + (f" ({safe(self.mix)})" if self.mix else "")
        root = "_Needs review/" if self.flags else ""
        return f"{root}{folder}/{name}"


def plan(filename_stem: str, existing: dict, match: dict | None) -> Plan:
    """``existing`` keys: artist title album label cat date orig albumartist."""
    artist, title, mix, _ = split_name(clean_stem(filename_stem))
    mix = tidy_mix(mix) if mix else "Original Mix"
    ex_years = [y for y in (year(existing.get("date", "")), year(existing.get("orig", ""))) if y]
    ex_year = min(ex_years) if ex_years else None
    ex_comp = bool(COMPILATION.search(existing.get("album", ""))) or \
        bool(ARCHIVE_CATNO.search(existing.get("cat", "")))
    flags: list[str] = []

    if match:
        p = Plan(artist, title, mix, match["label"], choose_catno(existing.get("cat", ""), match["catno"]),
                 match["release"], match["date"], match.get("release_artist") or artist,
                 match["source"], match.get("release_ref", ""))
        if COMPILATION.search(p.album):
            flags.append("matched release looks like a compilation")
        my = year(p.date)
        if (ex_year and my and not ex_comp and ex_year < my
                and cat_base(existing.get("cat", "")) != cat_base(p.catno)):
            flags.append(f"file's own tags give an earlier release ({catfmt(existing.get('cat', ''))} {ex_year}); kept that")
            p.catno, p.album, p.date = catfmt(existing.get("cat", "")), existing.get("album", ""), str(ex_year)
            p.basis = f"existing tags (earlier than {p.basis} match)"
            if existing.get("label") and existing["label"].lower() not in DISTRIBUTORS:
                p.label = existing["label"]
    else:
        p = Plan(artist, title, mix, existing.get("label", ""), catfmt(existing.get("cat", "")),
                 existing.get("album", ""), str(ex_year or ""), existing.get("albumartist", ""),
                 "existing tags")
        if ex_comp:
            flags.append("file's tags point at a compilation; original release not found yet")
        if not p.catno:
            flags.append("no catalogue number")
        if p.label.lower() in DISTRIBUTORS:
            flags.append(f"label is the distributor ({p.label}), not the imprint")
    p.flags = flags
    return p
