#!/usr/bin/env bash
# Moonrise installed-system checklist (brief section 7). Runs INSIDE an
# installed VM as root (sudo). Read-only. Prints PASS/FAIL per line and exits
# non-zero if anything failed. Run it on every release candidate.
set -u
fails=0
pass() { printf 'PASS  %s\n' "$*"; }
fail() { printf 'FAIL  %s\n' "$*"; fails=$((fails + 1)); }
check() { local d=$1; shift; if "$@" >/dev/null 2>&1; then pass "$d"; else fail "$d"; fi; }
nocheck() { local d=$1; shift; if "$@" >/dev/null 2>&1; then fail "$d"; else pass "$d"; fi; }

[[ ${EUID} -eq 0 ]] || { echo "run as root"; exit 2; }

# Kernels and boot
check "boot menu entry named Standard kernel (first, so the default)" bash -c "grep -E '^  //' /boot/limine.conf | head -1 | grep -qx '  //Standard kernel'"
check "boot menu entry named LTS kernel (older hardware)" grep -qx '  //LTS kernel (older hardware)' /boot/limine.conf
check "quiet boot: loglevel=3 on the kernel command line" grep -qw 'loglevel=3' /proc/cmdline
for k in linux-cachyos linux-cachyos-lts; do
    check "package ${k} installed" pacman -Qq "${k}"
    check "kernel ${k} present on the boot partition" bash -c "compgen -G '/boot/*/${k}/vmlinuz*' || test -f /boot/vmlinuz-${k}"
    check "initramfs for ${k} present" bash -c "compgen -G '/boot/*/${k}/initramfs*' || test -f /boot/initramfs-${k}.img"
    check "boot menu has an entry for ${k}" grep -qE "^  comment: kernel-id=${k} *\$" /boot/limine.conf
    check "normal mkinitcpio preset for ${k}" bash -c "test -f /etc/mkinitcpio.d/${k}.preset && ! grep -q archiso /etc/mkinitcpio.d/${k}.preset"
done
check "Limine installed" pacman -Qq limine
check "limine-mkinitcpio-hook installed (auto boot entries)" pacman -Qq limine-mkinitcpio-hook
check "limine.conf exists" test -f /boot/limine.conf
nocheck "boot menu does not remember the last entry (a snapshot boot or undo would stick)" grep -q "^remember_last_entry: yes" /boot/limine.conf
# Kernel package names and versions (linux-cachyos, 7.3.7-2-cachyos) are allowed;
# any other "CachyOS" (menu group, OS name, wallpaper) is not.
nocheck "no CachyOS name in boot menu (kernel names allowed)" bash -c "sed -E 's/linux-cachyos(-lts)?//g; s/[0-9][0-9a-z.+_]*-cachyos(-lts)?//g' /boot/limine.conf | grep -qi cachyos"
nocheck "no archiso mkinitcpio drop-in" test -e /etc/mkinitcpio.conf.d/archiso.conf
nocheck "no archiso hooks in mkinitcpio.conf" grep -q archiso /etc/mkinitcpio.conf
check "/boot is a FAT file system" bash -c "[[ \$(findmnt -no FSTYPE /boot) == vfat ]]"
if [[ -d /sys/firmware/efi ]]; then
    check "UEFI boot entry for Moonrise/Limine exists" bash -c "efibootmgr | grep -qiE 'moonrise|limine'"
    check "EFI fallback loader present" test -f /boot/EFI/BOOT/BOOTX64.EFI
else
    check "BIOS: limine-bios.sys on /boot" test -f /boot/limine-bios.sys
fi

