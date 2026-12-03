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
    r"global hard dance|platinum|keep it tidy|stream|sets & reps|gym jams|sampler|annual|yearbook|in the mix)\b"
    r"|\b\d{3}$", re.I)
ARCHIVE_CATNO = re.compile(r"TIDYBOYSHD|HDD|USB", re.I)
# Catalogue-number suffixes for promos and CD issues of a vinyl release.
SECONDARY_SUFFIX = re.compile(r"(PR|PROMO|CD|CDS|DJ|PD)$")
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
    stem = re.sub(r"[\u200b-\u200f\u2060\ufeff]", "", stem)
    stem = re.sub(r"\s+\(\d\)$", "", stem)
    stem = re.sub(r"(?<=\))\s+\d$", "", stem)
    stem = re.sub(r"^[A-Z]{1,5}\d+[A-Z0-9]*\s+-\s+(?=.+\s-\s)", "", stem)
    stem = re.sub(r"(?<=\w)_(?=[st]\b)", "'", stem)
    stem = re.sub(r"_(?=\s|$|\()", "?", stem)
    stem = re.sub(r"\s{2,}", " ", stem).strip()
    if stem.count("(") > stem.count(")"):  # name cut off inside the mix: "Samba (tenpm R"
        stem = stem.rstrip(" .-") + ")"
    return stem


def tidy_mix(mix: str) -> str:
    low = mix.strip().lower()
    if len(low) >= 2 and "original mix".startswith(low):  # cut-off "Or", "Origina", "Original"
        return "Original Mix"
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


ARCHIVE_LABELS = {"hard drive", "hard drive (3)"}


def move_feat(artist: str, title: str) -> tuple[str, str]:
    """Move "feat. X" out of a title and into the artist credit.

    "Gareth Emery, Christina Novelli" + "Concrete Angel feat. Christina Novelli"
    becomes "Gareth Emery feat. Christina Novelli" + "Concrete Angel".
    """
    m = re.search(r"\s+(?:feat\.?|ft\.?|featuring)\s+(.+?)$", title, re.I)
    if not m:
        return artist, title
    guest = m.group(1).strip()
    title = title[:m.start()].strip()
    names = [a.strip() for a in artist.split(",")]
    main = [a for a in names if a.lower() != guest.lower()] or names
    if re.search(r"\b(feat|ft|featuring)\b", artist, re.I):
        return artist, title
    return f"{', '.join(main)} feat. {guest}", title


ARCHIVE_RELEASE = re.compile(r"\b(usb|hdd|hard ?drive|complete .*collection|vicious circle collection)\b", re.I)


def is_archive_release(c: dict) -> bool:
    return bool(ARCHIVE_RELEASE.search(c.get("release") or "")) or \
        bool(re.search(r"USB|HDD|TIDYBOYSHD", c.get("catno") or "", re.I)) or \
        (c.get("label") or "").lower() in ARCHIVE_LABELS


def clean_release(release: str, artist: str) -> str:
    """Tidy a release name taken from a folder: underscores for apostrophes, a
    leading "Artist - " and ':' separators."""
    from .inventory import norm
    r = re.sub(r"[\u200b-\u200f\u2060\ufeff]", "", release or "")
    r = re.sub(r"(?<=\w)_(?=[st]\b)", "'", r)
    parts = re.split(r"\s+[-\u2013\u2014]\s+", r, maxsplit=1)
    if len(parts) == 2 and artist and norm(parts[0]) == norm(artist):
        r = parts[1]
    r = re.sub(r"\s*:\s*", " / ", r)
    return re.sub(r"\s{2,}", " ", r).strip(" -")


def looks_compilation(c: dict) -> bool:
    return bool(c.get("compilation")) or (c.get("label") or "").lower() in ARCHIVE_LABELS or bool(COMPILATION.search(c.get("release") or "")) \
        or bool(ARCHIVE_CATNO.search(c.get("catno") or ""))


