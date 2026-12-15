# Test results

Each test: date, what, command, result, where the evidence is. "Untested" means it was never run.
Logs and screenshots live in `tests/vm/` and `out/` (both ignored by git; keep them locally).

## Stage 0: host check (2026-12-14)

- `bash preflight.sh`: x86_64, KVM usable, 853 GB free, **RAM ~7.6 GB (warning)**, CPU Pentium Silver N6000 (4 threads). Host repos: `[cachyos]` baseline only (no v3/v4). UEFI, Secure Boot off, TPM 2, IOMMU off. GPU Intel JasperLake, Wi-Fi MediaTek MT7902.
- Build tools installed: archiso 92, mkinitcpio-archiso 73, squashfs-tools 4.7.5, grub 2.16, devtools 1.5.3, shellcheck 0.12.0, namcap 3.6.0, libisoburn, mtools. qemu 11.1.4, edk2-ovmf, swtpm were already present.

## Stage 1: unmodified releng (2026-12-14)

| Test | Command | Result | Evidence |
|---|---|---|---|
| Build | `sudo ./build.sh --test` (profile = archiso 92 releng, zstd, serial console) | PASS, 1.4 GB, ~19 min | `out/build-20261214-004652.log` |
| Build log review | `grep -iE 'error\|warning\|fail'` | Only expected lines: `.pacnew` for passwd/shadow/resolv.conf (profile files kept, as intended); "possibly missing firmware" for server NIC/HBA modules (normal for archiso initramfs); "running as root" notice | same log |
| UEFI boot | `tests/run-vm.sh uefi s1-uefi --iso …`, serial login as root | PASS: kernel 7.3.8-arch1-1, UEFI mode, root shell on ttyS0 | `tests/vm/s1-uefi.serial.log` |
| BIOS boot | `tests/run-vm.sh bios s1-bios --iso …` | PASS: BIOS mode, `systemctl is-system-running` = running, no failed units | `tests/vm/s1-bios.serial.log` |

Note: on UEFI one unit failed, `systemd-loop@…sr0.service` ("Attach … sr0 to Loopback Block Device"), at a moment when the system was still `starting`. Upstream releng behaviour with systemd 262, not ours. Watch for it in our image.

## Stage 2: walking skeleton (2026-12-14)