# Pacman
check "pacman keyring initialised" test -s /etc/pacman.d/gnupg/pubring.gpg -o -s /etc/pacman.d/gnupg/pubring.kbx
check "Arch keys trusted" bash -c "pacman-key --list-keys 2>/dev/null | grep -qi 'archlinux.org'"
check "CachyOS keys trusted" bash -c "pacman-key --list-keys 2>/dev/null | grep -qi cachyos"
check "Arch mirrorlist has servers" grep -q '^Server' /etc/pacman.d/mirrorlist
check "CachyOS mirrorlist has servers" grep -q '^Server' /etc/pacman.d/cachyos-mirrorlist
check "pacman.conf has [cachyos]" grep -q '^\[cachyos\]' /etc/pacman.conf
nocheck "pacman.conf has no local development repo" grep -qE '^\[moonrise-local\]|file://' /etc/pacman.conf
nocheck "pacman.conf has no SigLevel = Never" grep -qiE '^\s*SigLevel\s*=.*Never' /etc/pacman.conf
check "pacman.conf Architecture is baseline x86_64" grep -qE '^Architecture = x86_64$' /etc/pacman.conf

# Live-session leftovers
nocheck "no live user" id liveuser
nocheck "no /home/liveuser" test -e /home/liveuser
nocheck "no GDM automatic login" grep -qiE '^\s*AutomaticLoginEnable\s*=\s*true' /etc/gdm/custom.conf
nocheck "no getty autologin" bash -c "grep -rqs -- '--autologin' /etc/systemd/system/getty@*.service.d/ /etc/systemd/system/serial-getty@*.service.d/"
nocheck "no live sudoers file" test -e /etc/sudoers.d/10-moonrise-live
nocheck "no active NOPASSWD sudo rules" bash -c "grep -rhs NOPASSWD /etc/sudoers /etc/sudoers.d/ | grep -qv '^[[:space:]]*#'"
nocheck "no live polkit rule" bash -c "ls /usr/share/polkit-1/rules.d/49-moonrise-live.rules /etc/polkit-1/rules.d/*live* 2>/dev/null | grep -q ."
nocheck "no polkit rule granting everything" bash -c "grep -rqs 'Result.YES' /etc/polkit-1/rules.d/ /usr/share/polkit-1/rules.d/49-moonrise-live.rules"
check "root account locked or has a password" bash -c "s=\$(getent shadow root | cut -d: -f2); [[ -n \$s ]]"
nocheck "SSH server not enabled" systemctl is-enabled sshd.service
nocheck "no volatile journal setting" bash -c "grep -rqs 'Storage=volatile' /etc/systemd/journald.conf /etc/systemd/journald.conf.d/"
nocheck "no 'never suspend' logind setting" test -e /etc/systemd/logind.conf.d/do-not-suspend.conf
nocheck "no live gsettings override" test -e /usr/share/glib-2.0/schemas/90_moonrise-live.gschema.override
nocheck "no pacman-init unit" test -e /etc/systemd/system/pacman-init.service
nocheck "no gnupg tmpfs mount unit" test -e /etc/systemd/system/etc-pacman.d-gnupg.mount
nocheck "no live-user unit" test -e /etc/systemd/system/moonrise-live-user.service
nocheck "no installer autostart" test -e /etc/xdg/autostart/moonrise-installer.desktop
nocheck "no installer launcher" test -e /usr/share/applications/io.calamares.calamares.desktop
for p in mkinitcpio-archiso cachyos-calamares kpmcore syslinux memtest86+; do
    nocheck "package ${p} absent" pacman -Qq "${p}"
done
nocheck "no installer files in /etc/calamares" test -e /etc/calamares
nocheck "no offline package folder" test -e /opt/moonrise
nocheck "test-build marker absent (only expected in TEST builds)" test -e /usr/share/moonrise/test-build

