# Known issues

- **Acer laptop Wi-Fi (MediaTek MT7902, 14c3:7902)** needs kernel 7.1 or newer. The LTS entry (`linux-cachyos-lts`, 6.18) will probably have no Wi-Fi on it. The default kernel (7.3) should. Untested on the live USB.
- **The ISO is not Secure Boot signed.** Users must turn Secure Boot off to boot the USB.
- **Older NVIDIA (Maxwell, Pascal, Volta and earlier)** is not handled yet. Untested; a VM cannot test it.
- **kpmcore pin (build-time workaround).** See `docs/decisions.md`. Until CachyOS rebuilds `cachyos-calamares`, the live image carries kpmcore 26.08.3. It is removed together with Calamares on the installed system.
- **`systemd-loop@…sr0.service` shows as failed in the live session** (QEMU and probably real optical drives): systemd's udev rule tries to attach the ISO 9660 CD as a disk image and `systemd-dissect` finds no partitions. Harmless, live session only. Not yet masked.
- **Installs in the test VM are slow on the build laptop** (7.6 GB RAM, host swapping while a 2.5 GB VM runs). Not a Moonrise problem; times measured there are not representative.
- **Early boot log says `cachyos` as host name.** `linux-cachyos` is built with `CONFIG_DEFAULT_HOSTNAME="cachyos"`, so the first kernel/initramfs log lines show it until systemd applies `/etc/hostname`. Cosmetic; fixing it needs our own kernel build. Not visible in the desktop.
- **Booting a read-only snapshot reports `degraded`:** `systemd-remount-fs.service` fails because `/` is an overlay while fstab names `subvol=/@`. The snapshot boots and works; the restore tool runs fine from it. Upstream behaviour of the overlay hook. Could be hidden later with a drop-in; untested.
- **Snapshot restore is a terminal dialogue** (`limine-snapper-restore` / `limine-snapper-sync --restore`): asks r/l/c, a description, then reboot Y/n. Fine for now; a graphical prompt belongs to the Moonrise tools stage.

## Fixed: BIOS install failed at "Setting up boot entries" (2026-12-14, build 4)
Calamares' boot loader step writes `limine.conf` to the `efiSystemPartition` setting even on BIOS. `partition-bios.conf` did not set it, so the default `/boot/efi` was used: `limine.conf`, `limine-bios.sys` and `ESP_PATH` all pointed at `/boot/efi`, and `moonrise-target-finish` stopped with "can't read /boot/limine.conf". Fix: `efiSystemPartition: "/boot"` in `partition-bios.conf`, and the finish script now says clearly where the config went if this happens again. The installer also put EFI files (`EFI/BOOT/BOOTX64.EFI`) on the BIOS `/boot` partition; harmless, recheck after the fix.

## Fixed: restart after undo went back into the snapshot (2026-12-14; confirmed from the 20:44 ISO in `s9-uefi`)
Calamares' Limine module writes `remember_last_entry: yes`, so after `moonrise undo` (or any one-off snapshot boot) Limine kept starting the read-only snapshot; running `undo` again there would repeat the restore. `moonrise-target-finish` now sets `remember_last_entry: no`; checklist line added. Checked by hand in VM `s8-uefi`. Trade-off: someone who prefers the LTS kernel picks it each boot (or changes `default_entry`).

## Fixed: rollback left pacman locked (2026-12-14; confirmed from the 20:44 ISO in `s9-uefi`)
Restoring a snap-pac "pre" snapshot brings back `/var/lib/pacman/db.lck`, because that snapshot was taken while pacman held the lock. limine-snapper-sync removes it at boot only while its watcher keeps running, which needs `inotify-tools`. That package was missing, so after the stage 2 rollback pacman said "unable to lock database". Fix: `inotify-tools` added to the base image; checked in the VM by planting a stale lock and rebooting (lock gone, watcher active). New checklist lines cover both. Needs the next ISO build and a rollback rerun to close.

## Fixed in the VM, not yet in an ISO: system identity said "Arch Linux"
Now set by `moonrise-release` (see decisions). Tested by installing the package into the stage 2 BIOS VM; the next ISO build carries it.

## Fixed: `moonrise snapshot` entries missing from the boot menu (2026-12-15, ISO 00:56, `s10-uefi`)
Doctor 0.1-4 creates snapshots through snapperd (no `--no-dbus`), so limine-snapper-sync's plugin adds the entry. Snapshot 6 appeared in the menu; also on LUKS (`s12-luks`).

