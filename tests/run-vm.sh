#!/usr/bin/env bash
# Start a Moonrise test VM in QEMU. Never touches real disks: every disk image
# must live inside tests/vm/ of this project.
#
# Usage: tests/run-vm.sh MODE NAME [options]
#   MODE   uefi | bios | secboot (UEFI + Secure Boot firmware + TPM 2.0) | baseline (UEFI, -cpu qemu64)
#   NAME   short name; files go to tests/vm/NAME.*
# Options:
#   --iso FILE        attach an ISO as a CD-ROM
#   --disk-size SIZE  create tests/vm/NAME.qcow2 with this size if missing (default 40G)
#   --no-disk         no hard disk
#   --boot cd|disk    boot order (default: cd if --iso given, else disk)
#   --mem MB          RAM (default 2560)
#   --cpus N          (default 2)
#   --res WxH         screen size (default 1366x768)
#   --ssh-port N      forward host port N to guest port 22
#   --fg              stay in the foreground (default: daemonize)
#   --extra-disk FILE attach another qcow2 from tests/vm/ (e.g. a prepared dual-boot disk)
#   --gui             show the VM in a window on the desktop (default: no window)
#
# Produces: tests/vm/NAME.serial.log, tests/vm/NAME.serial (serial socket, see tests/serial.py),
#           tests/vm/NAME.qmp (QMP socket),
#           tests/vm/NAME.pid. Drive it with tests/qmp.py.
# QEMU options use commas inside single arguments on purpose.
# shellcheck disable=SC2054
set -euo pipefail

die() { printf 'run-vm.sh: %s\n' "$*" >&2; exit 1; }

PROJECT=$(cd -- "$(dirname -- "$(readlink -f -- "${BASH_SOURCE[0]}")")/.." && pwd -P)
VMDIR=${PROJECT}/tests/vm
mkdir -p -- "${VMDIR}"

MODE=${1:-}; NAME=${2:-}
[[ ${MODE} =~ ^(uefi|bios|secboot|baseline)$ ]] || die "MODE must be uefi, bios, secboot or baseline"
[[ ${NAME} =~ ^[A-Za-z0-9_-]+$ ]] || die "NAME must be letters, digits, - or _"
shift 2

ISO=""; DISK_SIZE=40G; NODISK=0; BOOT=""; MEM=2560; CPUS=2; RES=1366x768; SSH_PORT=""; FG=0; EXTRA=""; DISPLAY_OPT=none
while (($#)); do
    case $1 in
        --iso) ISO=$(readlink -f -- "$2"); shift ;;
        --disk-size) DISK_SIZE=$2; shift ;;
        --no-disk) NODISK=1 ;;
        --boot) BOOT=$2; shift ;;
        --mem) MEM=$2; shift ;;
        --cpus) CPUS=$2; shift ;;
        --res) RES=$2; shift ;;
        --ssh-port) SSH_PORT=$2; shift ;;
        --fg) FG=1 ;;
        --gui) DISPLAY_OPT=gtk,zoom-to-fit=on,show-menubar=on ;;
        --extra-disk) EXTRA=$(readlink -f -- "$2"); shift ;;
        *) die "unknown option $1" ;;
    esac
    shift
done
[[ -z ${ISO} || -f ${ISO} ]] || die "ISO not found: ${ISO}"
if [[ -z ${BOOT} ]]; then
    if [[ -n ${ISO} ]]; then BOOT="cd"; else BOOT="disk"; fi
fi

PIDFILE=${VMDIR}/${NAME}.pid
if [[ -f ${PIDFILE} ]] && kill -0 "$(cat -- "${PIDFILE}")" 2>/dev/null; then
    die "VM ${NAME} is already running (pid $(cat -- "${PIDFILE}"))"
fi