# Identity
check "moonrise-release installed" pacman -Qq moonrise-release
check "os-release: ID=moonrise, ID_LIKE=arch" bash -c ". /etc/os-release; [[ \$ID == moonrise && \$ID_LIKE == arch ]]"
check "os-release: name is MoonriseOS" bash -c ". /etc/os-release; [[ \$NAME == MoonriseOS && \$PRETTY_NAME == MoonriseOS ]]"
nocheck "no Arch Linux name in os-release" grep -qi 'arch linux' /usr/lib/os-release
check "os-release keeps the image version" grep -q '^IMAGE_VERSION=' /usr/lib/os-release
check "os-release kept by a pacman hook" test -f /usr/share/libalpm/hooks/15-moonrise-os-release.hook
check "console login shows the MoonriseOS logo" test -s /etc/issue.d/10-moonrise.issue
check "fastfetch says MoonriseOS" bash -c "fastfetch --pipe true -s os 2>/dev/null | grep -q MoonriseOS"
check "fastfetch uses the MoonriseOS logo" grep -q '/usr/share/moonrise/fastfetch/moonrise-logo.txt' /etc/xdg/fastfetch/config.jsonc
check "machine-id set and not the live one" bash -c "[[ -s /etc/machine-id && \$(cat /etc/machine-id) != uninitialized ]]"
nocheck "no SSH host keys shipped from the image" bash -c "ls /etc/ssh/ssh_host_*key 2>/dev/null | grep -q ."

# fstab, locale, keyboard, time
check "fstab mounts /" bash -c "findmnt --fstab / >/dev/null"
check "fstab mounts /boot" bash -c "findmnt --fstab /boot >/dev/null"
check "every fstab entry is mounted (findmnt --verify)" findmnt --verify
check "locale set" bash -c "grep -q '^LANG=' /etc/locale.conf && locale -a | grep -qi \"\$(sed -n 's/^LANG=\\([^.]*\\).*/\\1/p' /etc/locale.conf)\""
check "console keymap set" test -s /etc/vconsole.conf
check "X11/Wayland keyboard layout set (login screen)" bash -c "localectl status | grep -q 'X11 Layout'"
check "time zone set" bash -c "[[ -L /etc/localtime ]]"
check "systemd-timesyncd enabled" systemctl is-enabled systemd-timesyncd.service
check "NetworkManager enabled" systemctl is-enabled NetworkManager.service
check "GDM enabled" bash -c "systemctl is-enabled gdm.service || [[ \$(readlink /etc/systemd/system/display-manager.service) == *gdm.service ]]"
if grep -qv '^[[:space:]]*\(#\|$\)' /etc/crypttab 2>/dev/null || lsblk -no TYPE | grep -qx crypt; then
    check "encrypted root: keymap hook in initramfs config" grep -qE 'sd-vconsole|keymap' /etc/mkinitcpio.conf
fi

# Branding
check "login screen shows the Moonrise logo" bash -c "gsettings get org.gnome.login-screen logo | grep -q '/usr/share/pixmaps/moonrise' && test -f \$(gsettings get org.gnome.login-screen logo | tr -d \"'\")"
nocheck "no Arch Linux logo on the login screen" bash -c "gsettings get org.gnome.login-screen logo | grep -qi archlinux"
check "default wallpaper is a Moonrise wallpaper" bash -c "u=\$(gsettings get org.gnome.desktop.background picture-uri | tr -d \"'\"); [[ \$u == file:///usr/share/backgrounds/moonrise/* && -f \${u#file://} ]]"
check "moonrise-branding installed (wallpapers, logo, defaults)" pacman -Qq moonrise-branding
check "Moonrise wallpapers listed in Settings" test -f /usr/share/gnome-background-properties/moonrise.xml

# Welcome and App Library
check "Welcome installed" pacman -Qq moonrise-welcome
check "Welcome starts on first login" test -f /etc/xdg/autostart/moonrise-welcome.desktop
check "App Library installed" pacman -Qq moonrise-app-library
check "App Library helper is polkit-protected" grep -q '/usr/lib/moonrise/moonrise-app-helper' /usr/share/polkit-1/actions/org.moonrise.apps.policy
check "app catalogue present" test -s /usr/share/moonrise/app-catalogue.json
check "Flatpak installed" pacman -Qq flatpak
nocheck "no GNOME Software (App Library replaces it)" pacman -Qq gnome-software
check "teal accent by default" grep -q "accent-color='teal'" /usr/share/glib-2.0/schemas/40_moonrise.gschema.override

