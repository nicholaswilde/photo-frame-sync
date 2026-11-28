#!/usr/bin/env bash
set -euo pipefail

ACTION="${1:-}"

if [ -n "$(git status --porcelain)" ]; then
  echo "Error: Working directory must be clean before releasing."
  exit 1
fi

LATEST_TAG=$(git tag --sort=-v:refname | head -n 1)
CURRENT_VER=$(uv run python -c "import tomllib, pathlib; print(tomllib.loads(pathlib.Path('pyproject.toml').read_text(encoding='utf-8'))['project']['version'])")

if [ -n "$LATEST_TAG" ]; then
  TAG_VER="${LATEST_TAG#v}"
  IFS='.' read -ra VER_PARTS <<< "$TAG_VER"
else
  IFS='.' read -ra VER_PARTS <<< "$CURRENT_VER"
fi

MAJOR="${VER_PARTS[0]:-0}"
MINOR="${VER_PARTS[1]:-1}"
PATCH="${VER_PARTS[2]:-0}"

if [ -z "$ACTION" ]; then
  if [ -z "$LATEST_TAG" ]; then
    NEW_VER="$CURRENT_VER"
  else
    NEW_VER="${MAJOR}.${MINOR}.$((PATCH + 1))"
  fi
else
  case "$ACTION" in
    major)
      NEW_VER="$((MAJOR + 1)).0.0"
      ;;
    minor)
      NEW_VER="${MAJOR}.$((MINOR + 1)).0"
      ;;
    patch)
      NEW_VER="${MAJOR}.${MINOR}.$((PATCH + 1))"
      ;;
    v*)
      NEW_VER="${ACTION#v}"
      ;;
    [0-9]*)
      NEW_VER="$ACTION"
      ;;
    *)
      echo "Unknown release action: $ACTION. Use: patch, minor, major, or explicit version (e.g. 0.2.0)"
      exit 1
      ;;
  esac
fi

NEW_TAG="v${NEW_VER}"

if git rev-parse "$NEW_TAG" >/dev/null 2>&1; then
  echo "Error: Git tag $NEW_TAG already exists. Release must bump the version tag."
  exit 1
fi

echo "Current version: ${LATEST_TAG:-none (base in pyproject.toml: $CURRENT_VER)}"
echo "Target version:  $NEW_TAG"

echo "Running pre-release validation..."
task test:coverage
taplo lint pyproject.toml

echo "Bumping version in pyproject.toml..."
uv run python - "$NEW_VER" <<'EOF'
import pathlib
import re
import sys

ver = sys.argv[1]
pyproject = pathlib.Path("pyproject.toml")
content = pyproject.read_text(encoding="utf-8")
updated = re.sub(r'^(version\s*=\s*)"[^"]+"', rf'\1"{ver}"', content, count=1, flags=re.MULTILINE)
pyproject.write_text(updated, encoding="utf-8")
EOF

uv lock
git add pyproject.toml uv.lock
if ! git diff --cached --quiet; then
  git commit -m "chore(release): bump version to $NEW_TAG"
fi

if [ -n "$(git status --porcelain)" ]; then
  echo "Error: Working directory not clean after bumping version."
  exit 1
fi

BRANCH=$(git branch --show-current)
echo "Current branch: $BRANCH"
if [ "$BRANCH" = "main" ]; then
  echo "Pulling latest changes..."
  git pull --rebase origin main
fi

echo "Tagging release $NEW_TAG..."
git tag -a "$NEW_TAG" -m "Release $NEW_TAG"

echo "Pushing atomically..."
git push --atomic origin "$BRANCH" "$NEW_TAG"

echo "Release $NEW_TAG pushed successfully."