def plan(filename_stem: str, existing: dict, candidates: list[dict]) -> Plan:
    """Choose the release for a track from every piece of evidence available.

    ``existing``: tags already in the file (artist title album label cat date orig albumartist).
    ``candidates``: release candidates, each with label, catno, release, date, source and
    optionally release_artist, ref and compilation. Sources include the label-catalogue
    match, a Discogs search for the track's original, the Beatport page for a purchase,
    and the file's own tags (added here).

    The earliest-dated original release wins. If every candidate is a compilation, the
    earliest compilation is the track's first appearance and is used. Gaps (catalogue
    number, label) are filled from other candidates for the same release. Only a track
    with no evidence at all is flagged for review.
    """
    artist, title, mix, _ = split_name(clean_stem(filename_stem))
    artist, title = move_feat(artist, title)
    mix = tidy_mix(mix) if mix else "Original Mix"
    # A source whose running time matched the file names the recording properly:
    # use its title and mix (file names are often cut short or misspelled).
    named = next((c for c in candidates if c and c.get("duration_confirmed") and c.get("title")), None)
    if named:
        n_artist, n_title = move_feat(named.get("artists") or artist, named["title"].strip())
        if " feat. " in n_artist and " feat. " not in artist:
            artist = n_artist
        if not artist:
            artist = named.get("artists") or artist
        title = n_title
        mix = tidy_mix(named.get("mix") or mix)
    ex_years = [y for y in (year(existing.get("date", "")), year(existing.get("orig", ""))) if y]
    own = dict(label=existing.get("label", ""), catno=existing.get("cat", ""), release=existing.get("album", ""),
               date=str(min(ex_years)) if ex_years else "", release_artist=existing.get("albumartist", ""),
               source="existing tags")
    pool = [c for c in candidates if c and (c.get("release") or c.get("catno"))]
    if own["release"] or own["catno"]:
        pool.append(own)
    flags: list[str] = []
    if not pool:
        flags.append("no release information from any source")
        p = Plan(artist, title, mix, "", "", "", "", artist, "none", flags=flags)
        return p

    def key(c: dict) -> tuple:
        return (is_archive_release(c), looks_compilation(c), year(c.get("date", "")) or 9999,
                0 if c.get("source") != "existing tags" else 1)

    # A release from any outside source (label catalogue, Beatport, Discogs,
    # MusicBrainz, the label's own archive) always beats the file's own tags,
    # which earlier taggers wrote and often got wrong. The file's tags only fill
    # gaps (a date or catalogue number) for the same release.
    outside = [c for c in pool if c.get("source") != "existing tags"]
    released = [c for c in outside if not is_archive_release(c)]
    best = min(released or outside or pool, key=key)
    same = [c for c in pool if c is not best and (
        cat_base(c.get("catno", "")) == cat_base(best.get("catno", "")) and best.get("catno")
        or (c.get("release", "").lower() == best.get("release", "").lower()
            and year(c.get("date", "")) == year(best.get("date", ""))))]
    catno = best.get("catno", "")
    for c in same:
        catno = choose_catno(c.get("catno", ""), catno) if catno else c.get("catno", "")
    catno = choose_catno(existing.get("cat", ""), catno) if catno else catfmt(catno)
    if catno.lower() == "none":
        catno = ""
    label = best.get("label", "")
    if not label or label.lower() in DISTRIBUTORS:
        label = next((c["label"] for c in same + pool if c.get("label") and c["label"].lower() not in DISTRIBUTORS), label)
    date = best.get("date", "")
    for c in same:
        if len(c.get("date") or "") > len(date) and year(c.get("date", "")) == year(date):
            date = c["date"]
    if not named and best.get("mix") and best.get("duration_confirmed"):
        mix = tidy_mix(best["mix"])  # name the version the way the original release does
    release = clean_release(best.get("release", ""), artist)
    if is_archive_release(best):
        # Only the label's own archive has this track (unreleased, or never sold on
        # its own): file it under the label as a release of its own, never under
        # the archive set's name.
        release, catno = title, ""
    p = Plan(artist, title, mix, label, catfmt(catno), release, date,
             best.get("release_artist") or artist, best.get("source", ""), best.get("ref", ""))
    p.first_on_compilation = looks_compilation(best)  # type: ignore[attr-defined]
    p.flags = flags
    return p


def _sim(a: str, b: str) -> float:
    from difflib import SequenceMatcher
    return SequenceMatcher(None, a, b).ratio()


