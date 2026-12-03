# dj-library

Pipeline for rebuilding a DJ collection as tagged, normalised AIFFs, built from
untouched masters, and for adding new tracks the same way.

Status: early. `djlib.inventory` parses a file listing of the masters, `djlib.musicbrainz` and `djlib.discogs` download label discographies, and `djlib.match` picks the original release for each track. The CLI commands are still stubs.

## Goal

- Every track as AIFF with complete, correct metadata and high-quality artwork.
- Metadata matches the **original release**, never a compilation or best-of.
- A label-first folder hierarchy that is easy to browse in djay Pro.
- Masters stay untouched. Processing only ever happens to a copy.
- One command to bring a new track in to the same standard.

## Sources

| Source | Format today | Master | Notes |
|---|---|---|---|
| Label archives (USB and HDD collections) | WAV, in label and release folders, no tags | The WAVs, left where they are | Includes promo mixes and live sets, which are kept so each label set stays complete |
| Beatport purchases | MP3 | AIFF, re-downloaded in one batch | A master copy is kept alongside the processed copy |
| Disk image of a failed USB | Raw image | The image, read-only | Only copy. Back up and checksum before mounting |

## Two sets, always

1. **Masters**: untouched WAV or AIFF. Read-only to this project.
2. **Library**: AIFF, tagged, with artwork, normalised. This is what gets mixed
   from and what syncs to iCloud Drive.

## Pipeline

1. `inventory` scans the masters: path, size, duration, PCM hash. Skips macOS
   `._` sidecar files.
2. `convert` turns WAV into AIFF, keeping bit depth and sample rate, then checks
   the decoded PCM hash matches the source.
3. `match` finds the original release. Sources are tried in order (Beatport,
   Discogs, MusicBrainz, label sites, then folder and file names) and each
   candidate is scored. Anything under the threshold goes to review.
4. `tag` writes the tags and embeds artwork (original sleeve, 1000 px minimum).
5. `organise` files the result:

   ```
   Label/
     [CAT001] Artist - Release Title/
       01 Artist - Title (Mix).aiff
   ```

6. `normalise` runs Platinum Notes over the library copy. Continuous mixes and
   live sets are skipped.
7. `review` lists what needs a human: low-confidence matches, tracks with no
   match anywhere, same-folder duplicates, missing artwork.
8. `intake` runs a new track through all of the above.

## Rules

- Never write to, move or delete a master.
- A label archive set (a USB stick or hard drive holding a label's whole back
  catalogue) is never a track's release. Tracks are tagged with the release they
  first came out on; one found only in an archive set goes to review.
- Duplicates across different drives or releases are left alone. Only
  same-folder duplicates are flagged, and only for review.
- Every track's release is decided from all the evidence together: the label
  catalogues, a Discogs search for the track's original, the Beatport page for a
  purchase (only when its title and mix match the file), and the file's own tags.
  The earliest original release wins; if the track first appeared on a
  compilation, that compilation is its release. Missing catalogue numbers and
  distributor-only labels are filled from the other sources. Only a track with no
  evidence at all goes to review.
- Purchases are prepared as a single batch list and are always confirmed by a
  person before anything is bought.

## Later, out of scope here

- Cue points and beat grids in djay Pro.

## Setup

```
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
cp config.example.toml config.toml   # then edit; config.toml is git-ignored
djlib --help
```

API tokens are read from environment variables named in `config.toml`. They
are never stored in the repo.

## Tag normalisation (scripts/meta)

Run in order beside the library: `audit.py` (dump every tag), `analyze.py` (BPM from the audio, two
segments), `normalise.py` (plan: one genre from a fixed list, BPM, Camelot key, comment
`key - Energy n | label | catno`, artist spellings and separators, junk frames removed), `write.py`
(apply; cue-point and beat-grid frames are checked untouched), `art.py` (fill missing cover art).
Keys are only ever taken from Mixed In Key tags: Beatport keys and the built-in key estimate each
agreed with Mixed In Key on about 40% of tracks, so neither is written.