# Minimal desktop, nothing silently broken (brief section 9)
for p in gnome-calculator gnome-system-monitor gnome-disk-utility firefox loupe papers showtime simple-scan; do
    check "core app ${p} installed" pacman -Qq "${p}"
done
check "spell-check dictionary present" bash -c "compgen -G '/usr/share/hunspell/en_*.dic'"
for p in gst-plugins-good gst-plugins-bad gst-plugins-ugly gst-libav; do
    check "media: ${p} installed" pacman -Qq "${p}"
done
check "media: H.264 decoder available" bash -c "gst-inspect-1.0 avdec_h264"
check "video thumbnails (ffmpegthumbnailer)" test -f /usr/share/thumbnailers/ffmpegthumbnailer.thumbnailer
for p in gvfs-smb gvfs-mtp gvfs-gphoto2; do check "devices and shares: ${p} installed" pacman -Qq "${p}"; done
check "printing: CUPS socket enabled" systemctl is-enabled cups.socket
check "printing: cups-pk-helper installed" pacman -Qq cups-pk-helper
check "printing: Avahi enabled" systemctl is-enabled avahi-daemon.service
check "printing: .local names resolve (nsswitch has mdns_minimal)" grep -qE '^hosts:.*mdns_minimal' /etc/nsswitch.conf
nocheck "only Avahi answers mDNS (resolved MulticastDNS off)" bash -c "resolvectl mdns 2>/dev/null | grep -qi ': yes'"
check "scanning: sane-airscan installed" pacman -Qq sane-airscan
check "portals: xdg-desktop-portal-gnome installed" pacman -Qq xdg-desktop-portal-gnome
check "fonts: CJK" bash -c "fc-list :lang=ja | grep -qi noto"
check "fonts: emoji" bash -c "fc-list | grep -qi 'Noto Color Emoji'"
check "Bluetooth enabled" systemctl is-enabled bluetooth.service
check "power profiles enabled" systemctl is-enabled power-profiles-daemon.service
check "fwupd installed" pacman -Qq fwupd
check "firewall enabled" systemctl is-enabled firewalld.service
check "firewall running" systemctl is-active firewalld.service
check "firewall default zone is moonrise" bash -c "[[ \$(firewall-cmd --get-default-zone) == moonrise ]]"
check "firewall allows mDNS, printing and shares" bash -c "s=\$(firewall-cmd --zone=moonrise --list-services); [[ \$s == *mdns* && \$s == *ipp-client* && \$s == *samba-client* ]]"
nocheck "no gnome-extra apps (e.g. gnome-maps, gnome-weather)" pacman -Qq gnome-maps gnome-weather
# Layouts (brief section 8)
shell_ver=$(pacman -Q gnome-shell 2>/dev/null | awk '{print $2}'); shell_ver=${shell_ver#*:}; shell_major=${shell_ver%%.*}
for uuid in dash-to-dock@micxgx.gmail.com dash-to-panel@jderose9.github.com appindicatorsupport@rgcjonas.gmail.com; do
    md=/usr/share/gnome-shell/extensions/${uuid}/metadata.json
    check "extension ${uuid} installed" test -f "${md}"
    check "extension ${uuid} lists GNOME ${shell_major}" python3 -c "import json,sys; sys.exit(0 if '${shell_major}' in [str(v) for v in json.load(open('${md}'))['shell-version']] else 1)"
done
check "Dock layout on by default" grep -q "dash-to-dock@micxgx.gmail.com" /usr/share/glib-2.0/schemas/40_moonrise.gschema.override

# Doctor (brief section 13)
check "Doctor installed (moonrise command)" test -x /usr/bin/moonrise
check "moonrise report writes a redacted report" bash -c "d=\$(mktemp -d) && moonrise report --out \$d >/dev/null && test -s \$d/moonrise-report-*.md && test -s \$d/moonrise-report-*.json && h=\$(uname -n) && test -n \"\$h\" && ! grep -qw -- \"\$h\" \$d/*.md \$d/*.json"
check "moonrise check boot runs" bash -c "moonrise check boot >/dev/null; [[ \$? -le 1 ]]"
check "change journal records package changes" test -f /usr/share/libalpm/hooks/90-moonrise-changes-install.hook
check "AI assistant guidance installed" test -s /usr/share/doc/moonrise/AGENTS.md
check "AI guidance for other tools installed" test -s /usr/share/doc/moonrise/AGENTS.md

# Updater (brief section 12)
check "Updater installed" test -x /usr/bin/moonrise-updater
check "Updater helper is polkit-protected" grep -q '/usr/lib/moonrise/moonrise-update-helper' /usr/share/polkit-1/actions/org.moonrise.updater.policy
check "boot check after updates passes" bash -c "/usr/lib/moonrise/moonrise-update-helper verify-boot | grep -q '@@result ok'"
nocheck "no unattended upgrade timers" bash -c "systemctl list-unit-files --state=enabled | grep -qiE 'unattended|auto-?update|pacman.*\\.timer'"

# App Library extras and anti-cheat tools (brief sections 10 and 11)
check "AUR builder installed and refuses root" bash -c "out=\$(/usr/lib/moonrise/moonrise-aur-build /tmp </dev/null 2>&1); [[ \$? -eq 2 && \$out == *'refusing to build as root'* ]]"
check "eac-setup and eac-status are CachyOS's unchanged copies" bash -c "cd /usr/bin && sha256sum -c --quiet <(sed -n 's/^    //p' /usr/share/doc/moonrise-eac-tools/SOURCE.md)"
nocheck "cachyos-settings not installed (CachyOS login logo)" pacman -Qq cachyos-settings
nocheck "no CachyOS logo override for the login screen" bash -c "ls /usr/share/glib-2.0/schemas/ | grep -qi cachyos"
check "anti-cheat runner installed" test -x /usr/lib/moonrise/moonrise-eac-run

# Initramfs type (decision: systemd hooks, set in the installer's initcpiocfg)
check "initramfs uses systemd hooks" grep -qE '^HOOKS=.*\bsystemd\b' /etc/mkinitcpio.conf

# Windows disks: read (ntfs-3g) and resize/check (ntfsprogs, split out in 2026.11.30)
for t in ntfs-3g ntfsresize ntfsfix; do
    check "NTFS tool ${t} present" test -x "/usr/bin/${t}"
done

# Dual boot: a second EFI partition (Windows') must have its own menu entry
esps=$(lsblk -rno PARTTYPE | grep -ci '^c12a7328-f81f-11d2-ba4b-00a0c93ec93b$')
if ((esps > 1)); then
    check "boot menu has a Windows entry (another EFI partition exists)" grep -qE '^/Windows( [0-9]+)?$' /boot/limine.conf
fi

# Snapshots (Btrfs only)
if [[ $(findmnt -no FSTYPE /) == btrfs ]]; then
    check "snapper root config" test -f /etc/snapper/configs/root
    check "snap-pac installed" pacman -Qq snap-pac
    check "limine-snapper-sync enabled" systemctl is-enabled limine-snapper-sync.service
    check "limine-snapper-sync watcher running (inotify-tools present)" systemctl is-active limine-snapper-sync.service
    nocheck "no stale pacman lock (a rollback can leave one)" bash -c "test -e /var/lib/pacman/db.lck && ! pgrep -x pacman"
    check "snapshot overlay hook configured" grep -qE 'btrfs-overlayfs' /etc/mkinitcpio.conf.d/10-limine-snapper-sync.conf
    for sv in @ @home @root @srv @cache @tmp @log; do
        check "Btrfs subvolume ${sv} mounted" bash -c "findmnt -rno OPTIONS | grep -q 'subvol=/${sv}\(,\|\$\)'"
    done
fi

# Health
check "no failed systemd units" bash -c "[[ \$(systemctl --failed --no-legend | wc -l) -eq 0 ]]"

echo
if ((fails)); then echo "RESULT: ${fails} check(s) FAILED"; exit 1; fi
echo "RESULT: all checks passed"
