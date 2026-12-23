#!/usr/bin/env bash
# Build download/brain-dump-sorter.zip for the Claude app upload.
# The folder inside must be named exactly "brain-dump-sorter" (= the skill name).
set -euo pipefail
cd "$(dirname "$0")/.."
rm -rf dist download/brain-dump-sorter.zip && mkdir -p dist/stage/brain-dump-sorter download
cp -r SKILL.md LICENSE README.md references scripts samples dist/stage/brain-dump-sorter/
find dist/stage -name '__pycache__' -prune -exec rm -rf {} +
(cd dist/stage && zip -qr ../../download/brain-dump-sorter.zip brain-dump-sorter)
rm -rf dist
echo "built download/brain-dump-sorter.zip"
