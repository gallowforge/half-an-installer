#!/usr/bin/env bash
# Installs the pinned tools into .tools/ and the Python packages into .venv/. Nothing outside this folder changes.
# A download is used only if its SHA-256 is the one in tools.lock. PAPER_KIT_DOWNLOADS may name a folder that
# already holds the files; they are checked in the same way.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
[[ "$(uname -sm)" == "Linux x86_64" ]] || { echo "tools.lock covers Linux on x86-64 only; add the archives for $(uname -sm) to it"; exit 1; }
command -v uv >/dev/null || { echo "uv is needed (https://docs.astral.sh/uv/); it is one file and needs no root"; exit 1; }
mkdir -p .tools/dl .tools/bin
while read -r name hash member url; do
  [[ -z "$name" || "$name" == \#* ]] && continue
  file=".tools/dl/${url##*/}"
  if [[ ! -f "$file" ]]; then
    if [[ -n "${PAPER_KIT_DOWNLOADS:-}" && -f "$PAPER_KIT_DOWNLOADS/${url##*/}" ]]; then cp "$PAPER_KIT_DOWNLOADS/${url##*/}" "$file"
    else echo "fetching $name"; curl -fsSL -o "$file.part" "$url" && mv "$file.part" "$file"; fi
  fi
  echo "$hash  $file" | sha256sum -c --quiet - || { echo "$name: the download is not the pinned file"; exit 1; }
  # unpacked beside the old one and then put in its place in one step: another build may be running it at this moment
  new=$(mktemp -d .tools/new.XXXXXX)
  tar -xf "$file" -C "$new" --strip-components="$(tr -cd / <<<"$member" | wc -c)" "$member"
  mv -f "$new/${member##*/}" ".tools/bin/${member##*/}"
  rmdir "$new"
done < tools.lock
uv sync -q --frozen
touch .tools/ok
