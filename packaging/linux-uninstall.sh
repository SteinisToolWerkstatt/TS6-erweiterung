#!/usr/bin/env bash
set -euo pipefail
data=${XDG_DATA_HOME:-"$HOME/.local/share"}
root="$data/ts6-kanalansage"
[[ $data == /* && -f "$root/.ts6-installation" ]] || exit 1
for installed in "$root"/app-*; do
    [[ -d "$installed" && ${installed##*/} =~ ^app-[a-f0-9]{64}$ ]] || continue
    rm -rf -- "$installed"
done
rm -f -- "$root/aktuell" "$root/.ts6-installation" "$data/applications/ts6-kanalansage.desktop" "$data/applications/ts6-kanalansage-entfernen.desktop"
rmdir "$root" 2>/dev/null || true
