import subprocess
import sys
from pathlib import Path

import pytest

from scripts.detect_usb import (
  UsbCandidate,
  detect_usb_candidates,
  fallback_guess,
  main,
  parse_lsblk,
  run_lsblk,
  scan_mount_roots,
  write_usb_dir_to_env,
)


def test_parse_lsblk_usb_nested_and_filtering() -> None:
  data = {
    "blockdevices": [
      {
        "name": "sda",
        "tran": None,
        "rm": False,
        "type": "disk",
        "fstype": None,
        "label": None,
        "mountpoint": None,
        "children": [
          {
            "name": "sda1",
            "tran": None,
            "rm": False,
            "type": "part",
            "fstype": "ext4",
            "label": None,
            "mountpoint": "/",
          },
          {
            "name": "sda2",
            "tran": None,
            "rm": False,
            "type": "part",
            "fstype": "vfat",
            "label": "EFI",
            "mountpoint": "/boot/efi",
          },
        ],
      },
      {
        "name": "sr0",
        "tran": "ata",
        "rm": True,
        "type": "rom",
        "fstype": "iso9660",
        "label": "DISC",
        "mountpoint": "/media/user/DISC",
      },
      {
        "name": "sdb",
        "tran": "usb",
        "rm": True,
        "type": "disk",
        "fstype": None,
        "label": None,
        "mountpoint": None,
        "children": [
          {
            "name": "sdb1",
            "tran": None,
            "rm": None,
            "type": "part",
            "fstype": "vfat",
            "label": "PHOTOFRAME",
            "mountpoint": "/media/user/PHOTOFRAME",
          },
          {
            "name": "sdb2",
            "tran": None,
            "rm": None,
            "type": "part",
            "fstype": "exfat",
            "label": "UNMOUNTED",
            "mountpoint": None,
          },
        ],
      },
      {
        "name": "sdc1",
        "tran": None,
        "rm": "1",
        "type": "part",
        "fstype": "exfat",
        "label": "USB",
        "mountpoint": "/media/user/USB",
      },
    ]
  }

  results = parse_lsblk(data)
  paths = [c.path for c in results]
  assert paths == [Path("/media/user/PHOTOFRAME"), Path("/media/user/USB")]
  assert results[0].mounted is True
  assert results[0].score > results[1].score


def test_run_lsblk_handles_errors(monkeypatch: pytest.MonkeyPatch) -> None:
  def raise_missing(*args: object, **kwargs: object) -> object:
    raise FileNotFoundError("lsblk not found")

  monkeypatch.setattr(subprocess, "run", raise_missing)
  assert run_lsblk() == {}

  class BadOutput:
    stdout = "not-json"

  monkeypatch.setattr(subprocess, "run", lambda *a, **kw: BadOutput())
  assert run_lsblk() == {}


def test_scan_mount_roots_ranking_and_skip_user_dir(tmp_path: Path) -> None:
  media = tmp_path / "media"
  user_media = media / "alice"
  mnt = tmp_path / "mnt"

  frame = user_media / "FRAME"
  frame.mkdir(parents=True)
  (frame / "img.jpg").write_bytes(b"x")

  sd = media / "sd"
  sd.mkdir(parents=True)

  storage = mnt / "storage"
  storage.mkdir(parents=True)

  missing = tmp_path / "nonexistent"
  candidates = scan_mount_roots("alice", roots=[user_media, media, mnt, missing])
  paths = [c.path for c in candidates]

  assert user_media not in paths
  assert paths.index(frame) < paths.index(sd) < paths.index(storage)


def test_fallback_guess(tmp_path: Path) -> None:
  media_user = tmp_path / "media" / "alice"
  run_media_user = tmp_path / "run" / "media" / "alice"

  assert fallback_guess("alice", (media_user, run_media_user)).path == Path(
    "/media/alice/PHOTOFRAME"
  )

  run_media_user.mkdir(parents=True)
  assert fallback_guess("alice", (media_user, run_media_user)).path == Path(
    "/run/media/alice/PHOTOFRAME"
  )

  media_user.mkdir(parents=True)
  assert fallback_guess("alice", (media_user, run_media_user)).path == Path(
    "/media/alice/PHOTOFRAME"
  )


