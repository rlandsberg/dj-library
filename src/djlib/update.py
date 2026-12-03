"""Bring an already-built library in line with a new plan.

Each changed track is rewritten from its untouched source (fresh tags and
artwork); when its path changed, the old copy is moved out of the library into
a holding folder rather than deleted. Folders left empty are moved there too.
Resumable: progress is saved every 25 tracks.

Usage: python -m djlib.update UPDATE.json SOURCE_DIR LIBRARY_DIR HOLDING_DIR [SECONDS]
"""

from __future__ import annotations

import json
import os
import sys
import time

try:
    from djlib.apply import write_one
except ImportError:  # run as a plain script next to apply.py
    from apply import write_one


def park(path: str, library: str, holding: str) -> None:
    rel = os.path.relpath(path, library)
    dest = os.path.join(holding, rel)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    if os.path.exists(dest):
        base, ext = os.path.splitext(dest)
        dest = f"{base} ({int(time.time())}){ext}"
    os.replace(path, dest)


def park_empty_dirs(library: str, holding: str) -> int:
    n = 0
    for d, _subs, _files in sorted(os.walk(library), key=lambda x: -x[0].count(os.sep)):
        if d == library:
            continue
        left = [e for e in os.listdir(d) if e != ".DS_Store"]
        if not left:
            for e in os.listdir(d):
                park(os.path.join(d, e), library, holding)
            park(d, library, holding)
            n += 1
    return n


def main() -> None:
    upd_path, src_root, lib_root, holding = sys.argv[1:5]
    budget = float(sys.argv[5]) if len(sys.argv) > 5 else 140
    upd = json.load(open(upd_path))
    log_path = os.path.join(os.path.dirname(upd_path), "update_log.json")
    log = json.load(open(log_path)) if os.path.exists(log_path) else {}
    t0 = time.time()
    counts: dict[str, int] = {}
    for name, p in upd.items():
        if log.get(name, {}).get("ok"):
            continue
        if time.time() - t0 > budget:
            break
        try:
            old = os.path.join(lib_root, p["old_path"]) if p.get("old_path") else ""
            if p["action"] == "remove":
                if old and os.path.exists(old):
                    park(old, lib_root, holding)
            else:
                new = os.path.join(lib_root, p["path"])
                if old and old != new and os.path.exists(new):
                    raise RuntimeError("new path already taken")
                write_one(os.path.join(src_root, name), new, p)
                if old and old != new and os.path.exists(old):
                    park(old, lib_root, holding)
            log[name] = {"ok": True, "action": p["action"]}
            counts[p["action"]] = counts.get(p["action"], 0) + 1
        except Exception as e:
            log[name] = {"ok": False, "error": str(e)[:200]}
            counts["failed"] = counts.get("failed", 0) + 1
        if sum(counts.values()) % 25 == 0:
            json.dump(log, open(log_path, "w"))
    json.dump(log, open(log_path, "w"))
    done = sum(1 for v in log.values() if v.get("ok"))
    emptied = park_empty_dirs(lib_root, holding) if done == len(upd) else 0
    print(f"this run {counts}; done {done} of {len(upd)}; failed "
          f"{sum(1 for v in log.values() if not v.get('ok'))}; empty folders parked {emptied}; {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
