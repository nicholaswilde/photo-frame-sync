---
name: sync-frame
description: >-
  Preview, sync, or mirror Google Photos album .zip exports to a digital photo frame USB drive with HEIC-to-JPEG conversion.
  Trigger: /sync-frame, "sync photo frame", "sync photos to usb", "dry-run photo sync", "mirror photo frame", "clean zips".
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

## Verification & Hygiene

- Run tests after script changes (TDD: update `tests/test_sync_frame.py` first): `task test` (`rtk test uv run pytest -v tests/`) or `task test:coverage`.
- Never commit `.env`, `zips/*.zip`, or personal photos.
- When committing issue fixes, include `Fixes #<number>` in commit message.
