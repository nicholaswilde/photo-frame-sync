import argparse
import getpass
import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

SYSTEM_MOUNTS = {"/", "/boot", "/boot/efi", "/home", "[SWAP]"}
USB_FS_TYPES = {"vfat", "exfat", "fat32", "fat16", "ntfs"}
NAME_HINTS = ("frame", "photo", "usb", "sd", "pic")
SKIP_TYPES = {"rom", "loop"}


@dataclass(frozen=True)
class UsbCandidate:
  """Ranked candidate path for the photo frame USB drive."""

  path: Path
  score: int
  source: str
  reason: str
  mounted: bool


def _has_hint(text: str | None) -> bool:
  if not text:
    return False
  lower = text.lower()
  return any(hint in lower for hint in NAME_HINTS)


def run_lsblk() -> dict:
  """Run lsblk with JSON output and return parsed block device tree."""
  try:
    proc = subprocess.run(
      [
        "lsblk",
        "-J",
        "-o",
        "NAME,TRAN,RM,TYPE,FSTYPE,LABEL,MOUNTPOINT,SIZE",
      ],
      capture_output=True,
      text=True,
      check=True,
    )
    return json.loads(proc.stdout or "{}")
  except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
    return {}


def _walk_lsblk(
  devices: list[dict],
  parent_tran: str | None = None,
  parent_rm: object = False,
) -> list[UsbCandidate]:
  results: list[UsbCandidate] = []
  for dev in devices:
    tran = dev.get("tran") or parent_tran
    rm = dev.get("rm")
    if rm is None:
      rm = parent_rm
    dev_type = str(dev.get("type") or "").lower()
    is_usb = tran == "usb"
    is_removable = rm in (True, 1, "1")

    mountpoint = dev.get("mountpoint")
    if (
      mountpoint
      and dev_type not in SKIP_TYPES
      and mountpoint not in SYSTEM_MOUNTS
      and (is_usb or is_removable)
    ):
      score = 100 if is_usb else 80
      reasons = ["USB transport" if is_usb else "removable media"]
      fstype = str(dev.get("fstype") or "").lower()
      if fstype in USB_FS_TYPES:
        score += 15
        reasons.append(fstype)
      label = dev.get("label")
      mount_path = Path(mountpoint)
      if _has_hint(label) or _has_hint(mount_path.name):
        score += 10
        reasons.append("photo/USB label")
      results.append(
        UsbCandidate(
          path=mount_path,
          score=score,
          source="lsblk",
          reason=", ".join(reasons),
          mounted=True,
        )
      )

    children = dev.get("children") or []
    if children:
      results.extend(_walk_lsblk(children, tran, rm))
  return results


def parse_lsblk(data: dict) -> list[UsbCandidate]:
  """Extract mounted USB/removable candidates from lsblk JSON data."""
  candidates = _walk_lsblk(data.get("blockdevices") or [])
  return sorted(
    candidates,
    key=lambda c: (c.score, c.mounted, str(c.path)),
    reverse=True,
  )


def scan_mount_roots(
  user: str,
  roots: list[Path] | None = None,
) -> list[UsbCandidate]:
  """Scan standard Linux mount roots for existing candidate directories."""
  if roots is None:
    roots = [
      Path(f"/media/{user}"),
      Path(f"/run/media/{user}"),
      Path("/media"),
      Path("/mnt"),
    ]

  candidates: list[UsbCandidate] = []
  for root in roots:
    if not root.is_dir():
      continue
    is_user_root = root.name == user
    if is_user_root:
      base_score = 60
      root_reason = f"under {root}"
    elif root.name == "media":
      base_score = 45
      root_reason = f"under {root}"
    else:
      base_score = 25
      root_reason = f"under {root}"

    try:
      entries = sorted(root.iterdir())
    except PermissionError:
      continue

    for child in entries:
      if not child.is_dir():
        continue
      if root.name == "media" and child.name == user:
        continue

      score = base_score
      reasons = [root_reason]
      if _has_hint(child.name):
        score += 15
        reasons.append("name matches photo/USB hint")

      mounted = os.path.ismount(child)
      if mounted:
        score += 10
        reasons.append("active mountpoint")

      try:
        if any(child.iterdir()):
          score += 5
          reasons.append("non-empty")
      except PermissionError:
        pass

      candidates.append(
        UsbCandidate(
          path=child,
          score=score,
          source="mount-dir",
          reason=", ".join(reasons),
          mounted=mounted,
        )
      )

  return sorted(
    candidates,
    key=lambda c: (c.score, c.mounted, str(c.path)),
    reverse=True,
  )


