#!/usr/bin/env python3
"""Generate categorized GitHub release notes and update a release."""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import tempfile

DEFAULT_REPO_SLUG = "nicholaswilde/photo-frame-sync"


def run_cmd(args: list[str]) -> str:
  """Run a command and return stripped stdout."""
  return subprocess.check_output(args, text=True).strip()


def get_repo_slug() -> str:
  """Extract owner/repo slug from git origin remote URL."""
  try:
    url = run_cmd(["git", "remote", "get-url", "origin"])
    match = re.search(r"github\.com[:/]([^/]+/[^/.]+)(?:\.git)?", url)
    if match:
      return match.group(1)
  except (OSError, subprocess.SubprocessError):
    pass
  return DEFAULT_REPO_SLUG


def resolve_range(
  raw_range: str | None,
  all_tags: list[str],
) -> tuple[str, str]:
  """Resolve git revision range and target release tag."""
  if raw_range:
    if " to " in raw_range:
      parts = raw_range.split(" to ", 1)
      git_range = f"{parts[0].strip()}..{parts[1].strip()}"
    else:
      git_range = raw_range.replace("...", "..")

    tags = git_range.split("..")
    if len(tags) == 2:
      return git_range, tags[1]

    latest = tags[0]
    if latest in all_tags:
      idx = all_tags.index(latest)
      if idx + 1 < len(all_tags):
        return f"{all_tags[idx + 1]}..{latest}", latest
      return latest, latest
    return git_range, (all_tags[0] if all_tags else "HEAD")

  if len(all_tags) < 2:
    latest = all_tags[0] if all_tags else "HEAD"
    return "HEAD", latest
  return f"{all_tags[1]}..{all_tags[0]}", all_tags[0]


def format_special_thanks(
  thanks: str | None,
  reason: str | None = None,
) -> str | None:
  """Format optional Special Thanks section text."""
  if not thanks or not thanks.strip():
    return None
  cleaned = thanks.strip()
  if cleaned.startswith("###") or cleaned.startswith("Huge thanks") or "\n" in cleaned:
    return cleaned

  name = cleaned.strip("*")
  if reason and reason.strip():
    why = reason.strip()
    if not why.endswith("!"):
      why += "!"
    return f"Huge thanks to **{name}** for {why}"
  return f"Huge thanks to **{name}**!"


def build_release_notes(
  log_output: str,
  git_range: str,
  repo_slug: str,
  thanks: str | None = None,
  thanks_reason: str | None = None,
) -> str:
  """Build categorized Markdown release notes from commit subjects."""
  sections: dict[str, list[str]] = {
    "feat": [],
    "fix": [],
    "improve": [],
    "docs": [],
  }

  for line in log_output.splitlines():
    lower = line.lower()
    if "conductor" in lower or "checkpoint" in lower:
      continue

    match = re.match(r"-\s*(\w+)(\([^)]+\))?:\s*(.*)", line)
    if not match:
      continue

    type_str, scope, msg = match.groups()
    msg = msg.strip()
    if msg:
      msg = msg[0].upper() + msg[1:]

    if scope:
      entry = f"- `{scope[1:-1]}`: {msg}"
    else:
      entry = f"- {msg}"

    if type_str == "feat":
      sections["feat"].append(entry)
    elif type_str == "fix":
      sections["fix"].append(entry)
    elif type_str in {"refactor", "perf", "style"}:
      sections["improve"].append(entry)
    elif type_str == "docs":
      sections["docs"].append(entry)

  summary: list[str] = []
  headings = [
    ("feat", "### 🚀 **New Features**"),
    ("fix", "### 🐛 **Bug Fixes**"),
    ("improve", "### ✨ **Improvements**"),
    ("docs", "### 📝 **Documentation**"),
  ]
  for key, heading in headings:
    if sections[key]:
      summary.append(f"{heading}\n\n" + "\n".join(sections[key]) + "\n")

  thanks_entry = format_special_thanks(thanks, thanks_reason)
  if thanks_entry:
    summary.append(f"### 🙏 **Special Thanks**\n\n{thanks_entry}\n")

  if ".." in git_range:
    url_range = git_range.replace("..", "...")
    summary.append(
      f"**Full Changelog**: https://github.com/{repo_slug}/compare/{url_range}\n"
    )
  else:
    summary.append(
      f"**Full Changelog**: https://github.com/{repo_slug}/commits/{git_range}\n"
    )

  return "\n".join(summary)


def update_github_release(
  tag: str,
  notes: str,
  draft: bool = False,
  prerelease: bool = False,
) -> None:
  """Edit an existing GitHub release or create a draft release if missing."""
  with tempfile.NamedTemporaryFile(
    "w", suffix=".md", delete=False, encoding="utf-8"
  ) as tmp:
    tmp.write(notes)
    tmp_path = tmp.name

  try:
    edit_cmd = ["gh", "release", "edit", tag]
    if draft:
      edit_cmd.append("--draft")
    if prerelease:
      edit_cmd.append("--prerelease")
    edit_cmd.extend(["-F", tmp_path])

    try:
      url = run_cmd(edit_cmd)
      print(f"Release updated: {url}")
    except subprocess.CalledProcessError as err:
      print(f"Failed to edit release ({err}), creating draft release...")
      title = tag.lstrip("v")
      url = run_cmd(
        [
          "gh",
          "release",
          "create",
          tag,
          "--draft",
          "--title",
          title,
          "-F",
          tmp_path,
        ]
      )
      print(f"Draft release created: {url}")
  finally:
    if os.path.exists(tmp_path):
      os.remove(tmp_path)


def main() -> None:
  parser = argparse.ArgumentParser(description="Generate GitHub release summary.")
  parser.add_argument(
    "range",
    nargs="*",
    default=None,
    help="Git commit or tag range (e.g. v0.1.0..v0.2.0 or 'v0.1.0 to v0.2.0')",
  )
  parser.add_argument(
    "--thanks",
    "--special-thanks",
    dest="thanks",
    default=None,
    help="Person to thank or full thanks message",
  )
  parser.add_argument(
    "--for",
    "--reason",
    dest="thanks_reason",
    default=None,
    help="Reason or contribution to thank the person for",
  )
  parser.add_argument(
    "--dry-run",
    action="store_true",
    help="Print summary without updating GitHub release",
  )
  parser.add_argument(
    "--draft",
    action="store_true",
    help="Mark the release as a draft when editing",
  )
  parser.add_argument(
    "--prerelease",
    action="store_true",
    help="Mark the release as a pre-release when editing",
  )
  args = parser.parse_args()

  repo_slug = get_repo_slug()
  raw_tags = run_cmd(["git", "tag", "--sort=-v:refname"])
  all_tags = [t for t in raw_tags.splitlines() if t]
  raw_range = " ".join(args.range).strip() if args.range else None

  git_range, latest = resolve_range(raw_range, all_tags)
  print(f"Using range: {git_range}")

  log_output = run_cmd(["git", "log", "--pretty=format:- %s", git_range])
  notes = build_release_notes(
    log_output=log_output,
    git_range=git_range,
    repo_slug=repo_slug,
    thanks=args.thanks,
    thanks_reason=args.thanks_reason,
  )

  if args.dry_run:
    print("Dry run summary output:\n")
    print(notes)
    return

  if latest == "HEAD":
    print("Latest is HEAD; skipping gh release edit.")
    return

  print(f"Updating GitHub release for {latest}...")
  update_github_release(
    latest,
    notes,
    draft=args.draft,
    prerelease=args.prerelease,
  )


if __name__ == "__main__":
  main()
