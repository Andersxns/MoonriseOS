#!/usr/bin/env bash
# Hostile-input test for the App Library helper. Runs INSIDE a test VM as root.
# Every case must be refused (exit 2) before any tool runs (no "@@run" line).
# Usage (in the VM): bash test-app-helper.sh [path-to-helper]
set -uo pipefail
H=${1:-/usr/lib/moonrise/moonrise-app-helper}
fails=0
bad() {
    local desc=$1; shift
    local out rc
    out=$("${H}" "$@" 2>&1); rc=$?
    if [[ ${rc} -eq 2 && ${out} != *"@@run"* ]]; then echo "PASS  refused: ${desc}"
    else echo "FAIL  not refused (${rc}): ${desc}"; fails=$((fails + 1)); fi
}
bad "no arguments"
bad "unknown action" rm -rf /
bad "install with no apps" install
bad "package not in catalogue" install arch:linux
bad "option instead of a package" install --overwrite='*'
bad "option hidden in an ID" install arch:--help
bad "shell metacharacters" install 'arch:firefox; touch /tmp/pwned'
bad "newline in an ID" install $'arch:firefox\narch:linux'
bad "path in a Flatpak ID" install flathub:../../etc/passwd
bad "AUR is not offered" install aur:yay
bad "unverified catalogue entry" install 'manual:GeForce NOW'
bad "AUR entry from the catalogue (built by the user, never by the helper)" install aur:ventoy-bin
bad "AUR entry mixed into a normal install" install arch:firefox aur:ventoy-bin
bad "AUR name with a path" remove aur:../../etc
bad "game mode with a bad state" tweak game-mode yes
bad "game mode with extra words" tweak game-mode on lib32-gamemode
bad "wrong source for an ID" install flathub:firefox
bad "update with arguments" update arch:firefox
bad "removing a protected package" remove arch:snapper
bad "removing python" remove arch:python
many=(); for _ in $(seq 101); do many+=(arch:firefox); done
bad "too many apps" install "${many[@]}"
bad "empty key" install ''
bad "tweak with nothing" tweak
bad "unknown tweak" tweak sshd on
bad "tweak with a path" tweak ../../etc/passwd on
bad "tweak with a bad state" tweak weekly-cleanup maybe
bad "tweak with extra words" tweak auto-snapshots off now
bad "tweak with an option" tweak --help on
bad "source only" install arch:
test -e /tmp/pwned && { echo "FAIL  /tmp/pwned exists"; fails=$((fails + 1)); }
if [[ $(id -u) -eq 0 ]]; then
    out=$(runuser -u nobody -- "${H}" install arch:firefox 2>&1); rc=$?
    if [[ ${rc} -eq 2 && ${out} != *"@@run"* ]]; then echo "PASS  refused: not root"; else echo "FAIL  ran as a normal user"; fails=$((fails + 1)); fi
fi
echo
if ((fails)); then echo "RESULT: ${fails} FAILED"; exit 1; fi
echo "RESULT: all hostile inputs refused"
