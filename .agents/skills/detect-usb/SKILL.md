---
name: detect-usb
description: >-
  Detect mounted USB drives or compute a best-guess USB_DIR mount path for photo frame sync when no drive is attached.
  Trigger: /detect-usb, "detect usb", "find usb drive", "guess usb path", "usb mount path".
---

# Detect USB Path

## Overview

Runs `scripts/detect_usb.py` via `Taskfile.yml` (`uv run`) to inspect mounted
USB/removable block devices (`lsblk`) and common Linux mount roots (`/media`,
`/run/media`, `/mnt`), returning ranked `USB_DIR` candidates or a fallback
guess when no USB drive is currently installed.

## Workflow

1. Detect mounted USB drives or get best-guess path:

   ```bash
   task detect-usb
   # or print path only:
   task detect-usb -- --path-only
   ```

2. Review candidates:
   - If a USB drive is mounted, it ranks first as `[mounted]`.
   - If no USB drive is installed, the script ranks existing mount directories
     and falls back to `/media/$USER/PHOTOFRAME` (or `/run/media/$USER/PHOTOFRAME`).

3. Optionally update `.env` (confirm with user before modifying `.env`):

   ```bash
   task detect-usb -- --write-env
   ```

## Verification & Hygiene

- Run tests after script changes (TDD: update `tests/test_detect_usb.py` first): `task test` (`rtk test uv run pytest -v tests/`) or `task test:coverage`.
- Never commit `.env`.
- Include `Fixes #<number>` in commit messages when resolving issues.
