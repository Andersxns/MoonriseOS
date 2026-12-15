#!/usr/bin/env bash
# Build every MoonriseOS package in pkgs/*/ as the NORMAL user (makepkg refuses root).
# --nodeps: our packages build nothing, and their run-time dependencies (each other,
# GTK) need not be installed on the build machine.
# Results go to work/pkgs/; iso/build-hook.sh turns them into the build-only [moonrise] repo.
# Usage: pkgs/build.sh
set -euo pipefail
((EUID != 0)) || { echo "pkgs/build.sh: run as your normal user, not root" >&2; exit 1; }
PROJECT=$(cd -- "$(dirname -- "$(readlink -f -- "${BASH_SOURCE[0]}")")/.." && pwd -P)
OUT=${PROJECT}/work/pkgs
mkdir -p -- "${OUT}" "${PROJECT}/work/pkgbuild"
for dir in "${PROJECT}"/pkgs/*/; do
    [[ -f ${dir}PKGBUILD ]] || continue
    (cd -- "${dir}" && PKGDEST=${OUT} BUILDDIR=${PROJECT}/work/pkgbuild SRCDEST=${PROJECT}/work/pkgbuild \
        makepkg --force --clean --cleanbuild --nodeps)
done