| Test | Command | Result | Evidence |
|---|---|---|---|
| Build #1 | `sudo ./build.sh --test` | FAIL: every package "target not found". Cause: mkarchiso keeps trailing blanks after stripping `# reason` comments. Fixed in `build-hook.sh` (names only, duplicate check) | `out/build-20261214-011633.log` |
| Build #2 | same | PASS, 2.2 GB. Initramfs errors for archiso PXE hooks (tools not in image); hooks removed for the next build | `out/build-*.log`, `work/stage2-build.console` |
| Image checks | `tests/check-iso.sh` | PASS 15/15 (baseline x86_64 only, no local repo, no ssh keys, no forbidden packages, both kernels on ISO) | console |
| UEFI live boot | `tests/run-vm.sh uefi s2-uefi --iso out/moonrise-…-test-x86_64.iso` | PASS: kernel 7.3.7-2-cachyos, GNOME 51 Wayland autologin as liveuser. One failed unit: `systemd-loop@…sr0` (see known issues) | `tests/vm/s2-uefi.serial.log`, `tests/vm/shots/s2-live-1.png` |
| Installer autostart | (same boot) | **FAIL**: Calamares would not start, `libkpmcore.so.13` missing (Arch moved to kpmcore 26.12). Fixed for build #3 with a signed pin (`packages/pins.txt`). In this VM, verified by installing the pinned package by hand: the installer then starts | journal, `tests/vm/shots/s2-cal-1.png` |
| Installer pages | clicks via `tests/qmp.py` | PASS: Moonrise branding, requirements met, London/UK defaults, Erase disk → 4 GiB FAT32 `/boot` (EFI) + Btrfs, user page validation | `tests/vm/shots/s2-cal-2..10.png` |
| Build #3 | `sudo ./build.sh --test` (kpmcore pin, `which`, no PXE hooks) | PASS, 2.1 GB; `tests/check-iso.sh` 15/15; `[moonrise-local]` not in image | `work/stage2-build3.console` |
| Install attempt 1 (build #2 + hand-pinned kpmcore) | Erase disk, Btrfs, UEFI | **FAIL** at job 31: `sd-btrfs-overlayfs requires systemd hook`. Cause: no `which` in the image, so Calamares' initcpiocfg silently chose busybox hooks. Fixed in build #3 (`which` added; finish script picks the overlay hook that matches HOOKS) | `tests/vm/s2-uefi-attempt1.serial.log` |
| UEFI live → installer autostart | `tests/run-vm.sh uefi s3-uefi …` | PASS: Calamares starts by itself after autologin | `tests/vm/shots/s3-live.png` |
| UEFI install | `tests/drive-installer.sh s3-uefi`, `tests/wait-install.sh s3-uefi` | PASS: 33/33 jobs, ~6 min, "All done." | `tests/vm/s3-uefi-calamares.log`, `tests/vm/shots/s3-uefi-inst-*.png` |
| UEFI first boot | boot from disk, no ISO | PASS: Limine menu "Moonrise", kernel 7.3.7-2-cachyos, login as created user, sudo works | `tests/vm/s3-uefi.serial.log` |
| Installed-system checklist | `tests/check-installed.sh` (pushed over serial) | 83/84 PASS. Only FAIL: test-build marker, expected on test builds. First run had 2 more FAILs that were checklist bugs (matched the kernel name `linux-cachyos`; matched the commented example in stock `/etc/sudoers`); checks made precise, and shown to still catch a `/+CachyOS` menu group | `tests/vm/s3-uefi-check1.txt`, `-check2.txt` |
| Full update | `pacman -Syu` | PASS: snap-pac pre/post snapshots 6/7, limine-snapper-sync added snapshot entries | `tests/vm/s3-uefi-update.txt` |
| Kernel entry regeneration | `pacman -S linux-cachyos-lts` | PASS: systemd initramfs rebuilt with `sd-btrfs-overlayfs`, `limine.conf` updated | `tests/vm/s3-uefi-kernel.txt` |
| Reboot after update | | PASS: `running`, checklist unchanged | serial log |
| Boot a snapshot | Limine → Snapshots → 6 → linux-cachyos | PASS: root is overlay on snapshot 6, pre-update `zlib` present, `zlib-ng` absent. Unit `systemd-remount-fs` fails in snapshot boots (fstab names `subvol=/@`); see known issues | `tests/vm/s3-uefi-snapshot-boot.txt`, `tests/vm/shots/s3-limine-*.png` |
| Rollback | `limine-snapper-sync --restore` from the snapshot, answer r / description / Y | PASS: new `@` from snapshot 6, old root kept as snapshot 10, LTS initramfs restored; normal boot after: `zlib` back, `zlib-ng` gone, `running`, checklist unchanged | `tests/vm/s3-uefi-restore.txt`, `-after-rollback.txt` |

Stage 2 on **UEFI: all five steps of the gate passed** (install, reboot, full update, reboot, snapshot rollback). BIOS: not yet run.
Found during these tests: GDM login screen shows the **Arch Linux logo** (from `libgdm`'s `30_org.archlinux.gdm.gschema.override`). Fixed with the branding work below.

### Branding and BIOS (2026-12-14, builds #4 and #5)

| Test | Command | Result | Evidence |
|---|---|---|---|
| Build #4 (branding v1) | `sudo ./build.sh --test` | PASS, 2.1 GB; `tests/check-iso.sh` PASS; all branding files and wallpapers in the image; build hook checks every file the GSettings override names | `work/stage2-build4.console` |
| New installer look (BIOS live VM) | screenshots | PASS: QML sidebar with step markers (teal ticks for done steps), welcome banner, slideshow with banners while installing, rounded controls. Polished after review: moon was behind the step list, welcome banner was stretched, slides now have rounded corners | `tests/vm/shots/s4-live.png`, `s4-inst-01..10*.png` |
| BIOS partitioning | Erase disk on a 40 GB disk, BIOS | PASS: MBR, 1 MiB bios-grub, 4 GiB FAT32 `/boot`, Btrfs root, boot loader on MBR of `/dev/vda` | `tests/vm/shots/s4-inst-05.png`, `-08.png` |
| BIOS install, build #4 | `tests/wait-install.sh s4-bios` | **FAIL** at job 33/35: `limine.conf` written to `/boot/efi` (unset `efiSystemPartition` in the BIOS layout). Fixed for build #5 | `tests/vm/shots/s4-inst-11-done.png`, known issues |
| Installer dock icon | Wayland debug in the live VM | Showed the generic icon: the window's app id is `io.calamares.calamares` and no launcher had that name. Launcher renamed for build #5 | serial |
| Build #5 | `sudo ./build.sh --test` | PASS, 2.1 GB; `tests/check-iso.sh` PASS | `work/stage2-build5.console` |
| Installer look + dock icon | screenshots | PASS: no moon behind steps, unstretched banner, rounded slides; dock shows Moonrise icon and "Moonrise Installer" | `tests/vm/shots/s5-inst-*.png`, `s5-overview.png` |
| BIOS install | `tests/drive-installer.sh` clicks, `tests/wait-install.sh s5-bios` | PASS: 35/35 jobs, ~5 min, "All done." (`wait-install.sh` fixed: it expected exactly 33 jobs) | `tests/vm/s5-bios-calamares.txt` |
| BIOS first boot | from disk, Limine 12.11.3 BIOS | PASS: "Moonrise" menu group, both kernels, `ESP_PATH=/boot`, login works | `tests/vm/shots/s5-limine-1.png`, serial |
| Installed-system checklist (BIOS) | `tests/check-installed.sh` | 81/82 PASS (BIOS has fewer checks than UEFI). Only FAIL: test-build marker, by design. New branding checks pass: Moonrise login logo, no Arch logo, Moonrise default wallpaper | `tests/vm/s5-bios-check1.txt` |
| Full update (BIOS) | `pacman -Syu` | PASS: snapshots 6/7 | `tests/vm/s5-bios-update.txt` |
| Kernel entry regeneration (BIOS) | `pacman -S linux-cachyos-lts` | PASS: initramfs rebuilt, `limine.conf` updated, snapshot entries 6–8 | `tests/vm/s5-bios-kernel.txt` |
| Reboot after update (BIOS) | | PASS: `running`, `zlib-ng` installed, checklist unchanged | `tests/vm/s5-bios-after-update.txt` |
| Boot a snapshot (BIOS) | Limine → Snapshots → 6 → linux-cachyos | PASS: overlay root on snapshot 6, `zlib` present, `zlib-ng` absent; same `systemd-remount-fs` failure as UEFI (known issue) | `tests/vm/s5-bios-snapshot-boot.txt`, `tests/vm/shots/s5-limine-2,3.png` |
| Rollback (BIOS) | `limine-snapper-sync --restore` on the VM console (tty3), answers r / description / Y | PASS: new `@` from snapshot 6, old root kept as snapshot 10, LTS initramfs restored; normal boot after: `zlib` back, `zlib-ng` gone, `running`, checklist unchanged. First try piped the answers over serial: the tool blocked on the pipe and changed nothing (checked the subvolume list), then was stopped | `tests/vm/shots/s5-restore-6..8.png`, `tests/vm/s5-bios-after-rollback.txt` |

**Stage 2 gate: passed on UEFI and BIOS** (install, reboot, full update, reboot, snapshot rollback, installed-system checklist).
Found: os-release, `/etc/issue` and the text-console greeting still say "Arch Linux" (the `filesystem` package's os-release). Stage 3 identity work; not a stage 2 gate item.

### Identity: moonrise-release, fastfetch, console logo (2026-12-14, in the stage 2 BIOS VM, no new ISO)

| Test | Command | Result | Evidence |
|---|---|---|---|
| fastfetch before | `pacman -S fastfetch`, `fastfetch` on tty3 | Arch logo, "OS: Arch Linux" | `tests/vm/shots/s6-fastfetch-before.png` |
| Pacman after the stage 2 rollback | `pacman -Sy` | **FAIL:** "unable to lock database". Stale `db.lck` (mode 000, time of the restored snapshot) restored with the snapshot; watcher had exited because `inotify-tools` is missing. Fixed (see known issues) | serial |
| Package build | `pkgs/build.sh` (normal user) | PASS, shellcheck clean | `work/pkgs/` |
| Install moonrise-release | `pacman -U` (package served from this machine on 127.0.0.1) | PASS: os-release says MoonriseOS, `ID=moonrise`, `ID_LIKE=arch`, image version kept; `hostnamectl` says MoonriseOS | `tests/vm/s6-release-install.txt` |
| Survives `filesystem` | reinstall 2025.10.12, downgrade to 2025.05.03 (signed, archive.archlinux.org), upgrade back; then again with no saved image state | PASS every time: MoonriseOS, image version kept; `/etc/issue` untouched (still `\S{PRETTY_NAME}`) | `tests/vm/s6-filesystem-upgrade.txt` |
| Package upgrade | moonrise-release 1.0-1 → -2 → -3 | PASS: hook reapplies os-release | serial |
| Stale-lock fix | `inotify-tools` installed, stale `db.lck` planted, reboot | PASS: lock removed at boot, watcher active, `pacman -Sy` works | `tests/vm/s6-reboot.txt` |
| Console login | tty3 after reboot | PASS: "MoonriseOS 7.3.7-2-cachyos (tty3)" and the cyan moon logo | `tests/vm/shots/s6-console-login.png` |
| fastfetch, text console | tty3 | PASS: moon logo in blue/cyan, "OS: MoonriseOS x86_64" | `tests/vm/shots/s6-fastfetch-after.png` |
| fastfetch, GNOME Console (80 columns) | | PASS after narrowing the logo to 32 columns and turning line wrap off (first version wrapped long lines into the logo) | `tests/vm/shots/s6-gnome-fastfetch.png` |
| Settings → About | | PASS: Moonrise mark, "Operating System Name: MoonriseOS", build 2026.12.14-test | `tests/vm/shots/s6-gnome-about.png` |
| ISO build with `[moonrise]` repo | | **untested** (needs `sudo ./build.sh`) | |
| New checklist lines | `tests/check-installed.sh` in this VM | PASS: all 11 new lines; only FAIL is the test-build marker (by design). On a fresh install from a new ISO: **untested** | `tests/vm/s6-check.txt` |
| `build-hook.sh` repo step | ran the new block as the normal user on a scratch copy | PASS: repo made, `[moonrise]` above `[cachyos]`; refuses a package older than its sources | |

### Welcome, App Library, wallpapers (2026-12-14, stage 2 BIOS VM at 2560x1344, packages installed by hand, no new ISO)

| Test | Command | Result | Evidence |
|---|---|---|---|
| Helper refuses bad input | `tests/test-app-helper.sh` as root | PASS: all 19 hostile inputs refused before anything ran (unknown action, packages outside the catalogue, options, shell characters, newlines, paths, AUR, unverified entries, protected removals, 101 apps, non-root) | `tests/vm/s7-helper-hostile.txt` |
| Welcome on first login | log out, log in | PASS: opens by itself | `tests/vm/shots/s7-welcome-1.png` |
| Light/dark question | | PASS: switches live | `s7-w-look.png`, `s7-w-light.png` |
| Questions and suggestions | Gaming → FPS overlay, Just Firefox | PASS: suggestions match the answers, already-installed apps greyed | `s7-w-uses.png`, `s7-w-games.png`, `s7-w-browser.png`, `s7-w-apps.png` |
| Install one Arch + one Flathub app | Welcome → Install, polkit password | PASS: MangoHud (`pacman -Syu --needed`) and Flatseal (Flathub remote added on first use), ~4 min | `s7-w-polkit.png`, `s7-w-installing.png`, `s7-w-done.png` |
| Welcome does not come back | second login | PASS | `s7-relogin.png` |
| App Library browse and search | | PASS | `s7-lib-1.png`, `s7-lib-search.png` |
| Cancel at the password prompt | | PASS: "Cancelled: nothing was changed"; both apps still installed | `s7-lib-cancelled.png` |
| Remove one Arch + one Flathub app | App Library → Remove 2 → confirm | PASS: both removed, list refreshed | `s7-lib-confirm.png`, `s7-lib-removed.png` |
| Teal accent | after re-login | PASS | `s7-lib-teal.png` |
| Checklist lines for the apps | `tests/check-installed.sh` | PASS: 8 new lines; only FAIL is the test-build marker (by design) | `tests/vm/s7-check.txt` |
| Fade-push animation | | Seen working, but too quick for a still screenshot to show | |
| Wallpaper at 2560x1344 | before/after crops | Less grain and no JPEG blotches; still soft (1920x1080 source) | screenshots |
| Steam install with matching 32-bit driver | | **untested** (large download) | |
| Live session does not show Welcome | | **untested** (needs an ISO) | |

### Stage 4 lists, Doctor, Updater (2026-12-14)

| Test | Command | Result | Evidence |
|---|---|---|---|
| Test ISO with stage 4 lists and Doctor | `sudo ./build.sh --test` (run from the forked session), commit f31b205 | PASS: built, 2.47 GiB (build #5 was 2.02 GiB; the stage 4 apps, fonts and codecs add about 0.45 GiB) | `out/build-20261214-165758.log` |
| Release checks on that ISO | `tests/check-iso.sh` | PASS: all, including the new extension check (AppIndicator, Dash to Dock, Dash to Panel list GNOME 51) | |
| Redaction with planted fake secrets | `tests/test-redaction.py` | PASS: 22 planted secrets removed, 6 harmless facts kept. First runs caught two real leaks, both fixed: USB serials written as `iSerial 3 XYZ`, and user names inside paths like `psd/NAME-firefox` | |
| Report on a real machine | `moonrise report` on the build laptop | PASS: 19 sections, Markdown + JSON; no user name, MAC or private IP left in either file | (not kept: personal machine) |
| Checks on a real machine | `moonrise check wifi/bluetooth/audio/graphics/boot/printing` on the build laptop | PASS: correct results; the printing check correctly reports that this laptop has no CUPS | |
| Updater helper refuses bad input | `tests/test-update-helper.sh` logic run with root faked and every command blocked | PASS: 13/13 refused before any tool ran. First run failed: the refusal printed help text that contained `@@run`; now prints a short usage line. As real root in a VM: **untested** | |
| Updater news and sizes | feed fetch and size parsing against the live feeds | PASS: Arch and CachyOS posts read; sizes parsed from paccache, journalctl and pacman | |
| Updater window | started on the build laptop for 15 s | No errors. Update, cleanup and boot check: **untested** (VM) | |
| Live session of that ISO (UEFI VM `s8-uefi`) | boot | PASS: console logo, os-release MoonriseOS, new wallpaper, Welcome does not start in the live session. Known `systemd-loop@…sr0` failure only | `tests/vm/s8-uefi-live.serial.log`, `shots/s8-live.png` |
| Fresh install, erase disk, Btrfs | `tests/drive-installer.sh` | PASS after fixing the driver, ~10 min, 33/33 jobs. First two tries: the driver clicked at the old button positions (window is taller now, buttons at y=733) and typed into the language box, which picked Hungarian. Driver now waits for the requirement checks and uses the new positions | `tests/vm/s8-uefi-calamares.txt`, `shots/s8m-*.png` |
| Installed-system checklist | `tests/check-installed.sh` | 150 PASS. FAIL: test-build marker (by design), 3 Updater lines (Updater not in this ISO). The report check failed because of a bug in the check (`hostname` is not installed); fixed to `uname -n`. The report itself has no computer or user name | `tests/vm/s8-check.txt` |
| App Library helper, bad input (as root) | `tests/test-app-helper.sh` | PASS: 25/25 refused | `tests/vm/s8-helper-hostile.txt` |
| Doctor `changes`, `snapshot`, `undo` (normal boot) | in the VM | PASS: journal lists install-time packages and snapshots; `undo` lists snapshots and explains the boot-menu route. Bug: `moonrise snapshot --help` took a snapshot named "--help" | `tests/vm/s8-doctor.txt` |
| Snapshot reaches the boot menu | `moonrise snapshot`, wait | **FAIL**: of snapshots 6, 7, 8 only 7 appeared, and only after a later sync; snap-pac pre snapshot 10 did appear (see known issues) | |
| `moonrise undo` from a booted snapshot | snapshot 7 → `moonrise undo` → r, note, Y | PASS for the restore: `@` replaced, old system kept as snapshot 9 "before restore", no pacman lock, marker file gone. **FAIL** afterwards: the restart went back into read-only snapshot 7 because Calamares sets `remember_last_entry: yes`. Fixed in `moonrise-target-finish` (`no`); checked by hand in the VM: boots `/@`, `limine-update` keeps it, a one-off snapshot boot no longer sticks. From a fresh ISO: **untested** | `tests/vm/s8-undo-restore.txt`, `tests/vm/s8-after-undo.txt`, `shots/s8-limine-*.png` |
| Welcome on first login | log in on GDM | PASS: started by autostart (`--first-run`), opens on the hello page | `shots/s8-welcome-click.png` |
| Full update | `pacman -Syu` (2 packages) | PASS with a warning: "Timed out waiting for boot partition lock on limine-snapper-lock" during the pre snapshot, but pre 10 and post 11 were made and 10 is in the menu | `tests/vm/s8-update.txt` |
| Rollback from a snap-pac pre snapshot (pacman lock), `-cpu qemu64` boot | | **untested** (VM stopped to give the next build memory; pre snapshot 10 is on the s8 disk) | |

| Test ISO with Updater, Tweaks, branding package, Doctor 0.1-2, boot-menu fix | `sudo ./build.sh --test`, commit 2946b99 | PASS: built 20:44, 2.51 GiB; `tests/check-iso.sh` all PASS; image has moonrise-app-library 0.1-2, -branding 1.0-1, -doctor 0.1-2, -release 1.0-3, -updater 0.1-1, -welcome 0.1-2 and gnome-backgrounds. Install and VM tests: in progress in the forked session | `out/build-20261214-200514.log` |

### Fresh install of the 20:44 ISO (2946b99), VM `s9-uefi` (2026-12-14)

| Test | Command | Result | Evidence |
|---|---|---|---|
| Install, erase disk, Btrfs | `tests/drive-installer.sh` (new positions) | PASS first time, 33/33 jobs | `tests/vm/s9-uefi-calamares.txt` |
| Installed-system checklist | `tests/check-installed.sh` | PASS: 155; only FAIL is the test-build marker (by design). Includes boot menu not remembering, Updater, branding, boot check | `tests/vm/s9-check.txt` |
| Helpers, bad input as real root | `tests/test-app-helper.sh`, `tests/test-update-helper.sh` | PASS: 25/25 and 14/14 refused | `tests/vm/s9-app-helper.txt`, `tests/vm/s9-update-helper.txt` |
| `moonrise snapshot --help` | | PASS: prints usage, no snapshot | `tests/vm/s9-doctor.txt` |
| `moonrise snapshot` reaches the boot menu | | **FAIL**: snapshots 6 and 7 not in the menu, also not after a full `limine-snapper-sync`. Cause found: `snapper --no-dbus` skips snapper's plugins, and limine-snapper-sync's plugin adds the entry. `snapper create` through snapperd (8) was in the menu within 8 s. Doctor now says plainly that the entry is missing | `tests/vm/s9-doctor.txt` |
| Undo, then restart untouched | boot snapshot 9 → `moonrise undo` → r, note, Y | PASS: restart starts `/@` (Btrfs, running), marker gone, old system kept as 10 | `tests/vm/s9-undo-restore.txt`, `tests/vm/s9-after-undo.txt` |
| Full update with snapshots | `pacman -Syu` | PASS: pre 11 / post 12 in the boot menu; no lock warning this time | `tests/vm/s9-update.txt` |
| Rollback with a stale pacman lock | boot post snapshot 12 (holds a mode-000 `db.lck`) → `moonrise undo` | PASS: restart starts `/@`, lock gone, watcher active, `pacman -Sy` works. Closes the stage 2 lock issue | `tests/vm/s9-lock-restore.txt`, `tests/vm/s9-after-lock-restore.txt` |
| Baseline CPU | `tests/run-vm.sh baseline` (`-cpu qemu64`, no AVX/SSE4.2) | PASS: system running, GDM up, no illegal-instruction errors | `tests/vm/s9-baseline.txt` |
| Welcome first run, light/dark screenshots | | not repeated on this ISO | |


### Overnight 2026-12-15: ISO 00:56 (361ccc7), VMs `s10-uefi`, `s11-ext4`, `s12-luks`, `s13-dual`

Image: `out/moonrise-2026.12.15-test-x86_64.iso`; app-library 0.1-3, branding 1.0-1, doctor 0.1-4, eac-tools 1.4.9-1, release 1.0-4, updater 0.1-2, welcome 0.1-3. Result files are in `tests/vm/` (git-ignored, kept on the build laptop).

| Test | Command | Result | Evidence |
|---|---|---|---|
| Release checks on the image | `tests/check-iso.sh` | PASS: 18/18 | `tests/vm/s10-check-iso.txt` |
| Install, erase disk, Btrfs (UEFI) | `tests/drive-installer.sh s10-uefi` | PASS, about 5 min; boot menu renamed, no warning | `tests/vm/s10-uefi-live.serial.log` |
| Installed-system checklist | `tests/check-installed.sh` | PASS: 163; only FAIL is the test-build marker | `tests/vm/s10-check.txt` |
| Boot menu names, quiet boot | | PASS: "Standard kernel" first and default, "LTS kernel (older hardware)", `loglevel=3` in `/proc/cmdline` | `tests/vm/s10-check.txt` |
| Helpers, bad input as real root | `tests/test-app-helper.sh`, `tests/test-update-helper.sh` | PASS: 30/30 and all refused (incl. AUR install, AUR name with a path, bad game-mode state) | `tests/vm/s10-app-helper.txt`, `tests/vm/s10-update-helper.txt` |
| `moonrise snapshot` reaches the boot menu | | PASS: snapshot 6 (single, important) in the menu (closes the s9 FAIL) | `tests/vm/s10-snapshot.txt` |
| One app per source installs, starts, removes | helper `install arch:btop cachyos:scx-manager flathub:…Flatseal`, AUR fnm-bin via `aur.fetch` + makepkg | PASS: all four started; all removed (AUR removal allowed) | `tests/vm/s10-apps-*.txt`, `tests/vm/s10-aur.txt` |
| Game mode tweak on/off | helper `tweak game-mode on/off` | PASS, recorded in the change journal | `tests/vm/s10-gamemode.txt` |
| GUI: login, Welcome first run, light → dark, layouts, uses, games, anti-cheat screen | `tests/qmp.py` clicks and screenshots | PASS; 2 cosmetic bugs fixed (Dash to Panel "updated" notice on first Taskbar, repeated bundle text) | `tests/vm/s10-gui.txt`, `tests/vm/shots/s10-*.png` |
| Anti-cheat screen checks in a plain UEFI VM | | PASS: UEFI ✓, TPM ✗, IOMMU ✗, Limine ✓, Secure Boot "off and not in Setup Mode"; setup disabled with "fix the crosses first" | `tests/vm/shots/s10-anticheat-*.png` |
| Install from Welcome (Steam + CachyOS gaming bundle) | Welcome → Install → polkit password | PASS: steam 1.0.0.87-3, cachyos-gaming-meta 1:1.0.0-9, lib32-mesa + lib32-vulkan-swrast | `tests/vm/s10-gui.txt` |
| AUR opt-in and build from the GUI | App Library menu → Show Community (AUR) Apps → warning → fnm → Build… → trust tick → Console window → sudo | PASS: PKGBUILD shown, button disabled until ticked, snapper pre/post 25/26, `fnm 1.39.0`, row shows Installed after focus returns. Fixed: misleading "Press Enter to close" | `tests/vm/s10-gui.txt` |
| Tweaks: Clean GNOME look on/off | | PASS: GNOME wallpaper, blue, no dock → back to moon-dusk, teal, dock | `tests/vm/s10-gui.txt` |
| **Stage 8: Steam reaches login** | launch Steam as tester | **PASS**: 483 MB client update, sign-in screen (not signed in) | `tests/vm/shots/s10-steam-2.png` |
| Missing libraries scan | `ldd` over `/usr/bin`, GNOME, gvfs, portals | Only `gnome-shell-calendar-server` (no evolution-data-server; decision: not shipped) and optional side tools | `tests/vm/s10-gui.txt` |
| **Stage 5: ext4** | `drive-installer.sh s11-ext4 --fs ext4` | PASS: 4 GiB FAT32 + ext4; checklist 150 PASS (Btrfs checks skipped); no snapper pieces; Doctor explains snapshots need Btrfs | `tests/vm/s11-s12-installs.txt`, `tests/vm/s11-ext4-check.txt` |
| **Stage 5: encrypted** | erase + Encrypt system | PASS on the second try: LUKS2 + Btrfs, one passphrase prompt at boot, checklist 164 PASS, snapshot 6 boots from the menu (passphrase, overlay root). **First try: Calamares crashed (SIGSEGV)** when the passphrases matched after clearing and retyping; not reproduced in 3 more tries (known issue). Restore on LUKS not run | `tests/vm/s11-s12-installs.txt` |
| **Stage 5: dual boot, 100 MiB Windows ESP** | `make-dualboot-disk.sh` in the live VM, then the installer | Windows untouched (all 5 ESP file hashes identical, NTFS readable after shrink, stand-in loader starts from a Limine "Windows" entry). **Found:** ntfsprogs missing (no shrinking possible), "Install alongside" refuses the small ESP, no Windows entry in Limine, no BitLocker warning. Fixes in a16a9a2, untested until the next ISO | `tests/vm/s13-dual.txt` |
| **Stage 5: manual partitioning** | shrink NTFS, new 4096 MiB FAT32 /boot (boot flag), Btrfs / | PASS: summary lists exactly these steps; installs and boots; checklist 165 PASS (FAILs: marker, ntfsprogs) | `tests/vm/s13-dual.txt` |

### Stage 8 anti-cheat in a Secure Boot VM, ISO 03:55 (697b9ee), VM `s14-sb` (2026-12-15)

`tests/run-vm.sh secboot`: OVMF Secure Boot firmware in Setup Mode, swtpm TPM 2.0, emulated Intel IOMMU (DMAR table). A VM pass does **not** show that Epic's servers or a real game accept the boot; no EAC game was run.

| Test | Command | Result | Evidence |
|---|---|---|---|
| Requirements visible in the live session | | PASS: DMAR table, TPM 2.0, SetupMode=1 | `tests/vm/s14-sb.txt` |
| Status before setup | `moonrise-eac-run status` | PASS: says sbctl is missing; explains that the kernel and command-line lines fail in the normal boot | `tests/vm/s14-sb.txt` |
| Setup | `pacman -Syu`, then `eac-setup` (every question answered y) | PASS, rc 0: own + Microsoft keys + CachyOS EAC CA enrolled, Limine and normal kernels signed by sbctl, `limine.conf` hash enrolled, EAC kernel and CachyOS-signed systemd-boot installed, firmware entry added, Setup Mode off | `tests/vm/s14-sb.txt` |
| Anti-cheat boot | `eac-setup boot`, then `eac-status` | **PASS: all 21 checks OK**, "This boot meets the requirements of Easy Anti-Cheat Linux v2" (7.3.7-3-cachyos-eac, Secure Boot enabled) | `tests/vm/s14-sb.txt` |
| Normal boot with Secure Boot on | restart | PASS: Limine (Secure Boot) → Standard kernel, system running, `moonrise check boot` no problems | `tests/vm/s14-sb.txt` |
| New snapshot with Secure Boot on | `moonrise snapshot`, restart | PASS: in the menu; Limine accepted the changed menu file (hash re-enrolled) | `tests/vm/shots/s14-menu*.png` |
| Booting an older snapshot with Secure Boot on | snapshot 11 from the menu | PASS: boots (overlay root) although `sbctl verify` calls its kernel copy unsigned: Limine checks the hashes in its enrolled config | `tests/vm/s14-sb.txt` |
| "EFI fallback" entry with Secure Boot on | | untested (`BOOTX64.EFI` is not signed, so it should be refused) | |

### Stage 5 retest on ISO 03:55: Windows notice and dual boot, VM `s15-dual` (2026-12-15)

| Test | Command | Result | Evidence |
|---|---|---|---|
| Stand-in Windows disk made with the ISO's own tools | `tests/make-dualboot-disk.sh` in the live VM | PASS (no extra package needed: ntfsprogs is in the image) | `tests/vm/s15-dual.txt` |
| Windows notice before the installer | `moonrise-installer` as the live user | PASS: "This computer has Windows", BitLocker key step, manual steps; Continue disabled until ticked; Continue opens the installer | `tests/vm/shots/s15-notice.png` |
| Manual partitioning next to Windows | shrink NTFS to 16384 MiB, 4096 MiB FAT32 /boot (boot flag), Btrfs / | PASS: summary lists exactly these steps; install 33/33 | `tests/vm/s15-dual.txt` |
| **Automatic Windows boot entry** | installer's `moonrise-target-finish` | **PASS**: "Windows" in the Limine menu, starts the stand-in Windows Boot Manager (closes the s13 FAIL) | `tests/vm/shots/s15-menu.png`, `tests/vm/shots/s15-standin-windows.png` |
| Installed-system checklist | `tests/check-installed.sh` | PASS: 167; only FAIL is the test-build marker; NTFS tools present, Windows-entry check passes | `tests/vm/s15-dual.txt` |
| Windows left alone | sha256 of the Windows EFI partition, NTFS marker | PASS: unchanged, readable after the shrink | `tests/vm/s15-dual.txt` |