# secboot: an emulated Intel IOMMU gives the guest a DMAR ACPI table, which the
# anti-cheat setup requires (stage 8). It must come before other PCI devices
# and needs the split irqchip.
IOMMU=()
[[ ${MODE} == secboot ]] && IOMMU=(-machine kernel-irqchip=split -device intel-iommu,intremap=on)
args=(qemu-system-x86_64 -name "moonrise-${NAME}" -machine q35,accel=kvm -m "${MEM}" -smp "${CPUS}" "${IOMMU[@]}"
      -device "virtio-vga,xres=${RES%x*},yres=${RES#*x}" -display "${DISPLAY_OPT}"
      -device qemu-xhci -device usb-tablet -device usb-kbd
      -device virtio-rng-pci
      -chardev "socket,id=ser0,path=${VMDIR}/${NAME}.serial,server=on,wait=off,logfile=${VMDIR}/${NAME}.serial.log,logappend=on"
      -serial chardev:ser0
      -qmp "unix:${VMDIR}/${NAME}.qmp,server=on,wait=off"
      -pidfile "${PIDFILE}")

if [[ ${MODE} == baseline ]]; then args+=(-cpu qemu64); else args+=(-cpu host); fi

NET="user,model=virtio-net-pci"
[[ -n ${SSH_PORT} ]] && NET+=",hostfwd=tcp:127.0.0.1:${SSH_PORT}-:22"
args+=(-nic "${NET}")

OVMF=/usr/share/edk2/x64
case ${MODE} in
    uefi|baseline)
        [[ -f ${VMDIR}/${NAME}.vars.fd ]] || cp -- "${OVMF}/OVMF_VARS.4m.fd" "${VMDIR}/${NAME}.vars.fd"
        args+=(-drive "if=pflash,format=raw,readonly=on,file=${OVMF}/OVMF_CODE.4m.fd"
               -drive "if=pflash,format=raw,file=${VMDIR}/${NAME}.vars.fd") ;;
    secboot)
        # Secure Boot firmware. Keys are NOT enrolled here; stage 8 adds an enrolled vars file.
        [[ -f ${VMDIR}/${NAME}.vars.fd ]] || cp -- "${OVMF}/OVMF_VARS.4m.fd" "${VMDIR}/${NAME}.vars.fd"
        args+=(-machine smm=on -global driver=cfi.pflash01,property=secure,value=on
               -drive "if=pflash,format=raw,unit=0,readonly=on,file=${OVMF}/OVMF_CODE.secboot.4m.fd"
               -drive "if=pflash,format=raw,unit=1,file=${VMDIR}/${NAME}.vars.fd")
        TPMDIR=${VMDIR}/${NAME}.tpm
        mkdir -p -- "${TPMDIR}"
        swtpm socket --tpmstate "dir=${TPMDIR}" --ctrl "type=unixio,path=${TPMDIR}/swtpm.sock" \
            --tpm2 --daemon --pid "file=${TPMDIR}/swtpm.pid"
        args+=(-chardev "socket,id=chrtpm,path=${TPMDIR}/swtpm.sock"
               -tpmdev emulator,id=tpm0,chardev=chrtpm -device tpm-tis,tpmdev=tpm0) ;;
    bios) : ;;
esac

if ((! NODISK)); then
    DISK=${VMDIR}/${NAME}.qcow2
    [[ -f ${DISK} ]] || qemu-img create -q -f qcow2 "${DISK}" "${DISK_SIZE}"
    args+=(-drive "file=${DISK},if=virtio,format=qcow2,cache=unsafe")
fi
if [[ -n ${EXTRA} ]]; then
    [[ ${EXTRA} == "${VMDIR}"/* ]] || die "--extra-disk must be inside tests/vm/"
    args+=(-drive "file=${EXTRA},if=virtio,format=qcow2")
fi
[[ -n ${ISO} ]] && args+=(-drive "file=${ISO},media=cdrom,readonly=on,if=none,id=cd0" -device ide-cd,drive=cd0,bus=ide.0)
if [[ ${BOOT} == cd ]]; then args+=(-boot order=dc,menu=off); else args+=(-boot order=cd,menu=off); fi

: > "${VMDIR}/${NAME}.serial.log"
if ((FG)); then
    exec "${args[@]}"
else
    "${args[@]}" -daemonize
    echo "started ${NAME} (pid $(cat -- "${PIDFILE}")); serial: tests/vm/${NAME}.serial.log; qmp: tests/vm/${NAME}.qmp"
fi
