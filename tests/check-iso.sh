#!/usr/bin/env bash
# Release checks on the last built image, read from build.sh's work folder
# (work/mkarchiso/x86_64/airootfs). Read-only; runs as a normal user.
#   tests/check-iso.sh [--release]
# --release also fails on test-build markers and the serial console.
set -u
PROJECT=$(cd -- "$(dirname -- "$(readlink -f -- "${BASH_SOURCE[0]}")")/.." && pwd -P)
ROOT=${PROJECT}/work/mkarchiso/x86_64/airootfs
ISOFS=${PROJECT}/work/mkarchiso/iso
RELEASE=0; [[ ${1:-} == --release ]] && RELEASE=1
fails=0
pass() { printf 'PASS  %s\n' "$*"; }
fail() { printf 'FAIL  %s\n' "$*"; fails=$((fails + 1)); }
[[ -d ${ROOT}/var/lib/pacman/local ]] || { echo "no image in ${ROOT}; build first"; exit 2; }

# Host leak: CPU-level optimised packages
arches=$(awk '/^%ARCH%/{getline; print}' "${ROOT}"/var/lib/pacman/local/*/desc | sort | uniq -c)
if grep -qE '_v3|_v4|znver4' <<<"${arches}"; then fail "packages with optimised architecture: ${arches//$'\n'/, }"; else pass "only baseline architectures (${arches//$'\n'/, })"; fi

# pacman configuration of the image (= installed system)
conf=${ROOT}/etc/pacman.conf
if grep -qE '^Architecture = x86_64$' "${conf}"; then pass "image pacman.conf Architecture = x86_64"; else fail "image pacman.conf Architecture not baseline"; fi
if grep -qE '^\[moonrise-local\]|file://' "${conf}"; then fail "local development repository in image pacman.conf"; else pass "no local development repository in image pacman.conf"; fi
if grep -qiE '^\s*SigLevel\s*=.*Never' "${conf}"; then fail "SigLevel = Never in image"; else pass "no SigLevel = Never"; fi
if grep -qE '_v3|_v4|znver' "${conf}"; then fail "optimised repositories in image pacman.conf"; else pass "no optimised repositories in image pacman.conf"; fi

# SSH and keys
if compgen -G "${ROOT}/etc/systemd/system/*.wants/sshd.service" >/dev/null || compgen -G "${ROOT}/etc/systemd/system/*.wants/sshd.socket" >/dev/null; then fail "sshd enabled in image"; else pass "sshd not enabled"; fi
if compgen -G "${ROOT}/etc/ssh/ssh_host_*key" >/dev/null; then fail "SSH host keys in image"; else pass "no SSH host keys in image"; fi
if find "${ROOT}/root" "${ROOT}/etc/skel" -name 'authorized_keys' 2>/dev/null | grep -q .; then fail "authorized_keys in image"; else pass "no authorized_keys"; fi
if find "${ROOT}" -xdev \( -name '*.key' -o -name 'id_rsa' -o -name 'id_ed25519' -o -name '*.pem' \) -path '*moonrise*' 2>/dev/null | grep -q .; then fail "private key-like files under moonrise paths"; else pass "no private keys in our files"; fi

# Forbidden packages
for p in cachyos-hooks cachyos-hello gnome-software; do
    if [[ -d $(compgen -G "${ROOT}/var/lib/pacman/local/${p}-[0-9]*" | head -1) ]]; then fail "forbidden package ${p} present"; else pass "${p} absent"; fi
done

# Tools the installer runs on other systems' partitions (KPMcore calls them
# by name): without ntfsresize "Install alongside" cannot shrink Windows.
for t in ntfsresize mkntfs ntfs-3g mkfs.fat resize2fs btrfs cryptsetup os-prober; do
    if [[ -x ${ROOT}/usr/bin/${t} ]]; then pass "installer tool ${t} present"; else fail "installer tool ${t} missing"; fi
done

# GNOME extensions (brief section 8): every shipped extension must list the
# shipped GNOME Shell major version, or it is switched off by the Shell.
shell_desc=$(compgen -G "${ROOT}/var/lib/pacman/local/gnome-shell-[0-9]*/desc" | head -1)
if [[ -n ${shell_desc} ]]; then
    shell_ver=$(awk '/^%VERSION%/{getline; print}' "${shell_desc}"); shell_ver=${shell_ver#*:}; shell_major=${shell_ver%%.*}
    for md in "${ROOT}"/usr/share/gnome-shell/extensions/*/metadata.json; do
        [[ -f ${md} ]] || continue
        uuid=$(basename "$(dirname "${md}")")
        if python3 -I -c 'import json,sys; sys.exit(0 if sys.argv[2] in [str(v) for v in json.load(open(sys.argv[1]))["shell-version"]] else 1)' "${md}" "${shell_major}"; then
            pass "extension ${uuid} supports GNOME ${shell_major}"
        else
            fail "extension ${uuid} does not list GNOME ${shell_major}"
        fi
    done
else
    fail "gnome-shell not in image"
fi

# Boot entries name our kernels and keep copytoram=n
for f in "${ISOFS}"/loader/entries/*.conf "${ISOFS}"/boot/syslinux/archiso_sys-linux.cfg; do
    [[ -f ${f} ]] || continue
    grep -qiE 'vmlinuz-linux( |$)|initramfs-linux\.img' "${f}" && fail "$(basename "${f}") names Arch's linux kernel"
    grep -qE 'archisobasedir' "${f}" && ! grep -q 'copytoram=n' "${f}" && fail "$(basename "${f}") lacks copytoram=n"
done
pass "boot entries checked"
for k in linux-cachyos linux-cachyos-lts; do
    if [[ -f ${ISOFS}/arch/boot/x86_64/vmlinuz-${k} && -f ${ISOFS}/arch/boot/x86_64/initramfs-${k}.img ]]; then pass "ISO has kernel+initramfs for ${k}"; else fail "ISO missing kernel/initramfs for ${k}"; fi
done

if ((RELEASE)); then
    if [[ -e ${ROOT}/usr/share/moonrise/test-build ]]; then fail "test-build marker present in a release image"; else pass "no test-build marker"; fi
    if grep -rqs 'ttyS0' "${ISOFS}"/loader/entries/; then fail "serial console in release boot entries"; else pass "no serial console in boot entries"; fi
fi

echo
if ((fails)); then echo "RESULT: ${fails} check(s) FAILED"; exit 1; fi
echo "RESULT: all checks passed"