## Fixed (found 2026-12-15; confirmed from the 03:55 ISO in `s15-dual` and `s14-sb`)
- **No NTFS shrinking:** Arch moved `ntfsresize`, `mkntfs` and `ntfsfix` from `ntfs-3g` into `ntfsprogs` (2026.11.30). Without them the installer cannot shrink Windows. `ntfsprogs` added to `packages/00-base.txt`; both checklists now test for the tools.
- **No Windows entry in the boot menu:** limine-entry-tool only looks on its own EFI partition. `moonrise-target-finish` now adds "Windows" for every other EFI partition holding `bootmgfw.efi`. Confirmed in `s15-dual`: the installer added the entry and it starts the stand-in loader.
- **No BitLocker warning:** new `moonrise-windows-notice` before the installer when NTFS or BitLocker is found (confirmed on the 03:55 ISO).
- Dash to Panel "has been updated" notice on first Taskbar use; repeated bundle text in Welcome; AUR dialog facts line looked selected; "Press Enter to close this window" did nothing. App Library 0.1-4, Welcome 0.1-4, eac-tools 1.4.9-2.

## Open
- **"Install alongside" cannot be used next to Windows (owner decision).** Calamares' alongside mode only reuses the existing EFI partition and refuses Windows' 100–300 MB one ("too small, recommended 4096 MiB, please use manual partition"); it has no setting to create a second one. Windows is never touched. The working route is manual partitioning (tested): shrink NTFS, new 4096 MiB FAT32 `/boot` with the boot flag, Btrfs `/`; the new Windows notice explains these steps. Options: (a) keep manual + notice (now); (b) patch Calamares' alongside mode to create a second EFI partition (C++, our own cachyos-calamares build to maintain); (c) a Moonrise helper in the live session that does the shrink and partitioning, then hands Calamares a ready layout.
- **Calamares crashed once on the encryption passphrase** (cachyos-calamares 3.4.2-10, SIGSEGV in the partition preview when both fields matched after being cleared and retyped). Not reproduced in 3 more tries. If it happens, restart the installer; nothing is written before Install.
- **Encrypted installs boot with a plain text passphrase prompt** (no boot splash). Works; looks bare.
- **Installed systems have no pacman sync databases** until the first update. App Library, the Updater and the helpers always run `pacman -Syu`; a plain `pacman -S name` in a terminal says "target not found" until then. Leaving them out avoids stale databases (partial upgrades).
- **No `evolution-data-server`** (decision): GNOME's calendar helper logs a missing library when the clock menu opens; the menu works. Installing GNOME Calendar brings it in.
- **Anti-cheat entries carry CachyOS names.** `eac-setup` (kept unchanged, see decisions) creates a firmware entry "CachyOS EAC" and a systemd-boot entry "CachyOS (EAC)", and `limine-update` lists the EAC kernel in the Limine menu as "linux-cachyos-eac", which `eac-setup` itself says not to use (that path fails the EAC checks). Owner decision: rename/hide them in a Moonrise wrapper, or keep upstream behaviour. Tested working in the Secure Boot VM `s14-sb` (all 21 `eac-status` checks pass); no real EAC game or real hardware tried.
- **"EFI fallback" entry and Secure Boot:** `/boot/EFI/BOOT/BOOTX64.EFI` is not signed by `eac-setup`, so that menu entry should be refused once Secure Boot is on. Untested.
- **"Timed out waiting for boot partition lock on limine-snapper-lock"** printed during the snap-pac pre snapshot of a `pacman -Syu`; the snapshots and the update still completed. Not investigated.
- **Doctor and Updater are v0.1.** Tested in VMs `s9-uefi` and `s10-uefi` (snapshot, undo, rollback, helper refusals). The Updater window itself (news check, GNOME-major warning, cleanup dialog) has not been clicked through in a VM. The change journal also records the packages installed while the ISO is built, so a new system starts with those lines.
- **Welcome and App Library are v0.1.** Clicked through in `s10-uefi` (2026-12-15). Not yet tested: export/import of an app list, the live-session skip (`/run/archiso`), screens at other resolutions.
- **Catalogue re-check:** `tools/check-catalogue.py` (pacman sync databases, Flathub API, AUR RPC). Run 2026-12-14: all 296 checkable IDs exist for x86_64; 4 `manual` entries need a person. It checks existence only: install and launch are still untested for most apps.
- **Wallpapers are upscaled from 1920x1080 originals.** Cleaner than before but soft on large screens; higher-resolution originals would fix it.
- **moonrise-release has no update path on installed systems** yet: our `[moonrise]` repo exists only during the ISO build, so pacman sees it as a foreign package. Needs a real, signed Moonrise repo (later stage).
- **The name differs by place:** os-release, console, fastfetch and Settings say "MoonriseOS", while the GDM wordmark, Limine menu group, installer and ISO boot menu say "Moonrise". Owner to choose.
- **`pacman -Qkk filesystem`** reports `/usr/lib/os-release` modified. Expected (see decisions).
