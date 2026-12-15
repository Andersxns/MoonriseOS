#!/usr/bin/env bash
# Turn the EMPTY virtual disk of a test VM into a Windows-style disk, for the
# stage 5 dual-boot test. Runs INSIDE the VM, in the Moonrise live session, as
# root (push it with tests/serial.py NAME push). Refuses anywhere else.
#
# Layout, like a small Windows 11 install:
#   1  100 MiB  EFI system partition (FAT32, label SYSTEM) with a stand-in
#               \EFI\Microsoft\Boot\bootmgfw.efi (systemd-boot showing a menu
#               titled "Stand-in Windows Boot Manager") and \EFI\Boot\bootx64.efi
#   2   16 MiB  Microsoft reserved
#   3   rest    NTFS "Windows" with \Windows\System32\stand-in.txt
# Plus a firmware boot entry "Windows Boot Manager" (in the VM's own NVRAM).
# Prints the sha256 of every file on the ESP: compare them after installing.
set -euo pipefail
DISK=/dev/vda
die() { echo "make-dualboot-disk: $*" >&2; exit 1; }
[[ ${EUID} -eq 0 ]] || die "run as root"
[[ -d /run/archiso ]] || die "only in the Moonrise live session"
[[ $(systemd-detect-virt) != none ]] || die "only inside a virtual machine"
[[ -b ${DISK} ]] || die "no ${DISK}"
size=$(blockdev --getsize64 "${DISK}")
((size <= 128 * 1024 ** 3)) || die "${DISK} is larger than 128 GiB: not a test disk"
if [[ -n $(lsblk -nro NAME "${DISK}" | tail -n +2) || -n $(blkid -p "${DISK}" 2>/dev/null) ]]; then
    die "${DISK} is not empty"
fi
[[ -f /usr/lib/systemd/boot/efi/systemd-bootx64.efi ]] || die "no systemd-boot EFI file in the live image"

sgdisk -o "${DISK}"
sgdisk -n 1:0:+100M -t 1:ef00 -c 1:"EFI system partition" \
       -n 2:0:+16M -t 2:0c01 -c 2:"Microsoft reserved partition" \
       -n 3:0:0 -t 3:0700 -c 3:"Basic data partition" "${DISK}"
udevadm settle
mkfs.fat -F 32 -n SYSTEM "${DISK}1"
mkntfs -Q -L Windows "${DISK}3"

m=$(mktemp -d)
mount "${DISK}1" "${m}"
install -Dm644 /usr/lib/systemd/boot/efi/systemd-bootx64.efi "${m}/EFI/Microsoft/Boot/bootmgfw.efi"
install -Dm644 /usr/lib/systemd/boot/efi/systemd-bootx64.efi "${m}/EFI/Boot/bootx64.efi"
mkdir -p "${m}/loader/entries"
printf 'timeout menu-force\nconsole-mode keep\n' > "${m}/loader/loader.conf"
# An entry systemd-boot lists (it points at itself, so choosing it just reloads).
printf 'title Stand-in Windows Boot Manager\nefi /EFI/Microsoft/Boot/bootmgfw.efi\n' > "${m}/loader/entries/windows.conf"
echo "Moonrise stand-in for Windows' boot files" > "${m}/EFI/Microsoft/Boot/BCD"
sync
echo "== ESP files (sha256)"
(cd "${m}" && find . -type f -print0 | sort -z | xargs -0 sha256sum)
umount "${m}"

mount "${DISK}3" "${m}"
mkdir -p "${m}/Windows/System32"
echo "stand-in Windows system folder" > "${m}/Windows/System32/stand-in.txt"
umount "${m}"
rmdir "${m}"

efibootmgr --quiet --create --disk "${DISK}" --part 1 --label "Windows Boot Manager" \
    --loader '\EFI\Microsoft\Boot\bootmgfw.efi'
echo "== firmware entries"
efibootmgr | grep -iE 'windows|bootorder'
echo "== layout"
lsblk -o NAME,SIZE,FSTYPE,LABEL,PARTLABEL "${DISK}"
echo "DUALBOOT-DISK-READY"
