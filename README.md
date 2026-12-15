# Moonrise

A desktop Linux system built on Arch Linux, with CachyOS kernels and packages,
GNOME, the Limine boot manager and Btrfs snapshots. Made by AndersXn Group.

**Status: pre-release.** Moonrise has been tested in virtual machines and on
one real laptop. There is no public download yet. See
[docs/test-results.md](docs/test-results.md) for what has been tested and
[docs/known-issues.md](docs/known-issues.md) for what has not.

## What it does

- **Simple install.** A themed Calamares installer: erase a disk or partition
  it by hand, Btrfs or ext4, optional disk encryption. When Windows is on the
  computer, it first explains how to keep Windows and save the BitLocker key,
  and afterwards adds Windows to the boot menu.
- **Undo for updates.** Every update takes a Btrfs snapshot first. Snapshots
  appear in the boot menu, and `moonrise undo` restores one.
- **Updater.** Shows Arch and CachyOS news before updating, checks the boot
  files afterwards, and never updates without being asked.
- **Welcome and App Library.** Light or dark, dock or taskbar layout, and a
  curated catalogue of apps from Arch, CachyOS and Flathub. Community (AUR)
  apps are opt-in and built by the user, with the build recipe shown first.
- **Gaming.** One-click Steam and the CachyOS gaming bundle, plus an
  anti-cheat screen that checks the computer and runs the Easy Anti-Cheat
  setup (Secure Boot, TPM and IOMMU required).
- **Doctor.** `moonrise report` writes a system report with personal details
  replaced by placeholders; `moonrise check wifi|audio|graphics|boot|...`
  explains problems in plain English.

## Building the ISO

Needs an Arch-based computer with `archiso`, about 15 GB of free space and an
internet connection.

```bash
pkgs/build.sh             # build Moonrise's own packages (as your user)
sudo ./build.sh           # development ISO (fast compression)
sudo ./build.sh --release # release ISO (xz, smaller, slower)
tests/check-iso.sh        # check the image (no SSH server, no keys, required tools)
```

The ISO is written to `out/`. Write it to a USB stick yourself and turn Secure
Boot off to start it (the ISO is not signed yet).

## Testing

Everything is tested in QEMU first, never on the build computer's own disks.

```bash
tests/run-vm.sh uefi NAME --iso out/FILE.iso   # also: bios, secboot, baseline
tests/drive-installer.sh NAME                  # click through the installer
tests/check-installed.sh                       # checklist, run inside the installed VM
```

Real-hardware checks: [docs/hardware-checklist.md](docs/hardware-checklist.md).

## Layout

| Folder | Contents |
|---|---|
| `iso/` | archiso profile: live system files, boot menus, installer settings |
| `packages/` | package lists for the image, with a reason per line |
| `apps/` | Moonrise's own programs: Welcome, App Library, Updater, Doctor, anti-cheat runner |
| `pkgs/` | PKGBUILDs for those programs, branding and os-release |
| `branding/` | logo, wallpapers and the script that makes every size |
| `data/` | the App Library catalogue |
| `tests/` | VM harness and checklists |
| `docs/` | decisions, test results, known issues, checklists |
| `vendor/` | third-party files kept unchanged (see each folder's `SOURCE.md`) |

## Licence

GPL-3.0 (see [LICENSE](LICENSE)). The live-ISO profile borrows from
CachyOS-Live-ISO (GPL-3.0) and archiso's `releng` profile; `vendor/` folders
keep their own licences.

## Credits

Arch Linux, CachyOS (repositories, kernels and the Easy Anti-Cheat tools),
archiso, Calamares, Limine, snapper and limine-snapper-sync, GNOME, Dash to
Dock, Dash to Panel and AppIndicator support. Moonrise is not affiliated with
Arch Linux or CachyOS.
