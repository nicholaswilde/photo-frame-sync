---
name: release
description: >-
  Automates versioning, pre-release validation, pyproject.toml and uv.lock bumping, git tagging, and atomic push using scripts/release.sh.
  Trigger: /release, "release", "cut release", "tag release", "bump version".
---

# /release [patch|minor|major|<version>]

Automates versioning, pre-release validation, tagging, and atomic push for `photo-frame-sync`.

## Description

Executes `scripts/release.sh` to:

1. Calculate the target version (`pyproject.toml` version if no tags exist yet, otherwise next `patch`, `minor`, `major`, or explicit `X.Y.Z`).
2. Verify a clean git working tree and refuse to reuse an existing tag.
3. Run pre-release checks (`task test:coverage` with 90% gate and `taplo lint pyproject.toml`).
4. Bump `version` in `pyproject.toml`, run `uv lock`, and commit `chore(release): bump version to vX.Y.Z`.
5. Pull `--rebase origin main` when on `main`, create annotated tag `vX.Y.Z`, and push commit + tag atomically (`git push --atomic origin <branch> vX.Y.Z`).
6. Pushing the tag triggers `.github/workflows/release.yml` to run tests, build `.whl`/`.tar.gz` + `checksums.txt`, and publish the GitHub Release (or trigger manually via `workflow_dispatch`).

## Rules & Version Bumping

- Always bump to a new `vX.Y.Z` tag. Never reuse, overwrite, force-move, or re-tag an existing release tag.
- Use `minor` for new features (`detect-usb`, CLI options) and `major` for breaking changes.

## Protocol

```bash
# First release (from pyproject.toml) or next patch version
task release
# or
./scripts/release.sh

# Minor, major, or explicit version
task release -- minor
task release -- major
task release -- 0.2.0
```
