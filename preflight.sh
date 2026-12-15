#!/usr/bin/env bash
# Moonrise preflight: a READ-ONLY check of the build machine.
# It installs nothing, changes nothing, needs no sudo and sends nothing.
set -u

ok()   { printf '  [ OK ]   %s\n' "$*"; }
warn() { printf '  [ !! ]   %s\n' "$*"; }
info() { printf '  [ -- ]   %s\n' "$*"; }
head_() { printf '\n== %s ==\n' "$*"; }

head_ "System"
if [ -r /etc/os-release ]; then
    # shellcheck source=/dev/null
    info "OS: $(. /etc/os-release && printf '%s' "${PRETTY_NAME:-unknown}")"
fi
info "Kernel: $(uname -r)"
if [ "$(uname -m)" = x86_64 ]; then ok "x86_64"; else warn "$(uname -m): the AMD64 build needs x86_64"; fi

head_ "Processor and memory"
model=$(grep -m1 '^model name' /proc/cpuinfo 2>/dev/null | cut -d: -f2- | sed 's/^ *//')
info "CPU: ${model:-unknown} ($(nproc) threads)"
if grep -qwE 'vmx|svm' /proc/cpuinfo 2>/dev/null; then
    ok "CPU virtualisation is available"
else
    warn "No virtualisation flag: turn it on in the firmware settings"
fi
if [ -e /dev/kvm ]; then
    if [ -r /dev/kvm ] && [ -w /dev/kvm ]; then ok "/dev/kvm usable"; else warn "/dev/kvm exists but your user cannot use it"; fi
else
    warn "/dev/kvm missing: test VMs would be very slow"
fi
ram_gb=$(awk '/^MemTotal/ {printf "%d", $2/1024/1024}' /proc/meminfo)
if [ "${ram_gb:-0}" -ge 15 ]; then ok "RAM: about ${ram_gb} GB"; else warn "RAM: about ${ram_gb} GB (workable but tight below 16)"; fi

head_ "Disk space (this folder)"
free_gb=$(df -Pk . | awk 'NR==2 {printf "%d", $4/1024/1024}')
fstype=$(findmnt -no FSTYPE -T . 2>/dev/null || echo unknown)
info "Filesystem: ${fstype}"
if [ "${free_gb:-0}" -ge 80 ]; then ok "Free: ${free_gb} GB"; else warn "Free: ${free_gb} GB (80 GB or more recommended)"; fi

head_ "Tools"
if command -v pacman >/dev/null 2>&1; then
    for p in archiso mkinitcpio-archiso git squashfs-tools grub base-devel devtools qemu-desktop edk2-ovmf swtpm shellcheck namcap; do
        if pacman -Qq "$p" >/dev/null 2>&1; then
            ok "$p"
        elif command -v "$p" >/dev/null 2>&1; then
            ok "$p (command found)"
        else
            warn "$p not installed"
        fi
    done
    if pacman -Qq cachyos-keyring >/dev/null 2>&1; then ok "cachyos-keyring"; else warn "cachyos-keyring not installed"; fi
    levels=$(grep -oE '^\[cachyos[a-z0-9-]*\]' /etc/pacman.conf 2>/dev/null | tr '\n' ' ')
    info "CachyOS repos on this host: ${levels:-none found} (the ISO must use baseline only)"
else
    warn "pacman not found: this is not an Arch-based machine"
fi

head_ "Firmware (for information only; nothing here is changed)"
if [ -d /sys/firmware/efi ]; then
    ok "Booted in UEFI mode"
    sb=$(find /sys/firmware/efi/efivars -maxdepth 1 -name 'SecureBoot-*' 2>/dev/null | head -n1)
    if [ -n "$sb" ] && [ -r "$sb" ]; then
        val=$(od -An -t u1 "$sb" 2>/dev/null | awk '{print $NF}')
        if [ "$val" = 1 ]; then info "Secure Boot: on"; else info "Secure Boot: off"; fi
    else
        info "Secure Boot: could not read"
    fi
else
    info "Booted in legacy BIOS mode"
fi
if [ -r /sys/class/tpm/tpm0/tpm_version_major ]; then
    info "TPM version: $(cat /sys/class/tpm/tpm0/tpm_version_major)"
else
    info "TPM: not detected"
fi
if [ -n "$(ls -A /sys/class/iommu 2>/dev/null)" ]; then info "IOMMU: active"; else info "IOMMU: not active"; fi

head_ "Graphics and network hardware"
if command -v lspci >/dev/null 2>&1; then
    lspci -nn | grep -iE 'vga|3d controller|display|network|wireless' | sed 's/^/  /'
else
    info "lspci not found (package pciutils)"
fi

printf '\nDone. Nothing was changed.\n'
