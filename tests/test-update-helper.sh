#!/usr/bin/env bash
# Hostile-input test for the Updater helper. Runs INSIDE a test VM as root.
# Every case must be refused (exit 2) before any tool runs (no "@@run" line).
# Usage (in the VM): bash test-update-helper.sh [path-to-helper]
set -uo pipefail
H=${1:-/usr/lib/moonrise/moonrise-update-helper}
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
bad "update with a package (partial upgrade)" update firefox
bad "update with an option" update --overwrite='*'
bad "verify-boot with arguments" verify-boot /boot
bad "cleanup with nothing ticked" cleanup
bad "cleanup of an unknown item" cleanup home
bad "cleanup with a path" cleanup /var/cache
bad "cleanup item with shell metacharacters" cleanup 'journal; touch /tmp/pwned'
bad "cleanup item with a newline" cleanup $'journal\nhome'
bad "duplicate cleanup item" cleanup journal journal
bad "too many arguments" cleanup pkg-cache orphans journal journal
bad "option as an action" --help
test -e /tmp/pwned && { echo "FAIL  /tmp/pwned exists"; fails=$((fails + 1)); }
if [[ $(id -u) -eq 0 ]]; then
    out=$(runuser -u nobody -- "${H}" update 2>&1); rc=$?
    if [[ ${rc} -eq 2 && ${out} != *"@@run"* ]]; then echo "PASS  refused: not root"; else echo "FAIL  ran as a normal user"; fails=$((fails + 1)); fi
fi
echo
if ((fails)); then echo "RESULT: ${fails} FAILED"; exit 1; fi
echo "RESULT: all hostile inputs refused"
