#!/usr/bin/env bash
# Wait for the installer in test VM NAME to finish or fail (needs root on the
# serial console: tests/serial.py NAME login root). Exit 0 = installed.
#   tests/wait-install.sh NAME [TIMEOUT_SECONDS]
set -uo pipefail
NAME=${1:?usage: wait-install.sh NAME [TIMEOUT]}
TIMEOUT=${2:-3600}
cd -- "$(dirname -- "$(readlink -f -- "${BASH_SOURCE[0]}")")/.." || exit 2
end=$((SECONDS + TIMEOUT))
# shellcheck disable=SC2016  # expanded inside the VM
# Done = the last job of however many there are has started ("( N / N )")
# and the target is unmounted.
probe='L=/root/.cache/calamares/session.log
if grep -q "ERROR: Installation failed" $L; then echo STATE=failed
elif grep -qE "Starting job .*\\( ([0-9]+) / \\1 \\)" $L && ! findmnt -rn -o TARGET | grep -q calamares-root; then echo STATE=done
else echo STATE=running; fi
grep "Starting job" $L | tail -1'
while ((SECONDS < end)); do
    out=$(tests/serial.py "${NAME}" run "${probe}" 90 2>&1) || true
    case ${out} in
        *STATE=done*) echo "${out}"; exit 0 ;;
        *STATE=failed*)
            echo "${out}"
            tests/serial.py "${NAME}" run 'grep -nE "==> ERROR|ERROR:|Traceback" /root/.cache/calamares/session.log | tail -15' 60
            exit 1 ;;
    esac
    printf '%s %s\n' "$(date +%T)" "$(grep 'Starting job' <<<"${out}" | tail -1)"
    sleep 30
done
echo "timed out after ${TIMEOUT}s"
exit 2
