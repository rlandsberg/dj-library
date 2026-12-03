"""Turn a file listing of the masters into a manifest of parsed tracks.

Works from paths and sizes alone, so it never has to open (and therefore never
has to download) an audio file. Input is a TSV of ``size<TAB>mtime<TAB>path``
as produced by ``find -printf '%s\\t%T@\\t%p\\n'``.
"""

from __future__ import annotations

import csv
import re
import unicodedata
from dataclasses import asdict, dataclass, fields
from pathlib import Path, PurePosixPath
from typing import Iterable, Iterator

AUDIO_EXT = {".wav", ".aif", ".aiff", ".mp3", ".flac", ".m4a"}
# Above this a file is treated as a continuous mix rather than a single track.
MIX_BYTES = {".wav": 300_000_000, ".aif": 300_000_000, ".aiff": 300_000_000,
             ".flac": 200_000_000, ".mp3": 45_000_000, ".m4a": 45_000_000}

# "Tidy 239T - Amber D - EP1", "TIDYML017 - Tidy Music Library 17", "SYP101T - ..."
CAT_FOLDER = re.compile(
    r"^(?P<cat>[A-Za-z]+ ?[A-Za-z]*\d+[A-Za-z0-9]*(?: [A-Z]{1,2})?)\s+-\s+(?P<rest>.+)$"
)
# "M3 - Hyperlogic - U Got The Love (Remix)" inside a lettered series folder
SERIES_FILE = re.compile(r"^(?P<cat>[A-Z]{1,5}\d+[A-Z0-9]*)\s+-\s+(?P<rest>.+)$")
YEAR = re.compile(r"\b(19[89]\d|20[0-4]\d)\b")
TRAILING_PARENS = re.compile(r"^(?P<title>.*\S)\s*[\(\[](?P<mix>[^()\[\]]+)[\)\]]\s*$")
TRACK_NO = re.compile(r"^(?:\d{1,3}\s*[._]\s*|0\d\s+)(?=\S)")
DUP_SUFFIX = re.compile(r"\s+\d$")
SPLIT = re.compile(r"\s+[-–—]\s+")


@dataclass
class Entry:
    path: str
    size: int
    ext: str
    kind: str  # track | mix | sample | sidecar | other
    collection: str = ""
    catno: str = ""
    release: str = ""
    year: str = ""
    artist: str = ""
    title: str = ""
    mix: str = ""
    key: str = ""  # normalised artist|title|mix, for cross-referencing
    notes: str = ""


def norm(text: str) -> str:
    """Normalise for comparison: fold case, accents, punctuation and spacing."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    text = text.replace("&", " and ")
    text = re.sub(r"['_\u2019\u2018`]", "", text)
    text = re.sub(r"\b(feat|ft|featuring)\b\.?", "feat", text)
    text = re.sub(r"\bvs\b\.?", "vs", text)
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def make_key(artist: str, title: str, mix: str) -> str:
    mix_n = norm(mix)
    if mix_n in {"original", "original mix", "original version", ""}:
        mix_n = "original"
    return f"{norm(artist)}|{norm(title)}|{mix_n}"


def split_name(stem: str) -> tuple[str, str, str, str]:
    """Split a file stem into (artist, title, mix, notes)."""
    notes = []
    stem = re.sub(r"[\u200b-\u200f\u2060\ufeff]", "", stem).strip()
    # "... - 12 Inch Thumpers" / "... - Tidy Two": a label name tacked on the end
    stem = re.sub(r"\s+-\s+(12 Inch Thumpers|Digital Thumpers|Tidy Two|Tidy Trax|Tidy)$", "", stem)
    stem = re.sub(r"\s+(WARPED\s*X?NOISE|WARPEX|WARPE|WARP)\b.*$", "", stem)
    if DUP_SUFFIX.search(stem) and not YEAR.search(stem[-5:]):
        base = DUP_SUFFIX.sub("", stem)
        if base.endswith(")") or base.endswith("]"):
            stem, _ = base, notes.append("duplicate-suffix")
    stem = TRACK_NO.sub("", stem) if SPLIT.search(TRACK_NO.sub("", stem)) else stem
    parts = SPLIT.split(stem)
    if len(parts) == 1:
        artist, rest = "", parts[0]
        notes.append("no-artist-separator")
    else:
        artist, rest = parts[0], " - ".join(parts[1:])
    m = TRAILING_PARENS.match(rest)
    title, mix = (m["title"], m["mix"]) if m else (rest, "")
    return artist.strip(), title.strip(), mix.strip(), ",".join(notes)


def classify(path: PurePosixPath, size: int) -> str:
    name, ext = path.name, path.suffix.lower()
    if name.startswith("._") or name == ".DS_Store":
        return "sidecar"
    if ext not in AUDIO_EXT:
        return "other"
    lowered = [p.lower() for p in path.parts[:-1]]
    if any("sample" in p and "sampler" not in p for p in lowered):
        return "sample"
    if size >= MIX_BYTES.get(ext, 10**12):
        return "mix"
    return "track"


def parse(path_str: str, size: int) -> Entry:
    path = PurePosixPath(path_str.lstrip("./"))
    ext = path.suffix.lower()
    entry = Entry(path=str(path), size=size, ext=ext, kind=classify(path, size))
    parts = path.parts
    entry.collection = parts[1] if len(parts) > 2 else (parts[0] if len(parts) > 1 else "")
    if entry.kind not in {"track", "mix"}:
        return entry

    stem = path.stem
    for folder in reversed(parts[:-1]):
        m = CAT_FOLDER.match(folder.strip())
        if m:
            entry.catno, entry.release = m["cat"].strip(), m["rest"].strip()
            break
    for folder in parts[:-1]:
        y = YEAR.search(folder)
        if y:
            entry.year = y[1]
    if not entry.catno:
        m = CAT_FOLDER.match(stem) or SERIES_FILE.match(stem)
        if m and SPLIT.search(m["rest"]):
            entry.catno, stem = m["cat"].strip(), m["rest"].strip()

    if entry.kind == "mix":
        entry.title = stem
        return entry
    entry.artist, entry.title, entry.mix, entry.notes = split_name(stem)
    entry.key = make_key(entry.artist, entry.title, entry.mix)
    return entry


def read_listing(tsv: Path) -> Iterator[tuple[str, int]]:
    with tsv.open(encoding="utf-8", errors="replace") as fh:
        for line in fh:
            size, _mtime, path = line.rstrip("\n").split("\t", 2)
            yield path, int(size)


def build(listing: Iterable[tuple[str, int]]) -> list[Entry]:
    return [parse(path, size) for path, size in listing]


def write_csv(entries: Iterable[Entry], out: Path) -> None:
    with out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=[f.name for f in fields(Entry)])
        writer.writeheader()
        for entry in entries:
            writer.writerow(asdict(entry))
