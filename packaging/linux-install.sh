#!/usr/bin/env bash
set -euo pipefail
umask 022
if [[ $(uname -m) != x86_64 ]]; then echo "Dieses Paket benötigt Linux x86-64." >&2; exit 1; fi
if [[ -z ${HOME:-} || ${HOME:0:1} != / ]]; then echo "Ungültiges Benutzerverzeichnis." >&2; exit 1; fi
data=${XDG_DATA_HOME:-"$HOME/.local/share"}
[[ $data == /* ]] || { echo "XDG_DATA_HOME muss absolut sein." >&2; exit 1; }
root="$data/ts6-kanalansage"
apps="$data/applications"
mkdir -p "$root" "$apps"
if [[ ! -e "$root/.ts6-installation" && -n $(ls -A "$root") ]]; then
    echo "Installationsordner ist bereits belegt: $root" >&2; exit 1
fi
touch "$root/.ts6-installation"
tmp=$(mktemp -d "$root/.installation-XXXXXXXX")
trap 'rm -rf -- "$tmp"' EXIT
start=$(awk '/^__ARCHIV_BEGINNT__$/ { print NR + 1; exit }' "$0")
tail -n +"$start" "$0" > "$tmp/paket.tar.gz"
hash=PAYLOAD_SHA256
printf '%s  %s\n' "$hash" "$tmp/paket.tar.gz" | sha256sum --check --status
tar -xzf "$tmp/paket.tar.gz" -C "$tmp"
version="app-$hash"
if [[ ! -d "$root/$version" ]]; then mv -T "$tmp/TS6-Kanalansage" "$root/$version"; fi
ln -s "$version" "$tmp/aktuell"
mv -Tf "$tmp/aktuell" "$root/aktuell"
# Desktop Entry quoting is distinct from shell quoting.
desktop_path() {
    local escaped=$1
    escaped=${escaped//\\/\\\\}
    escaped=${escaped//\"/\\\"}
    escaped=${escaped//\$/\\\$}
    escaped=${escaped//\`/\\\`}
    escaped=${escaped//%/%%}
    printf '"%s"' "$escaped"
}
add_entry() {
    local name=$1 file=$2 exe=$3
    { printf '[Desktop Entry]\nType=Application\nName=%s\nExec=' "$name"
      desktop_path "$exe"
      printf '\nTerminal=false\nCategories=AudioVideo;Audio;\n'
    } > "$tmp/$file"
    install -m 644 "$tmp/$file" "$apps/$file"
}
add_entry 'TS6-Kanalansage' ts6-kanalansage.desktop "$root/aktuell/TS6-Kanalansage"
add_entry 'TS6-Kanalansage entfernen' ts6-kanalansage-entfernen.desktop "$root/aktuell/entfernen"
echo "Installiert. Öffne TS6-Kanalansage im Anwendungsmenü und erlaube die Remote App in TeamSpeak 6."
exit 0
__ARCHIV_BEGINNT__