def test_detect_usb_candidates_mounted_vs_unmounted(tmp_path: Path) -> None:
  media = tmp_path / "media"
  mnt = tmp_path / "mnt"
  (media / "sd").mkdir(parents=True)
  (mnt / "storage").mkdir(parents=True)

  no_usb = detect_usb_candidates(
    user="alice",
    lsblk_data={"blockdevices": []},
    roots=[media, mnt],
  )
  assert no_usb[0].path == media / "sd"
  assert any(c.path == Path("/media/alice/PHOTOFRAME") for c in no_usb)

  lsblk_usb = {
    "blockdevices": [
      {
        "name": "sdb1",
        "tran": "usb",
        "rm": True,
        "type": "part",
        "fstype": "vfat",
        "label": "PHOTOFRAME",
        "mountpoint": "/media/alice/PHOTOFRAME",
      }
    ]
  }
  with_usb = detect_usb_candidates(
    user="alice",
    lsblk_data=lsblk_usb,
    roots=[media, mnt],
  )
  assert with_usb[0].path == Path("/media/alice/PHOTOFRAME")
  assert with_usb[0].mounted is True

  only_fallback = detect_usb_candidates(
    user="alice",
    lsblk_data={"blockdevices": []},
    roots=[tmp_path / "missing"],
  )
  assert [c.path for c in only_fallback] == [Path("/media/alice/PHOTOFRAME")]
  assert only_fallback[0].mounted is False


def test_write_usb_dir_to_env(tmp_path: Path) -> None:
  env_file = tmp_path / ".env"

  write_usb_dir_to_env(Path("/media/alice/PHOTOFRAME"), env_file)
  assert env_file.read_text(encoding="utf-8") == (
    "USB_DIR=/media/alice/PHOTOFRAME\n"
  )

  env_file.write_text(
    "# header\nOTHER=1\nUSB_DIR=/old/path\nTAIL=2\n", encoding="utf-8"
  )
  write_usb_dir_to_env(Path("/media/alice/my frame"), env_file)
  assert env_file.read_text(encoding="utf-8") == (
    '# header\nOTHER=1\nUSB_DIR="/media/alice/my frame"\nTAIL=2\n'
  )

  env_file.write_text("# only comment\nFOO=bar\n", encoding="utf-8")
  write_usb_dir_to_env(Path("/media/sd"), env_file)
  assert env_file.read_text(encoding="utf-8") == (
    "# only comment\nFOO=bar\nUSB_DIR=/media/sd\n"
  )


def test_cli_outputs_and_write_env(
  tmp_path: Path,
  monkeypatch: pytest.MonkeyPatch,
  capsys: pytest.CaptureFixture[str],
) -> None:
  candidates = [
    UsbCandidate(
      path=Path("/media/alice/PHOTOFRAME"),
      score=10,
      source="fallback",
      reason="standard mount guess",
      mounted=False,
    ),
    UsbCandidate(
      path=Path("/mnt/storage"),
      score=5,
      source="mount-dir",
      reason="directory under /mnt",
      mounted=False,
    ),
  ]
  monkeypatch.setattr(
    "scripts.detect_usb.detect_usb_candidates", lambda: candidates
  )

  monkeypatch.setattr(sys, "argv", ["detect_usb.py"])
  main()
  out = capsys.readouterr().out
  assert "Best guess: /media/alice/PHOTOFRAME" in out
  assert "Candidates:" in out
  assert "No mounted USB drive detected" in out

  monkeypatch.setattr(sys, "argv", ["detect_usb.py", "--path-only"])
  main()
  assert capsys.readouterr().out.strip() == "/media/alice/PHOTOFRAME"

  env_file = tmp_path / ".env"
  monkeypatch.setattr(
    sys,
    "argv",
    ["detect_usb.py", "--write-env", "--env-file", str(env_file)],
  )
  main()
  assert env_file.read_text(encoding="utf-8") == (
    "USB_DIR=/media/alice/PHOTOFRAME\n"
  )
