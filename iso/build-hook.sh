#!/usr/bin/env bash
# Called by build.sh (as root) on the STAGING copy of the profile, before mkarchiso.
#   $1 = staging profile folder (inside work/), $2 = project folder
# Env: MOONRISE_TEST=1 for test builds.
set -euo pipefail
STAGE=$1
PROJECT=$2
[[ ${STAGE} == "${PROJECT}"/work/* && -f ${STAGE}/profiledef.sh ]] || { echo "build-hook: bad staging folder" >&2; exit 1; }

# 1. Package list: every packages/[0-9]*.txt, in order, names only
#    (mkarchiso keeps trailing blanks after stripping inline comments).
sed '/^[[:blank:]]*#/d;s/#.*//;s/[[:blank:]]//g;/^$/d' "${PROJECT}"/packages/[0-9]*.txt > "${STAGE}/packages.x86_64"
dups=$(sort "${STAGE}/packages.x86_64" | uniq -d)
[[ -z ${dups} ]] || { echo "build-hook: duplicate packages: ${dups}" >&2; exit 1; }

# 2. Local build-only repository [moonrise-local] for pinned packages.
LOCAL=${PROJECT}/work/localrepo
mkdir -p -- "${LOCAL}"
mapfile -t pins < <(sed '/^[[:blank:]]*#/d;s/#.*//;s/[[:blank:]]//g;/^$/d' "${PROJECT}/packages/pins.txt")
for url in "${pins[@]}"; do
    [[ ${url} == https://archive.archlinux.org/packages/* ]] || { echo "build-hook: pins must come from archive.archlinux.org: ${url}" >&2; exit 1; }
    f=${LOCAL}/$(basename -- "${url}")
    [[ -f ${f} ]] || curl -sfL --retry 3 -o "${f}" "${url}"
    [[ -f ${f}.sig ]] || curl -sfL --retry 3 -o "${f}.sig" "${url}.sig"
    pacman-key --verify "${f}.sig" "${f}" >/dev/null 2>&1 || { echo "build-hook: bad signature on ${f}" >&2; rm -f -- "${f}" "${f}.sig"; exit 1; }
done
rm -f -- "${LOCAL}"/moonrise-local.*
if ((${#pins[@]})); then
    repo-add -q "${LOCAL}/moonrise-local.db.tar.gz" "${LOCAL}"/*.pkg.tar.zst
    # Insert above [cachyos] so pinned versions win.
    sed -i "0,/^\[cachyos\]/s||[moonrise-local]\nSigLevel = Required DatabaseOptional\nServer = file://${LOCAL}\n\n[cachyos]|" "${STAGE}/pacman.conf"
    grep -q '^\[moonrise-local\]' "${STAGE}/pacman.conf"
fi

# 2b. Our own packages (pkgs/*/), built beforehand by the normal user with pkgs/build.sh,
#     served to this build only as [moonrise]. Unsigned for now (no signing key yet),
#     so the repo is a file:// folder inside work/ and never reaches the installed pacman.conf.
OWN=${PROJECT}/work/moonrise-repo
rm -rf -- "${OWN}"
mkdir -p -- "${OWN}"
for dir in "${PROJECT}"/pkgs/*/; do
    [[ -f ${dir}PKGBUILD ]] || continue
    name=$(sed -n 's/^pkgname=//p' "${dir}PKGBUILD")
    ver=$(sed -n 's/^pkgver=//p' "${dir}PKGBUILD")-$(sed -n 's/^pkgrel=//p' "${dir}PKGBUILD")
    pkg=${PROJECT}/work/pkgs/${name}-${ver}-any.pkg.tar.zst
    [[ -f ${pkg} ]] || { echo "build-hook: ${name} ${ver} not built; run pkgs/build.sh as your user" >&2; exit 1; }
    # Sources outside pkgs/ are named on a "# moonrise-sources:" line of the PKGBUILD.
    read -ra extra <<< "$(sed -n 's/^# moonrise-sources://p' "${dir}PKGBUILD")"
    paths=("${dir}")
    for e in "${extra[@]}"; do paths+=("${PROJECT}/${e}"); done
    newer=$(find "${paths[@]}" -type f -newer "${pkg}" -not -path '*/__pycache__/*' -print -quit)
    [[ -z ${newer} ]] || { echo "build-hook: ${newer} changed after ${name} was built; run pkgs/build.sh" >&2; exit 1; }
    cp -- "${pkg}" "${OWN}/"
done
if compgen -G "${OWN}/*.pkg.tar.zst" >/dev/null; then
    repo-add -q "${OWN}/moonrise.db.tar.gz" "${OWN}"/*.pkg.tar.zst
    sed -i "0,/^\[cachyos\]/s||[moonrise]\nSigLevel = Optional TrustAll\nServer = file://${OWN}\n\n[cachyos]|" "${STAGE}/pacman.conf"
    grep -q '^\[moonrise\]' "${STAGE}/pacman.conf"
fi

# 3. Offline package folder for the installer (verified by pacman on download).
OFFLINE=${STAGE}/airootfs/opt/moonrise/offline-pkgs
DB=${PROJECT}/work/offline-db
mkdir -p -- "${OFFLINE}" "${DB}"
mapfile -t offline < <(sed '/^[[:blank:]]*#/d;s/#.*//;/^[[:blank:]]*$/d;s/[[:blank:]]//g' "${PROJECT}/packages/offline.txt")
pacman --config "${STAGE}/pacman.conf" --dbpath "${DB}" -Sy --noconfirm >/dev/null
pacman --config "${STAGE}/pacman.conf" --dbpath "${DB}" --cachedir "${OFFLINE}" \
    -Sw --noconfirm --nodeps --nodeps "${offline[@]}"
rm -f -- "${OFFLINE}"/*.part
for p in "${offline[@]}"; do
    compgen -G "${OFFLINE}/${p}-[0-9]*.pkg.tar.zst" >/dev/null || { echo "build-hook: ${p} not downloaded" >&2; exit 1; }
done
ls -1 "${OFFLINE}" > "${STAGE}/offline-pkgs.txt"

# 4. Installer branding, generated from branding/src by branding/make-assets.py
#    (run as the normal user; this hook only copies the results).
BR=${PROJECT}/branding
AIR=${STAGE}/airootfs
for f in logo.png icon.png welcome.png sidebar.jpg slide-1.webp slide-2.webp slide-3.webp slide-4.webp; do
    [[ -f ${BR}/installer/${f} ]] || { echo "build-hook: missing branding/installer/${f}; run branding/make-assets.py" >&2; exit 1; }
done
install -Dm644 -t "${AIR}/usr/share/moonrise/calamares/branding/moonrise" "${BR}"/installer/*
# Wallpapers, logos, icons and the default-settings override are in the
# moonrise-branding package (pkgs/moonrise-branding); only the installer's
# branding is copied here (the installer removes it after installing).

# 5. Test builds: serial console in the installed system and a marker file.
if [[ ${MOONRISE_TEST:-0} == 1 ]]; then
    sed -i 's/^kernelParams: \[ "quiet", "loglevel=3", "nowatchdog" \]/kernelParams: [ "quiet", "loglevel=3", "nowatchdog", "console=tty0", "console=ttyS0,115200" ]/' \
        "${STAGE}/airootfs/usr/share/moonrise/calamares/modules/bootloader.conf"
    grep -q 'ttyS0' "${STAGE}/airootfs/usr/share/moonrise/calamares/modules/bootloader.conf"
    echo "This is a Moonrise TEST build (serial console enabled). Never release it." \
        > "${STAGE}/airootfs/usr/share/moonrise/test-build"
fi