def same_recording(file_title: str, file_mix: str, file_len: float,
                   other_title: str, other_mix: str, other_len: float | None) -> bool:
    """Does another source's track describe the same recording as this file?

    Running time is the strongest evidence: two different mixes are rarely the
    same length to the second. With lengths within 2 s, the titles only need to
    be close (file names are often cut short or spelled differently) and the mix
    names only loosely alike. Without a length to compare, titles and mixes must
    agree closely. A length more than 5 s apart is always a different version.
    """
    from .discogs import strip_feat
    from .inventory import norm
    from .match import mix_key

    ft, ot = norm(strip_feat(file_title)), norm(strip_feat(other_title))
    fm, om = mix_key(file_mix or "Original Mix"), mix_key(other_mix or "Original Mix")
    full = {"original", "extended", "extended version", "original extended"}
    title_close = ft == ot or _sim(ft, ot) >= 0.75 or (len(ft) >= 6 and ot.startswith(ft)) or \
        (len(ot) >= 4 and ft.endswith(" " + ot))
    mix_close = fm == om or (fm in full and om in full) or _sim(fm, om) >= 0.6 or \
        (len(fm) >= 4 and om.startswith(fm)) or (len(om) >= 4 and fm.startswith(om))
    if other_len:
        gap = abs(other_len - file_len)
        if gap > 5:
            return False
        if gap <= 2:
            return title_close
    return title_close and mix_close and (ft == ot or _sim(ft, ot) >= 0.9)


# Names that are the same label. Keys are compared case-insensitively.
LABEL_ALIASES = {
    "12 inch thumpers records": "12 Inch Thumpers",
    "armada music albums": "Armada Music", "armada music bundles": "Armada Music",
    "armada digital": "Armada Music",
    "tidy": "Tidy Trax", "tidy trax (imprint)": "Tidy Trax",
    "untidy": "Untidy Trax",
    "tidy two (imprint)": "Tidy Two",
    "synapse (tidy trax)": "Synapse",
    "vicious circle": "Vicious Circle Recordings",
    "vicious circle: hard house radio": "Vicious Circle Recordings",
    "tdv": "TdV Records", "tdv records": "TdV Records",
    "riot! digital": "Riot! Recordings",
    "flashpoint digital": "Flashpoint Records",
    "ultra records, llc": "Ultra",
    "north sea records, a devision of north-sea-music.com": "North Sea Music",
    "slam!": "SLAM!",
    "glamzoo ltd": "Glamzoo",
}
# Never a release's label: distributors, and the label Beatport gives the Tidy Boys HDD archive.
NOT_A_LABEL = {"glamzoo", "hard drive", "distrokid"}


def normalize_label(name: str, known: dict[str, int] | None = None) -> str:
    """One name per label.

    Applies the alias table, drops Discogs/Beatport qualifiers such as
    "(Armada)", "(imprint)" or "(3)", folds "Not On Label (...)" together, and,
    given ``known`` (label -> track count across the library), merges a name with
    a variant that differs only by a trailing Records / Recordings / Ltd,
    keeping whichever variant is used more.
    """
    n = re.sub(r"\s+", " ", (name or "").strip())
    if n.lower().startswith("not on label"):
        return "Not On Label"
    n = re.sub(r"\s*\((?:\d+|armada|imprint)\)$", "", n, flags=re.I)
    n = LABEL_ALIASES.get(n.lower(), n)
    if known:
        base = re.sub(r"\s+(records|recordings|ltd\.?|limited)$", "", n, flags=re.I).lower()
        variants = [k for k in known
                    if re.sub(r"\s+(records|recordings|ltd\.?|limited)$", "", k, flags=re.I).lower() == base]
        if variants:
            n = max(variants, key=lambda k: (known[k], k == n))
            n = LABEL_ALIASES.get(n.lower(), n)
    return n


def same_artist(file_artist: str, other_artists: str) -> bool:
    """At least one credited artist in common (spelling differences allowed)."""
    from .inventory import norm
    split = re.compile(r"\s*(?:,|&|\band\b|\bvs\.?|\bfeat\.?|\bft\.?|\bmeets\b|\bpres\.?|\bpresents\b|\bwith\b)\s*", re.I)
    a = [norm(x) for x in split.split(file_artist or "") if norm(x)]
    b = [norm(x) for x in split.split(other_artists or "") if norm(x)]
    if not a or not b:
        return True
    return any(x == y or _sim(x, y) >= 0.8 or (len(x) >= 4 and (x in y or y in x)) for x in a for y in b)
