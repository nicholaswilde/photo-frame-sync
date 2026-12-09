import io
import sys
import zipfile
from datetime import datetime
from pathlib import Path

import pytest
from PIL import Image

from scripts.sync_frame import main, resolve_usb_dir, sync_photos, target_filename


def _make_jpeg_bytes(size: tuple[int, int] = (4, 2)) -> bytes:
  buf = io.BytesIO()
  Image.new("RGB", size, color=(200, 100, 50)).save(buf, format="JPEG")
  return buf.getvalue()


def _make_heif_bytes(size: tuple[int, int] = (4, 2)) -> bytes:
  buf = io.BytesIO()
  Image.new("RGB", size, color=(50, 100, 200)).save(buf, format="HEIF")
  return buf.getvalue()


@pytest.mark.parametrize(
  ("member", "expected"),
  [
    ("IMG_001.jpg", "IMG_001.jpg"),
    ("album/IMG_002.JPEG", "IMG_002.JPEG"),
    ("album/pic.png", "pic.png"),
    ("album/photo.HEIC", "photo.jpg"),
    ("album/photo2.heif", "photo2.jpg"),
    (".DS_Store", None),
    ("album/._IMG_001.jpg", None),
    ("album/video.mp4", None),
    ("album/metadata.json", None),
  ],
)
def test_target_filename(member: str, expected: str | None) -> None:
  assert target_filename(member) == expected


def test_sync_photos_copy_convert_and_skip(tmp_path: Path) -> None:
  zip_path = tmp_path / "album.zip"
  usb_dir = tmp_path / "usb"
  usb_dir.mkdir()
  (usb_dir / "existing.JPG").write_bytes(b"already-here")

  with zipfile.ZipFile(zip_path, "w") as zf:
    zf.writestr("album/", "")
    zf.writestr("album/existing.jpg", _make_jpeg_bytes())
    zf.writestr("album/new.png", _make_jpeg_bytes())
    zf.writestr("album/heic_shot.HEIC", _make_heif_bytes())
    zf.writestr("album/._ignored.jpg", b"junk")
    zf.writestr("album/notes.txt", b"ignored")

  sync_photos(zip_path=zip_path, usb_dir=usb_dir, quality=85)

  assert (usb_dir / "existing.JPG").read_bytes() == b"already-here"
  assert (usb_dir / "new.png").is_file()
  converted = usb_dir / "heic_shot.jpg"
  assert converted.is_file()
  with Image.open(converted) as img:
    assert img.format == "JPEG"
    assert img.mode == "RGB"


def test_sync_photos_dry_run_and_delete(tmp_path: Path) -> None:
  zip_path = tmp_path / "album.zip"
  usb_dir = tmp_path / "usb"
  usb_dir.mkdir()
  stale_img = usb_dir / "stale.jpg"
  keep_txt = usb_dir / "readme.txt"
  stale_img.write_bytes(b"old")
  keep_txt.write_text("keep")

  with zipfile.ZipFile(zip_path, "w") as zf:
    zf.writestr("fresh.jpg", _make_jpeg_bytes())

  sync_photos(zip_path=zip_path, usb_dir=usb_dir, dry_run=True, delete=True)
  assert not (usb_dir / "fresh.jpg").exists()
  assert stale_img.exists()
  assert keep_txt.exists()

  sync_photos(zip_path=zip_path, usb_dir=usb_dir, dry_run=False, delete=True)
  assert (usb_dir / "fresh.jpg").is_file()
  assert not stale_img.exists()
  assert keep_txt.exists()


def test_sync_photos_missing_paths(tmp_path: Path) -> None:
  usb_dir = tmp_path / "usb"
  usb_dir.mkdir()
  with pytest.raises(FileNotFoundError):
    sync_photos(zip_path=tmp_path / "missing.zip", usb_dir=usb_dir)

  zip_path = tmp_path / "album.zip"
  with zipfile.ZipFile(zip_path, "w"):
    pass
  with pytest.raises(NotADirectoryError):
    sync_photos(zip_path=zip_path, usb_dir=tmp_path / "missing_usb")


