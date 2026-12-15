#!/usr/bin/env bash
# Click through the Moonrise installer in a test VM: erase disk, Btrfs, the
# test account from tests/vm/test-user.env (created with a random password
# on first use; tests/vm/ is ignored by git). Screenshots go to
# tests/vm/shots/NAME-inst-*.png. Coordinates assume 1366x768 and the
# installer window as of the 2026-12-14 ISO (buttons at y=733).
#   tests/drive-installer.sh NAME [--fs ext4] [--encrypt] [--stop-at-partitions]
# --encrypt uses the test password as the disk passphrase.
# --stop-at-partitions leaves the installer on the disk page (for alongside and
# manual cases, driven by hand or by another script).
# Stops after clicking "Install now"; watch progress with tests/serial.py.
set -euo pipefail
NAME=${1:?usage: drive-installer.sh NAME [--fs ext4] [--encrypt] [--stop-at-partitions]}
shift
FS=btrfs ENCRYPT=0 STOP=0
while (($#)); do
    case $1 in
        --fs) FS=${2:?}; shift 2 ;;
        --encrypt) ENCRYPT=1; shift ;;
        --stop-at-partitions) STOP=1; shift ;;
        *) echo "unknown option $1" >&2; exit 2 ;;
    esac
done
[[ ${FS} =~ ^(btrfs|ext4)$ ]] || { echo "--fs must be btrfs or ext4" >&2; exit 2; }
cd -- "$(dirname -- "$(readlink -f -- "${BASH_SOURCE[0]}")")/.."
ENV=tests/vm/test-user.env
if [[ ! -f ${ENV} ]]; then
    (umask 077; python3 -c 'import secrets,string; print("TEST_USER=tester\nTEST_PASS="+"".join(secrets.choice(string.ascii_letters+string.digits) for _ in range(14)))' > "${ENV}")
fi
# shellcheck source=/dev/null
. "${ENV}"
mkdir -p tests/vm/shots
n=0
q() { tests/qmp.py "${NAME}" "$@"; }
shot() { n=$((n + 1)); q shot "tests/vm/shots/${NAME}-inst-$(printf %02d "${n}")-$1.png"; }
fill() { q click "$1" "$2"; sleep 0.3; q key ctrl a; q key delete; q type "$3"; sleep 0.3; }
next() { q click 1063 733; sleep "${1:-3}"; }

# Wait until the installer has finished its requirement checks: clicks and
# typing before that land in the language box. Needs root on the serial
# console (tests/serial.py NAME login root).
for _ in $(seq 60); do
    out=$(tests/serial.py "${NAME}" run 'grep -c "RequirementsChecker::finished" /root/.cache/calamares/session.log' 30 2>/dev/null) || true
    if grep -qx '[1-9][0-9]*' <<<"${out}"; then
        ready=1; break
    fi
    sleep 5
done
[[ ${ready:-0} == 1 ]] || { echo "installer not ready after 5 minutes" >&2; exit 1; }
sleep 2
q click 680 300; sleep 2; shot welcome      # focus (leaves the overview)
next; shot location
next; shot keyboard
next 4; shot partitions
if ((STOP)); then echo "stopped on the disk page"; exit 0; fi
q click 349 160; sleep 3; shot erase        # "Erase disk"
if [[ ${FS} == ext4 ]]; then
    q click 483 224; sleep 1; q key down; sleep 0.3; q key ret; sleep 2; shot fs-ext4   # file system list
fi
if ((ENCRYPT)); then
    q click 349 540; sleep 2                  # "Encrypt system"
    fill "${ENC_X1:-590}" "${ENC_Y:-542}" "${TEST_PASS}"
    fill "${ENC_X2:-829}" "${ENC_Y:-542}" "${TEST_PASS}"
    sleep 1; shot encrypt
fi
next; shot users
fill 440 133 "Test User"
fill 440 203 "${TEST_USER}"
fill 440 272 "moonrise-vm"
fill 440 341 "${TEST_PASS}"
fill 647 341 "${TEST_PASS}"
sleep 1; shot users-filled
next; shot summary
q click 1056 733; sleep 3; shot confirm      # "Install"
q click 853 450; sleep 5; shot installing   # "Install Now"
echo "installer started; screenshots in tests/vm/shots/${NAME}-inst-*.png"
