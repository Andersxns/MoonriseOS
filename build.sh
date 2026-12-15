#!/usr/bin/env bash
# Moonrise ISO build. Run as root:  sudo ./build.sh [--test] [--release] [--profile DIR]
#
#   --test      test build: serial console (console=ttyS0) on every boot entry
#   --release   xz compression (slow, small). Default is fast zstd for development.
#   --profile   archiso profile folder, relative to the project (default: iso)
#
# Safety: every path this script writes to or deletes is checked to be inside
# $PROJECT/work or $PROJECT/out, and nothing is deleted while anything is
# still mounted inside the work folder.
set -euo pipefail

die() { printf 'build.sh: %s\n' "$*" >&2; exit 1; }

[[ ${EUID} -eq 0 ]] || die "run as root (sudo ./build.sh)"

PROJECT=$(cd -- "$(dirname -- "$(readlink -f -- "${BASH_SOURCE[0]}")")" && pwd -P)
[[ -n ${PROJECT} && ${PROJECT} != / && -f ${PROJECT}/build.sh && -f ${PROJECT}/iso/profiledef.sh ]] \
    || die "cannot find the project folder"

MODE_TEST=0
MODE_RELEASE=0
PROFILE_REL=iso
while (($#)); do
    case $1 in
        --test) MODE_TEST=1 ;;
        --release) MODE_RELEASE=1 ;;
        --profile) shift; PROFILE_REL=${1:?--profile needs a folder} ;;
        *) die "unknown option: $1" ;;
    esac
    shift
done

PROFILE_SRC=$(readlink -f -- "${PROJECT}/${PROFILE_REL}")
[[ ${PROFILE_SRC} == "${PROJECT}"/* && -f ${PROFILE_SRC}/profiledef.sh ]] \
    || die "profile not found inside the project: ${PROFILE_REL}"

WORK_ROOT=${PROJECT}/work
OUT=${PROJECT}/out
STAGE=${WORK_ROOT}/profile
MKWORK=${WORK_ROOT}/mkarchiso
mkdir -p -- "${WORK_ROOT}" "${OUT}"

# Refuse to delete anything unless it is a real folder strictly inside work/
# and nothing is mounted at or below it.
safe_rm() {
    local target
    target=$(readlink -f -- "$1")
    [[ -n ${target} ]] || die "safe_rm: empty path"
    [[ ${target} == "${WORK_ROOT}"/?* ]] || die "safe_rm: refusing path outside work/: ${target}"
    [[ -e ${target} ]] || return 0
    if findmnt -rn -o TARGET | awk -v t="${target}" 'index($0, t) == 1 { found = 1 } END { exit !found }'; then
        findmnt -rn -o TARGET | grep -F -- "${target}" >&2 || true
        die "safe_rm: something is still mounted inside ${target}; unmount it first, nothing was deleted"
    fi
    rm -rf --one-file-system -- "${target}"
}

STAMP=$(date -u +%Y%m%d-%H%M%S)
LOG=${OUT}/build-${STAMP}.log
exec > >(tee -a -- "${LOG}") 2>&1
echo "== Moonrise build ${STAMP}: profile=${PROFILE_REL} test=${MODE_TEST} release=${MODE_RELEASE}"

safe_rm "${STAGE}"
safe_rm "${MKWORK}"
# Record the commit now: the build copies the tree here, and it may change
# (new commits) during the hour mkarchiso runs.
SRC_COMMIT=$(git -C "${PROJECT}" rev-parse HEAD 2>/dev/null || echo "no-commit")
SRC_STATUS=$(git -C "${PROJECT}" status --porcelain 2>/dev/null || true)
cp -a -- "${PROFILE_SRC}" "${STAGE}"

# Build-time edits happen only on the staging copy, never on the profile in git.
if ((MODE_RELEASE)); then
    sed -i "s/^airootfs_image_tool_options=.*/airootfs_image_tool_options=('-comp' 'xz' '-Xbcj' 'x86' '-b' '1M' '-Xdict-size' '1M')/" "${STAGE}/profiledef.sh"
else
    sed -i "s/^airootfs_image_tool_options=.*/airootfs_image_tool_options=('-comp' 'zstd' '-Xcompression-level' '3' '-b' '1M')/" "${STAGE}/profiledef.sh"
fi
if ((MODE_TEST)); then
    printf '\n# added by build.sh --test\nkernel_params_x86_64="console=tty0 console=ttyS0,115200"\n' >> "${STAGE}/profiledef.sh"
    sed -i 's/^iso_version="\(.*\)"$/iso_version="\1-test"/' "${STAGE}/profiledef.sh"
fi
# A hook in the profile may adjust the staging copy (kept small and reviewed).
if [[ -x ${STAGE}/build-hook.sh ]]; then
    MOONRISE_TEST=${MODE_TEST} "${STAGE}/build-hook.sh" "${STAGE}" "${PROJECT}"
fi

# Move earlier ISOs aside (a rename keeps files that running test VMs still read).
mkdir -p -- "${OUT}/old"
find "${OUT}" -maxdepth 1 -name '*.iso' -exec mv -t "${OUT}/old/" -- {} +

rc=0
mkarchiso -v -w "${MKWORK}" -o "${OUT}" "${STAGE}" || rc=$?

# The work folder is kept for inspection (release checks read it); it is
# removed safely at the start of the next build. Warn if anything is still mounted.
if grep -qF -- "${WORK_ROOT}" < <(findmnt -rn -o TARGET); then
    echo "WARNING: mounts still inside ${WORK_ROOT}:" >&2
    findmnt -rn -o TARGET | grep -F -- "${WORK_ROOT}" >&2
fi
((rc == 0)) || die "mkarchiso failed with code ${rc}; log: ${LOG}"

ISO=$(find "${OUT}" -maxdepth 1 -name '*.iso' -newer "${LOG}" -printf '%T@ %p\n' | sort -n | tail -1 | cut -d' ' -f2-)
[[ -n ${ISO} ]] || ISO=$(find "${OUT}" -maxdepth 1 -name '*.iso' -printf '%T@ %p\n' | sort -n | tail -1 | cut -d' ' -f2-)
[[ -f ${ISO} ]] || die "no ISO found in ${OUT}"

( cd -- "${OUT}" && sha256sum -- "$(basename -- "${ISO}")" > "$(basename -- "${ISO}").sha256" )
printf '%s\n' "${SRC_COMMIT}" > "${ISO}.commit"
[[ -z ${SRC_STATUS} ]] || printf '%s\n' "${SRC_STATUS}" >> "${ISO}.commit"
PKGLIST=$(find "${OUT}" "${MKWORK}" -maxdepth 4 -name 'pkglist.x86_64.txt' 2>/dev/null | head -1)
if [[ -n ${PKGLIST} ]]; then cp -- "${PKGLIST}" "${ISO}.packages"; fi

if [[ -n ${SUDO_UID:-} && -n ${SUDO_GID:-} ]]; then
    chown -R "${SUDO_UID}:${SUDO_GID}" -- "${OUT}"
fi
echo "== Built: ${ISO} ($(du -h -- "${ISO}" | cut -f1))"
echo "== Log: ${LOG}"