def test_cli_help(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
  monkeypatch.setattr(sys, "argv", ["sync_frame.py", "--help"])
  with pytest.raises(SystemExit) as exc:
    main()
  assert exc.value.code == 0
  captured = capsys.readouterr()
  assert "Sync a Google Photos album zip to a USB photo frame drive." in captured.out


def test_resolve_usb_dir_precedence(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  env_file = tmp_path / ".env"
  env_file.write_text("USB_DIR=/media/from-dotenv\n", encoding="utf-8")

  monkeypatch.setenv("USB_DIR", "/media/from-env")
  assert resolve_usb_dir(Path("/media/from-cli"), env_file) == Path("/media/from-cli")
  assert resolve_usb_dir(None, env_file) == Path("/media/from-env")

  monkeypatch.delenv("USB_DIR", raising=False)
  assert resolve_usb_dir(None, env_file) == Path("/media/from-dotenv")
  assert resolve_usb_dir(None, tmp_path / "missing.env") is None


@pytest.mark.parametrize(
  ("content", "expected"),
  [
    ("USB_DIR=/media/photoframe\n", Path("/media/photoframe")),
    ('# comment\n\nUSB_DIR="/media/my frame"\n', Path("/media/my frame")),
    ("export USB_DIR='/media/sd'\n", Path("/media/sd")),
    ("OTHER=1\nUSB_DIR=/media/usb # inline comment\n", Path("/media/usb")),
    ("USB_DIR=\n", None),
  ],
)
def test_resolve_usb_dir_dotenv_formats(
  tmp_path: Path,
  monkeypatch: pytest.MonkeyPatch,
  content: str,
  expected: Path | None,
) -> None:
  monkeypatch.delenv("USB_DIR", raising=False)
  env_file = tmp_path / ".env"
  env_file.write_text(content, encoding="utf-8")
  assert resolve_usb_dir(None, env_file) == expected


def test_cli_uses_usb_dir_from_dotenv(
  tmp_path: Path,
  monkeypatch: pytest.MonkeyPatch,
  capsys: pytest.CaptureFixture[str],
) -> None:
  zip_path = tmp_path / "album.zip"
  usb_dir = tmp_path / "usb"
  usb_dir.mkdir()
  with zipfile.ZipFile(zip_path, "w") as zf:
    zf.writestr("photo.jpg", _make_jpeg_bytes())

  (tmp_path / ".env").write_text(f'USB_DIR="{usb_dir}"\n', encoding="utf-8")
  monkeypatch.chdir(tmp_path)
  monkeypatch.delenv("USB_DIR", raising=False)
  monkeypatch.setattr(sys, "argv", ["sync_frame.py", str(zip_path), "--dry-run"])

  main()
  captured = capsys.readouterr()
  assert "Done (DRY RUN):" in captured.out


def test_cli_errors_when_usb_dir_missing(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  zip_path = tmp_path / "album.zip"
  with zipfile.ZipFile(zip_path, "w"):
    pass

  monkeypatch.chdir(tmp_path)
  monkeypatch.delenv("USB_DIR", raising=False)
  monkeypatch.setattr("scripts.sync_frame.resolve_usb_dir", lambda cli=None: cli)
  monkeypatch.setattr(sys, "argv", ["sync_frame.py", str(zip_path)])

  with pytest.raises(SystemExit) as exc:
    main()
  assert exc.value.code == 2


def test_sync_photos_writes_last_sync_timestamp(tmp_path: Path) -> None:
  zip_path = tmp_path / "album.zip"
  usb_dir = tmp_path / "usb"
  usb_dir.mkdir()
  last_sync = tmp_path / ".last-sync"

  with zipfile.ZipFile(zip_path, "w") as zf:
    zf.writestr("photo.jpg", _make_jpeg_bytes())

  sync_photos(
    zip_path=zip_path,
    usb_dir=usb_dir,
    dry_run=True,
    last_sync_path=last_sync,
  )
  assert not last_sync.exists()

  sync_photos(
    zip_path=zip_path,
    usb_dir=usb_dir,
    dry_run=False,
    last_sync_path=last_sync,
  )
  assert last_sync.is_file()
  dt = datetime.fromisoformat(last_sync.read_text(encoding="utf-8").strip())
  assert dt.tzinfo is not None


def test_cli_persists_last_sync_on_real_sync_only(
  tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
  zip_path = tmp_path / "album.zip"
  usb_dir = tmp_path / "usb"
  usb_dir.mkdir()
  last_sync = tmp_path / ".last-sync"

  with zipfile.ZipFile(zip_path, "w") as zf:
    zf.writestr("photo.jpg", _make_jpeg_bytes())

  monkeypatch.setattr("scripts.sync_frame.LAST_SYNC_FILE", last_sync)

  monkeypatch.setattr(
    sys, "argv", ["sync_frame.py", str(zip_path), str(usb_dir), "--dry-run"]
  )
  main()
  assert not last_sync.exists()

  monkeypatch.setattr(
    sys, "argv", ["sync_frame.py", str(zip_path), str(usb_dir)]
  )
  main()
  assert last_sync.is_file()
  dt = datetime.fromisoformat(last_sync.read_text(encoding="utf-8").strip())
  assert dt.tzinfo is not None
