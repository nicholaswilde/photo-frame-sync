---
name: sync-frame
description: >-
  Preview, sync, mirror, or check the last sync time for Google Photos album .zip exports to a digital photo frame USB drive with HEIC-to-JPEG conversion.
  Trigger: /sync-frame, "sync photo frame", "sync photos to usb", "dry-run photo sync", "mirror photo frame", "clean zips", "when was the last time we synced", "last sync", "last synced".
---

# Sync Photo Frame

## Overview

Runs `scripts/sync_frame.py` via `Taskfile.yml` (`uv run`), converting `.heic`/`.heif` to EXIF-oriented RGB `.jpg` and skipping already-synced files (case-insensitive). Both `Taskfile.yml` and `scripts/sync_frame.py` read `USB_DIR` from `.env` (copy `.env.example` -> `.env`, gitignored).

## Workflow

1. Confirm `.env` defines `USB_DIR` (or copy `.env.example` -> `.env`, or pass `USB_DIR=...`) and album `.zip` exists in `zips/` (or pass `ZIP_FILE=...`). Default USB path if unset: `/media/nicholas/PHOTOFRAME`.
2. Preview first:

   ```bash
   task dry-run
   # or with overrides:
   task dry-run USB_DIR=/path/to/usb ZIP_FILE=zips/album.zip QUALITY=90
   ```

3. Sync new photos:

   ```bash
   task sync
   ```

4. Mirror album (deletes stale `.jpg`/`.jpeg`/`.png` on USB absent from zip — confirm with user before running):

   ```bash
   task sync:mirror
   ```

5. Optional cleanup of local zips (preserves `zips/.gitkeep`):

   ```bash
   task clean:zips
   ```

## Check Last Sync

When asked when the photo frame was last synced, check sources in order and stop
at the first hit:

1. **Latest `.zip` in `zips/` (primary)**:

   ```bash
   stat -c '%Y %y %n' zips/*.zip 2>/dev/null | sort -rn | head -n 1
   ```

   Return the local date, time, and filename of the newest `.zip`.

2. **Fallback 1 — `.last-sync` timestamp file** (when `zips/` has no `.zip`,
   e.g., after `task clean:zips`):

   ```bash
   cat .last-sync 2>/dev/null
   ```

   Written by `scripts/sync_frame.py` on every successful non-dry-run sync
   (gitignored, ISO 8601 local timestamp). If present and non-empty, return its
   date and time and note it came from `.last-sync`.

3. **Fallback 2 — Mounted `USB_DIR` newest photo** (when neither `zips/*.zip`
   nor `.last-sync` exists):

   - Resolve `USB_DIR` from `.env`, default `/media/nicholas/PHOTOFRAME`, or
     `task detect-usb -- --path-only`.

   - If `USB_DIR` exists and is mounted (`mountpoint -q "$USB_DIR"` or
     non-empty), find the newest top-level synced image (`sync_frame.py` writes
     files with wall-clock mtime):

     ```bash
     fd -d 1 -t f -e jpg -e jpeg -e png -i -I . "$USB_DIR" \
       -X stat -c '%Y %y %n' | sort -rn | head -n 1
     ```

   - Return the local date, time, and filename, noting it came from the mounted
     USB drive (reflects the last sync that added or converted at least one
     photo).

4. **Fallback 3 — `zips/` directory mtime** (when no `.zip`, `.last-sync`, or
   mounted USB photos exist):

   ```bash
   stat -c '%Y %y %n' zips zips/.gitkeep
   ```

   - If `zips/` mtime is newer than `zips/.gitkeep`, report it as an
     approximate upper bound (last time a `.zip` was added to or cleaned from
     `zips/`), noting no `.zip`, `.last-sync`, or mounted USB drive was
     available to confirm exact sync time.

   - Otherwise state no local sync record is available and suggest attaching the
     USB drive (`task detect-usb`).

## Verification & Hygiene

- Run tests after script changes (TDD: update `tests/test_sync_frame.py` first): `task test` (`rtk test uv run pytest -v tests/`) or `task test:coverage`.
- Never commit `.env`, `.last-sync`, `zips/*.zip`, or personal photos.
- When committing issue fixes, include `Fixes #<number>` in commit message.
