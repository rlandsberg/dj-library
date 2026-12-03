"""Build the organised library from a plan: copy, retag, add artwork, file.

Runs on the machine that holds the files. The source folder is only ever read.
Each destination is written to a temporary name and renamed into place when it
is complete, so an interrupted run never leaves a half-written track, and a
re-run skips tracks that are already done.

Usage: python -m djlib.apply PLAN.json SOURCE_DIR DEST_DIR [SECONDS]
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import time
import urllib.request

from mutagen.id3 import APIC, ID3, TALB, TDOR, TDRC, TIT2, TPE1, TPE2, TPUB, TXXX

# Frames written by earlier taggers whose IDs proved unreliable (they often point
# at a different version or a compilation). Verified sources replace them.
STALE = ("TXXX:DISCOGS_RELEASE_ID", "TXXX:BEATPORT_RELEASE_ID", "TXXX:BEATPORT_TRACK_ID",
         "TXXX:UNIQUEFILEID", "TXXX:JUNODOWNLOAD_RELEASE_ID", "TXXX:ITUNES_TRACK_ID",
         "TXXX:ITUNES_RELEASE_ID", "TXXX:SPOTIFY_TRACK_ID", "TXXX:SPOTIFY_RELEASE_ID",
         "TXXX:MEDIATYPE", "TXXX:VINYLTRACK", "TXXX:MusicBrainz Album Id",
         "TXXX:MusicBrainz Release Group Id", "TXXX:MusicBrainz Album Release Country",
         "TIT1", "GRP1", "WPUB", "WOAF")
ART_MIN_BYTES = 60_000


def fetch_art(url: str) -> bytes | None:
    if not url:
        return None
    if "{w}x{h}" in url:
        url = url.replace("{w}x{h}", "1400x1400")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "djlib/0.0.1"})
        data = urllib.request.urlopen(req, timeout=20).read()
        return data if data[:3] == b"\xff\xd8\xff" or data[:8] == b"\x89PNG\r\n\x1a\n" else None
    except Exception:
        return None


def write_one(src: str, dst: str, p: dict) -> str:
    tmp = dst + ".part"
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copyfile(src, tmp)
    t = ID3(tmp)
    keep = sorted(k for k in t.keys() if k.startswith(("GEOB", "TKEY", "TBPM")))
    for k in STALE:
        t.delall(k)
    for k in [k for k in t.keys() if k.startswith("COMM") and "TidyTagger" in str(t[k])]:
        t.delall(k)
    t.setall("TPE1", [TPE1(encoding=3, text=p["artist"])])
    t.setall("TIT2", [TIT2(encoding=3, text=p["title"])])
    t.setall("TALB", [TALB(encoding=3, text=p["album"] or p["title"])])
    if p.get("albumartist"):
        t.setall("TPE2", [TPE2(encoding=3, text=p["albumartist"])])
    if p.get("label"):
        t.setall("TPUB", [TPUB(encoding=3, text=p["label"])])
    if p.get("date"):
        t.setall("TDRC", [TDRC(encoding=3, text=p["date"])])
        t.setall("TDOR", [TDOR(encoding=3, text=p["date"])])
    t.delall("TXXX:CATALOGNUMBER")
    if p.get("cat"):
        t.add(TXXX(encoding=3, desc="CATALOGNUMBER", text=p["cat"]))
    t.delall("TXXX:DJLIB_SOURCE")
    t.add(TXXX(encoding=3, desc="DJLIB_SOURCE", text=p.get("ref") or p.get("basis", "")))
    art_note = "kept"
    current = max([len(f.data) for k, f in t.items() if k.startswith("APIC")] or [0])
    art = fetch_art(p.get("image", ""))
    if art and len(art) > max(current, ART_MIN_BYTES // 2):
        t.delall("APIC")
        mime = "image/png" if art[:4] == b"\x89PNG" else "image/jpeg"
        t.add(APIC(encoding=3, mime=mime, type=3, desc="Cover", data=art))
        art_note = "replaced"
    elif not current:
        art_note = "none"
    version = 3 if (p.get("id3") or [2, 4])[1] == 3 else 4
    t.save(tmp, v2_version=version)
    after = ID3(tmp)
    lost = [k for k in keep if k not in after]
    if lost:
        os.remove(tmp)
        raise RuntimeError(f"would lose frames {lost}")
    os.replace(tmp, dst)
    return art_note


def main() -> None:
    plan_path, src_root, dst_root = sys.argv[1:4]
    budget = float(sys.argv[4]) if len(sys.argv) > 4 else 160
    plans = json.load(open(plan_path))
    log_path = os.path.join(os.path.dirname(plan_path), "apply_log.json")
    log = json.load(open(log_path)) if os.path.exists(log_path) else {}
    t0 = time.time()
    counts: dict[str, int] = {}
    for name, p in plans.items():
        if log.get(name, {}).get("ok"):
            continue
        if time.time() - t0 > budget:
            break
        dst = os.path.join(dst_root, p["path"])
        try:
            if p["path"].startswith("_duplicates/"):
                log[name] = {"ok": True, "skipped": "duplicate of " + p.get("duplicate_of", "")}
                continue
            if os.path.exists(dst):
                existing = ID3(dst)
                if "TXXX:DJLIB_SOURCE" in existing:  # finished by an earlier, interrupted run
                    log[name] = {"ok": True, "art": "earlier run"}
                    continue
                raise RuntimeError("destination already exists")
            if os.path.exists(dst + ".part"):
                trash = os.path.join(os.path.dirname(os.path.abspath(plan_path)), "abandoned")
                os.makedirs(trash, exist_ok=True)
                os.replace(dst + ".part", os.path.join(trash, os.path.basename(dst)))
            note = write_one(os.path.join(src_root, name), dst, p)
            log[name] = {"ok": True, "art": note}
            counts[note] = counts.get(note, 0) + 1
        except Exception as e:  # keep going; failures are listed in the log
            log[name] = {"ok": False, "error": str(e)[:200]}
            counts["failed"] = counts.get("failed", 0) + 1
        if sum(counts.values()) % 25 == 0:
            json.dump(log, open(log_path, "w"))
    json.dump(log, open(log_path, "w"))
    done = sum(1 for v in log.values() if v.get("ok"))
    print(f"this run {counts}; done {done} of {len(plans)}; failed {sum(1 for v in log.values() if not v.get('ok'))}; {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
