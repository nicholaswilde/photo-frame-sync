import subprocess
import sys
from pathlib import Path

import pytest

from scripts.release_summary import (
  build_release_notes,
  format_special_thanks,
  get_repo_slug,
  main,
  resolve_range,
  update_github_release,
)


def test_get_repo_slug(monkeypatch: pytest.MonkeyPatch) -> None:
  monkeypatch.setattr(
    "scripts.release_summary.run_cmd",
    lambda args: "https://github.com/nicholaswilde/photo-frame-sync.git",
  )
  assert get_repo_slug() == "nicholaswilde/photo-frame-sync"

  monkeypatch.setattr(
    "scripts.release_summary.run_cmd",
    lambda args: "git@github.com:custom/repo.git",
  )
  assert get_repo_slug() == "custom/repo"

  def fail_cmd(args: list[str]) -> str:
    raise subprocess.CalledProcessError(1, args)

  monkeypatch.setattr("scripts.release_summary.run_cmd", fail_cmd)
  assert get_repo_slug() == "nicholaswilde/photo-frame-sync"


def test_resolve_range() -> None:
  assert resolve_range("v0.1.0..v0.2.0", ["v0.2.0", "v0.1.0"]) == (
    "v0.1.0..v0.2.0",
    "v0.2.0",
  )
  assert resolve_range("v0.1.0...v0.2.0", ["v0.2.0", "v0.1.0"]) == (
    "v0.1.0..v0.2.0",
    "v0.2.0",
  )
  assert resolve_range("v0.1.0 to v0.2.0", ["v0.2.0", "v0.1.0"]) == (
    "v0.1.0..v0.2.0",
    "v0.2.0",
  )
  assert resolve_range("v0.2.0", ["v0.2.0", "v0.1.0"]) == (
    "v0.1.0..v0.2.0",
    "v0.2.0",
  )
  assert resolve_range("v0.1.0", ["v0.2.0", "v0.1.0"]) == (
    "v0.1.0",
    "v0.1.0",
  )
  assert resolve_range("untagged", ["v0.1.0"]) == ("untagged", "v0.1.0")
  assert resolve_range(None, ["v0.2.0", "v0.1.0"]) == (
    "v0.1.0..v0.2.0",
    "v0.2.0",
  )
  assert resolve_range(None, ["v0.1.0"]) == ("HEAD", "v0.1.0")
  assert resolve_range(None, []) == ("HEAD", "HEAD")


def test_format_special_thanks() -> None:
  assert format_special_thanks(None) is None
  assert format_special_thanks("  ") is None
  assert format_special_thanks("*Alice*") == "Huge thanks to **Alice**!"
  assert (
    format_special_thanks("Alice", "testing on hardware")
    == "Huge thanks to **Alice** for testing on hardware!"
  )
  assert (
    format_special_thanks("Alice", "testing!")
    == "Huge thanks to **Alice** for testing!"
  )
  assert (
    format_special_thanks("Huge thanks to **Bob** for QA!")
    == "Huge thanks to **Bob** for QA!"
  )
  assert (
    format_special_thanks("Line 1\nLine 2") == "Line 1\nLine 2"
  )
  assert (
    format_special_thanks("### Custom Heading\nText")
    == "### Custom Heading\nText"
  )


