# ARM64 preview plan (stage 11, brief section 14)

Status 2026-12-15: **plan only; nothing built, nothing tested.** Stage 11 needs
owner decisions first (below), and the brief says to ask before using any
online build service.

## What the preview is

- A separate live-USB build for Snapdragon laptops, labelled "untested
  preview", **with the installer removed**. Windows stays on test machines.
- Arch Linux ARM userspace (CachyOS repositories are x86_64 only) and a
  Snapdragon-capable kernel. Which kernel tree and which laptops are maintained
  must be researched again at build time; nothing here claims current support.
- Moonrise's own pieces that would come across unchanged (all `arch=('any')`):
  `moonrise-release`, `moonrise-branding`, `moonrise-doctor` (report button),
  Welcome and App Library (App Library must hide apps without ARM builds: the
  Flathub API's `arches` field, and pacman's own repo for ARM).
  Not on ARM64: anti-cheat (`moonrise-eac-tools`), Fortnite, the CachyOS
  gaming bundle; gaming marked experimental.
- Per-model device trees and firmware copied from the laptop's Windows
  partition at first boot; study `omacom-io/omarchy-iso` (MIT) for device-tree
  matching and firmware extraction, without pointing users at its repositories.
- The image includes `moonrise report`, a short test checklist and a list of
  working models filled only from real reports.

## Pass condition and how to test it

"Boots in an ARM emulator; installer absent": `qemu-system-aarch64 -machine virt`
with UEFI firmware (`edk2-aarch64`, package to verify) booting the image to the
desktop, plus a check that no Calamares files are in the image. An emulator
cannot prove any Snapdragon hardware works.

## Build options (owner to choose)

1. **Native ARM build machine** (any recent ARM64 Linux box or a Snapdragon
   laptop running Linux): fastest and most reliable. Needs hardware.
2. **Hosted ARM runner** (an online CI service with ARM64 machines): needs the
   owner's account and OK, and the build scripts would leave this machine.
3. **Emulated build on this laptop** (`qemu-user-static` + binfmt): no new
   hardware, but slow (hours) and known to fail on some packages; it also needs
   host changes (binfmt registration), which the safety rules require asking
   about first.

## Questions for the owner

1. Which build option above, and if hosted, which service?
2. Which Snapdragon laptop model(s) should the first preview target?
3. OK to spend build time on ARM64 before stage 9 (real AMD64 hardware) passes?
