# Release checklist (stage 10, brief section 17)

Status as of 2026-12-15. Nothing here is released; nothing has been published
or pushed.

| Item | Status | What is left, and who |
|---|---|---|
| All stage gates pass on the exact ISO being released | Not yet | Stages 1–8 are tested on test ISOs in QEMU (see `test-results.md`); stage 9 needs real hardware (owner, `hardware-checklist.md`). A release ISO must be built with `sudo ./build.sh --release` and the VM tests repeated on it; `tests/check-iso.sh` must prove it has no SSH server and no test marker. |
| Hosted, signed Moonrise repository; an installed system has received an update through it | Not started | Owner: choose hosting and create a signing key (never stored in this repository or the ISO). Then: a `[moonrise]` repo entry and key in the installed `pacman.conf` and keyring, and one update delivered through it in a VM. Today our packages reach installed systems only through the ISO. |
| Licences and credits; source for GPL parts | Partly | `vendor/cachyos-eac/SOURCE.md` names the origin and licence of eac-setup/eac-status. Still needed: a credits page (Arch, CachyOS repos and kernels, Calamares, Limine, GNOME and the three extensions, Noto fonts, wallpapers) and a way to get GPL source (Arch and CachyOS publish theirs; ours is this repository once public). |
| No CachyOS or Arch logos or branding used as ours | Mostly | Moonrise logo, wordmark, wallpapers, os-release, fastfetch, console and boot menu are ours. Still visible on purpose (owner decision 2026-12-14): `uname -r`, package and repo names, GNOME Settings → About kernel version, early boot host name. The anti-cheat boot entry is named "CachyOS (EAC)" by CachyOS's own unchanged eac-setup. `cachyos-settings` is not installed (its login-screen logo). |
| Told CachyOS about using their repositories and signed EAC packages; asked Epic about EAC on a derivative | Not done | Owner only. Epic's distro contact: `linux-gaming@epicgames.com`. |
| Rights to the logo image; name checked (trade mark, domain) | Not done | Owner. Wallpaper sources: `branding/src/SOURCES.md`. Also open: "MoonriseOS" or "Moonrise" in the login wordmark, boot menu, installer and ISO menu. |
| Install guide (incl. turning Secure Boot off), known issues, how to report bugs, privacy note | Partly | `known-issues.md` exists and is current. Still to write for users: install guide, bug-report guide (`moonrise report`), privacy note (no telemetry; what `moonrise report` collects and hides). |
| Untested things listed as untested | Ongoing | `test-results.md` and `known-issues.md` say "untested" wherever a test was not run. |