def test_build_release_notes() -> None:
  log_output = "\n".join(
    [
      "- feat(cli): add detect usb command",
      "- fix: handle empty zip files",
      "- refactor(sync): simplify path resolution",
      "- docs: update README examples",
      "- chore: checkpoint conductor state",
      "- non-conventional commit message",
    ]
  )
  notes = build_release_notes(
    log_output=log_output,
    git_range="v0.1.0..v0.2.0",
    repo_slug="nicholaswilde/photo-frame-sync",
    thanks="Alice",
    thanks_reason="USB testing",
  )
  assert "### 🚀 **New Features**" in notes
  assert "- `cli`: Add detect usb command" in notes
  assert "### 🐛 **Bug Fixes**" in notes
  assert "- Handle empty zip files" in notes
  assert "### ✨ **Improvements**" in notes
  assert "- `sync`: Simplify path resolution" in notes
  assert "### 📝 **Documentation**" in notes
  assert "- Update README examples" in notes
  assert "### 🙏 **Special Thanks**" in notes
  assert "Huge thanks to **Alice** for USB testing!" in notes
  assert "conductor" not in notes
  assert (
    "**Full Changelog**: "
    "https://github.com/nicholaswilde/photo-frame-sync/compare/v0.1.0...v0.2.0"
    in notes
  )

  single = build_release_notes(
    log_output="- feat: initial release",
    git_range="HEAD",
    repo_slug="nicholaswilde/photo-frame-sync",
  )
  assert (
    "**Full Changelog**: "
    "https://github.com/nicholaswilde/photo-frame-sync/commits/HEAD"
    in single
  )


def test_update_github_release_edit_and_fallback(
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  calls: list[list[str]] = []
  temp_files_during_call: list[Path] = []

  def fake_run(args: list[str]) -> str:
    calls.append(args)
    if "-F" in args:
      temp_files_during_call.append(Path(args[args.index("-F") + 1]))
    return "https://github.com/nicholaswilde/photo-frame-sync/releases/tag/v0.2.0"

  monkeypatch.setattr("scripts.release_summary.run_cmd", fake_run)
  update_github_release("v0.2.0", "notes body")
  assert calls[0][:4] == ["gh", "release", "edit", "v0.2.0"]
  assert "--draft" not in calls[0]
  assert "--prerelease" not in calls[0]
  assert not temp_files_during_call[0].exists()

  calls.clear()
  update_github_release("v0.2.0", "notes body", draft=True, prerelease=True)
  assert "--draft" in calls[0]
  assert "--prerelease" in calls[0]

  calls.clear()

  def edit_fails_then_create(args: list[str]) -> str:
    calls.append(args)
    if args[:3] == ["gh", "release", "edit"]:
      raise subprocess.CalledProcessError(1, args)
    return "https://github.com/nicholaswilde/photo-frame-sync/releases/tag/v0.2.0"

  monkeypatch.setattr("scripts.release_summary.run_cmd", edit_fails_then_create)
  update_github_release("v0.2.0", "notes body")
  assert calls[0][:3] == ["gh", "release", "edit"]
  assert calls[1][:6] == [
    "gh",
    "release",
    "create",
    "v0.2.0",
    "--draft",
    "--title",
  ]
  assert calls[1][6] == "0.2.0"


def test_main_dry_run_and_head_skip(
  monkeypatch: pytest.MonkeyPatch,
  capsys: pytest.CaptureFixture[str],
) -> None:
  updated: list[tuple[str, bool, bool]] = []

  def fake_run(args: list[str]) -> str:
    if args[:2] == ["git", "remote"]:
      return "git@github.com:nicholaswilde/photo-frame-sync.git"
    if args[:2] == ["git", "tag"]:
      return "v0.2.0\nv0.1.0"
    if args[:2] == ["git", "log"]:
      return "- feat: sync photos"
    return ""

  monkeypatch.setattr("scripts.release_summary.run_cmd", fake_run)
  monkeypatch.setattr(
    "scripts.release_summary.update_github_release",
    lambda tag, notes, draft=False, prerelease=False: updated.append(
      (tag, draft, prerelease)
    ),
  )

  monkeypatch.setattr(sys, "argv", ["release_summary.py", "--dry-run"])
  main()
  out = capsys.readouterr().out
  assert "### 🚀 **New Features**" in out
  assert updated == []

  monkeypatch.setattr(sys, "argv", ["release_summary.py", "--draft"])
  main()
  assert updated == [("v0.2.0", True, False)]

  updated.clear()
  monkeypatch.setattr(
    "scripts.release_summary.run_cmd",
    lambda args: "" if args[:2] == ["git", "tag"] else "- feat: init",
  )
  monkeypatch.setattr(sys, "argv", ["release_summary.py"])
  main()
  assert updated == []
