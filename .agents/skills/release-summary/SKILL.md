---
name: release-summary
description: >-
  Generates categorized GitHub release notes from git logs and updates the release using scripts/release_summary.py.
  Trigger: /release-summary, "release summary", "generate release notes", "update release notes".
---

# /release-summary [range]

Generates categorized GitHub release notes from conventional commits using `scripts/release_summary.py`.

## Description

Retrieves git commit logs for the latest tag pair (or an explicit range) and formats them into:

- 🚀 **New Features** (`feat`)
- 🐛 **Bug Fixes** (`fix`)
- ✨ **Improvements** (`refactor`, `perf`, `style`)
- 📝 **Documentation** (`docs`)
- 🙏 **Special Thanks** (optional `--thanks` / `--for`)

Updates the GitHub release in-place via `gh release edit` (preserving published state unless `--draft` or `--prerelease` is passed), or creates a draft release if none exists yet.

## Protocol

1. Preview or publish release notes:

   ```bash
   # Preview notes without editing GitHub
   task release:summary -- --dry-run

   # Auto-detect latest two tags and update release
   task release:summary

   # Explicit range
   task release:summary -- v0.1.0..v0.2.0
   ```

2. Add optional **Special Thanks**:

   ```bash
   task release:summary -- --thanks "<Name>" --for "<reason>"
   task release:summary -- --thanks "Huge thanks to **<Name>** for <reason>!"
   ```
