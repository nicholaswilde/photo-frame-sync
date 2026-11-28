# Agent Skills Catalog

Catalog of custom Antigravity agent skills available in `photo-frame-sync`.

| Skill | Description | Task / Command |
|---|---|---|
| [`detect-usb`](skills/detect-usb/SKILL.md) | Detect mounted USB drives or compute a best-guess `USB_DIR` mount path when no drive is attached. | `task detect-usb` / `uv run detect-usb` |
| [`sync-frame`](skills/sync-frame/SKILL.md) | Preview, sync, or mirror Google Photos album `.zip` exports to a digital photo frame USB drive with HEIC-to-JPEG conversion. | `task dry-run` / `task sync` / `task sync:mirror` |
