import argparse
import io
import os
import zipfile
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageOps
from pillow_heif import register_heif_opener

register_heif_opener()

SUPPORTED_DIRECT = {".jpg", ".jpeg", ".png"}
HEIC_EXTS = {".heic", ".heif"}
LAST_SYNC_FILE = Path(__file__).resolve().parent.parent / ".last-sync"


def resolve_usb_dir(
  cli_usb_dir: Path | None = None,
  env_path: Path | None = None,
) -> Path | None:
  """Resolve USB directory from CLI arg, USB_DIR env var, or .env file."""
  if cli_usb_dir is not None:
    return cli_usb_dir

  env_val = os.environ.get("USB_DIR", "").strip()
  if env_val:
    return Path(env_val).expanduser()

  candidates = (
    [env_path]
    if env_path is not None
    else [Path(".env"), Path(__file__).resolve().parent.parent / ".env"]
  )
  for path in candidates:
    if not path.is_file():
      continue
    for raw_line in path.read_text(encoding="utf-8").splitlines():
      line = raw_line.strip()
      if not line or line.startswith("#"):
        continue
      if line.startswith("export "):
        line = line[len("export "):].strip()
      key, sep, val = line.partition("=")
      if not sep or key.strip() != "USB_DIR":
        continue
      val = val.strip()
      if len(val) >= 2 and val[0] == val[-1] and val[0] in {"'", '"'}:
        val = val[1:-1]
      else:
        # ponytail: strips inline # comments only on unquoted values -> swap to python-dotenv if full dotenv expansion needed
        val = val.split("#", 1)[0].strip()
      if val:
        return Path(val).expanduser()
  return None


def target_filename(member_name: str) -> str | None:
  path = Path(member_name)
  if path.name.startswith(".") or path.name.startswith("._"):
    return None

  ext = path.suffix.lower()
  if ext in HEIC_EXTS:
    return f"{path.stem}.jpg"
  if ext in SUPPORTED_DIRECT:
    return path.name
  return None


def sync_photos(
  zip_path: Path,
  usb_dir: Path,
  dry_run: bool = False,
  delete: bool = False,
  quality: int = 90,
  last_sync_path: Path | None = None,
) -> None:
  if not zip_path.is_file():
    raise FileNotFoundError(f"Zip file not found: {zip_path}")
  if not usb_dir.is_dir():
    raise NotADirectoryError(f"USB directory not found: {usb_dir}")

  existing_files = {
    p.name.lower(): p for p in usb_dir.iterdir() if p.is_file()
  }
  expected_files: set[str] = set()

  added = 0
  converted = 0
  skipped = 0

  with zipfile.ZipFile(zip_path, "r") as zf:
    for info in zf.infolist():
      if info.is_dir():
        continue

      out_name = target_filename(info.filename)
      if not out_name:
        continue

      expected_files.add(out_name.lower())
      dest_path = usb_dir / out_name

      if out_name.lower() in existing_files:
        skipped += 1
        continue

      ext = Path(info.filename).suffix.lower()
      if ext in HEIC_EXTS:
        print(f"[CONVERT] {info.filename} -> {out_name}")
        if not dry_run:
          with zf.open(info) as src:
            img = Image.open(io.BytesIO(src.read()))
            img = ImageOps.exif_transpose(img).convert("RGB")
            img.save(dest_path, format="JPEG", quality=quality)
        converted += 1
      else:
        print(f"[COPY]    {info.filename} -> {out_name}")
        if not dry_run:
          with zf.open(info) as src, open(dest_path, "wb") as dst:
            dst.write(src.read())
        added += 1

  removed = 0
  if delete:
    for lower_name, path in existing_files.items():
      if (
        lower_name not in expected_files
        and path.suffix.lower() in SUPPORTED_DIRECT
      ):
        print(f"[DELETE]  {path.name}")
        if not dry_run:
          path.unlink()
        removed += 1

  if not dry_run and last_sync_path is not None:
    timestamp = datetime.now().astimezone().isoformat(timespec="seconds")
    last_sync_path.write_text(f"{timestamp}\n", encoding="utf-8")

  mode = " (DRY RUN)" if dry_run else ""
  print(
    f"\nDone{mode}: {added} copied, {converted} converted, "
    f"{skipped} skipped, {removed} deleted."
  )


def main() -> None:
  parser = argparse.ArgumentParser(
    description="Sync a Google Photos album zip to a USB photo frame drive."
  )
  parser.add_argument(
    "zip_path", type=Path, help="Path to Google Photos .zip file"
  )
  parser.add_argument(
    "usb_dir",
    nargs="?",
    type=Path,
    default=None,
    help="Path to mounted USB drive directory (defaults to USB_DIR from env or .env)",
  )
  parser.add_argument(
    "--dry-run",
    action="store_true",
    help="Preview changes without writing to USB",
  )
  parser.add_argument(
    "--delete",
    action="store_true",
    help="Remove photos on USB not present in the zip",
  )
  parser.add_argument(
    "--quality",
    type=int,
    default=90,
    help="JPEG quality for HEIC conversions (default: 90)",
  )
  args = parser.parse_args()

  usb_dir = resolve_usb_dir(args.usb_dir)
  if usb_dir is None:
    parser.error(
      "usb_dir is required (pass as argument or set USB_DIR in environment or .env)"
    )

  sync_photos(
    zip_path=args.zip_path,
    usb_dir=usb_dir,
    dry_run=args.dry_run,
    delete=args.delete,
    quality=args.quality,
    last_sync_path=LAST_SYNC_FILE,
  )


if __name__ == "__main__":
  main()