def fallback_guess(
  user: str,
  media_roots: tuple[Path, Path] | None = None,
) -> UsbCandidate:
  """Return standard Linux desktop mount guess when no USB drive is present."""
  media_user, run_media_user = media_roots or (
    Path(f"/media/{user}"),
    Path(f"/run/media/{user}"),
  )
  if run_media_user.is_dir() and not media_user.is_dir():
    guess = Path(f"/run/media/{user}/PHOTOFRAME")
  else:
    guess = Path(f"/media/{user}/PHOTOFRAME")
  return UsbCandidate(
    path=guess,
    score=10,
    source="fallback",
    reason="standard Linux USB mount guess",
    mounted=False,
  )


def detect_usb_candidates(
  user: str | None = None,
  lsblk_data: dict | None = None,
  roots: list[Path] | None = None,
) -> list[UsbCandidate]:
  """Combine lsblk, mount roots, and fallback guess into ranked candidates."""
  resolved_user = user or getpass.getuser()
  data = run_lsblk() if lsblk_data is None else lsblk_data

  by_path: dict[Path, UsbCandidate] = {}
  for cand in parse_lsblk(data) + scan_mount_roots(resolved_user, roots):
    existing = by_path.get(cand.path)
    if existing is None or cand.score > existing.score:
      by_path[cand.path] = cand

  guess = fallback_guess(resolved_user)
  if guess.path not in by_path:
    by_path[guess.path] = guess

  return sorted(
    by_path.values(),
    key=lambda c: (c.score, c.mounted, str(c.path)),
    reverse=True,
  )


def write_usb_dir_to_env(
  usb_dir: Path,
  env_path: Path = Path(".env"),
) -> None:
  """Write or update USB_DIR in an env file while preserving other lines."""
  raw = str(usb_dir)
  line_out = f'USB_DIR="{raw}"' if any(ch.isspace() for ch in raw) else f"USB_DIR={raw}"

  if not env_path.is_file():
    env_path.write_text(f"{line_out}\n", encoding="utf-8")
    return

  lines = env_path.read_text(encoding="utf-8").splitlines()
  updated = False
  new_lines: list[str] = []
  for raw_line in lines:
    stripped = raw_line.strip()
    if stripped.startswith("export "):
      stripped = stripped[len("export "):].strip()
    key, sep, _ = stripped.partition("=")
    if not updated and sep and key.strip() == "USB_DIR":
      new_lines.append(line_out)
      updated = True
    else:
      new_lines.append(raw_line)

  if not updated:
    new_lines.append(line_out)

  env_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


def main() -> None:
  parser = argparse.ArgumentParser(
    description="Detect mounted USB drives or report best-guess USB_DIR path."
  )
  parser.add_argument(
    "--path-only",
    action="store_true",
    help="Print only the top candidate path",
  )
  parser.add_argument(
    "--write-env",
    action="store_true",
    help="Write the top candidate path to USB_DIR in .env",
  )
  parser.add_argument(
    "--env-file",
    type=Path,
    default=Path(".env"),
    help="Target env file when using --write-env (default: .env)",
  )
  args = parser.parse_args()

  candidates = detect_usb_candidates()
  best = candidates[0]

  if args.write_env:
    write_usb_dir_to_env(best.path, args.env_file)

  if args.path_only:
    print(best.path)
    return

  print(f"Best guess: {best.path}")
  print("Candidates:")
  for idx, cand in enumerate(candidates, start=1):
    state = "mounted" if cand.mounted else "unmounted"
    print(
      f"  {idx}. {cand.path} "
      f"(score={cand.score}, {state}, {cand.source}: {cand.reason})"
    )
  if not best.mounted:
    print(
      "\nNote: No mounted USB drive detected. Plug in your drive and re-run, "
      "or update USB_DIR in .env."
    )


if __name__ == "__main__":
  main()
