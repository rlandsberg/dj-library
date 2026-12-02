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
- Promos and unreleased tracks with no match get the best tags available from
  their folder and file names and are queued for review.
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
