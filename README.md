# :framed_picture: Photo Frame Sync :arrows_counterclockwise:

[![task](https://img.shields.io/badge/Task-Enabled-brightgreen?style=for-the-badge&logo=task&logoColor=white)](https://taskfile.dev/#/)
[![CI](https://img.shields.io/github/actions/workflow/status/nicholaswilde/photo-frame-sync/ci.yml?branch=main&style=for-the-badge&logo=githubactions&logoColor=white)](https://github.com/nicholaswilde/photo-frame-sync/actions/workflows/ci.yml)
[![Coverage Status](https://img.shields.io/coverallsCoverage/github/nicholaswilde/photo-frame-sync?branch=main&style=for-the-badge&logo=coveralls)](https://coveralls.io/github/nicholaswilde/photo-frame-sync?branch=main)

Syncs a Google Photos album `.zip` export to a digital photo frame USB drive,
converting `.heic`/`.heif` images to EXIF-oriented `.jpg` files and skipping
photos already on the drive.

## :sparkles: Features

- **Direct USB Sync**: Extracts `.jpg`, `.jpeg`, and `.png` images directly
  from downloaded Google Photos `.zip` archives.
- **HEIC/HEIF Conversion**: Converts `.heic` and `.heif` images to
  EXIF-oriented RGB `.jpg` files with configurable JPEG quality.
- **Incremental Copies**: Skips files already on the destination drive
  (case-insensitive) and ignores macOS/hidden entries (`.DS_Store`, `._*`).
- **`.env` Path Mapping**: Reads `USB_DIR` from `.env` across `Taskfile.yml`
  and `scripts/sync_frame.py`.
- **Dry-Run & Mirror Modes**: Preview changes before writing (`task dry-run`)
  or delete stale photos on the drive (`task sync:mirror`).

## :clipboard: Prerequisites

- Python 3.11+ (managed via `uv`)
- [uv](https://docs.astral.sh/uv/)
- [Task](https://taskfile.dev/)

## :gear: Setup

Install dependencies, detect or guess your USB path, and initialize `.env`:

```bash
task setup
task detect-usb
cp .env.example .env
```

Edit `.env` to map `USB_DIR` to your mounted photo frame drive:

```dotenv
# Path to mounted digital photo frame USB drive
USB_DIR=/media/nicholas/PHOTOFRAME
```

`USB_DIR` resolves in order: CLI argument > `USB_DIR` environment variable >
`.env` (current directory, then repo root) > `Taskfile.yml` default.

> [!NOTE]
> `.env` and `zips/*.zip` are gitignored so personal paths and album archives
> stay local. Only `zips/.gitkeep` is tracked.

## :rocket: Usage

1. Download your Google Photos album `.zip` and drop it into `zips/`.
2. Mount your photo frame USB drive at the `USB_DIR` path configured in `.env`.
3. Preview changes before writing:

```bash
task dry-run
```

4. Sync new photos to the USB drive:

```bash
task sync
```

### :wrench: Common Overrides

```bash
# Use a custom USB mount path, zip file, or JPEG quality
task sync USB_DIR=/mnt/photoframe ZIP_FILE=zips/album.zip QUALITY=95

# Mirror the album (deletes photos on USB not present in the zip)
task sync:mirror

# Clear downloaded zip archives from zips/
task clean:zips
```

### :keyboard: Command Line Interface

Run the CLI directly with `uv run`:

```bash
# Uses USB_DIR from environment or .env
uv run sync-frame zips/album.zip --dry-run

# Or pass usb_dir explicitly
uv run sync-frame zips/album.zip /mnt/photoframe --quality 90
```

#### Available Arguments

| Argument | Description | Default |
| :--- | :--- | :--- |
| `zip_path` | Path to Google Photos `.zip` file | Required |
| `usb_dir` | Mounted USB drive directory | `USB_DIR` env/`.env` |
| `--dry-run` | Preview changes without writing | `false` |
| `--delete` | Delete USB photos absent from zip | `false` |
| `--quality` | JPEG quality for HEIC conversion | `90` |

## :test_tube: Testing

This project follows **Test-Driven Development (TDD)** (`Red -> Green ->
Refactor`). Write or update failing tests in `tests/` using `tmp_path` and
synthetic in-memory image bytes before editing `scripts/`.

Run the test suite with:

```bash
task test
```

### :bar_chart: Coverage

Generate a terminal and XML coverage report (90% minimum `fail_under` gate
enforced in `pyproject.toml` and CI):

```bash
task test:coverage
```

## :hammer_and_wrench: Available Tasks

- `task setup` — Install dependencies and sync virtual environment.
- `task lock` — Update `uv.lock` from `pyproject.toml`.
- `task detect-usb` — Detect mounted USB drives or guess `USB_DIR`.
- `task dry-run` — Preview sync changes without writing to the USB drive.
- `task sync` — Copy and convert new photos to the USB drive.
- `task sync:mirror` — Sync photos and delete USB files absent from the zip.
- `task clean:zips` — Remove all zip files from `zips/` (keeps `.gitkeep`).
- `task test` — Run all tests.
- `task test:coverage` — Run tests with coverage report and 90% gate.
- `task release` — Validate, bump version, tag, and push atomically.
- `task release:summary` — Generate changelog and update GitHub release.

## :handshake: Contributing

Follow the TDD workflow, keep `task test:coverage` passing, and open a pull
request. Include `Fixes #<number>` in commit messages when resolving issues.

## :balance_scale: License

​[Apache License 2.0](LICENSE)

## :writing_hand: Author

​This project was started in 2026 by [Nicholas Wilde][1].

[1]: <https://github.com/nicholaswilde/>
