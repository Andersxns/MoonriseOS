# eac-setup and eac-status (unchanged copies)

From CachyOS's `cachyos-settings` 1:1.4.9-1 (https://github.com/CachyOS/CachyOS-Settings),
licence GPL-1.0-only. Copied on 2026-12-14 from a CachyOS install where
`pacman -Qkk cachyos-settings` reported 0 altered files.

    3c9e7da8879d38fc15208ed021874d103193e4539cdac03720abb41321cbb331  eac-setup
    2ded4eeeebb45643243b30840370638cfb86f8b02835af2e1f16985f947f07e3  eac-status

Why copies: `cachyos-settings` also installs `zz_cachyos.org.gnome.login-screen.gschema.override`
(CachyOS logo on the login screen, overriding ours) and CachyOS's system tuning
(zram, ananicy). Moonrise ships only these two scripts, unchanged, in
`moonrise-eac-tools`. Do not edit them; take new versions from upstream and
update the hashes. They still name the boot entry "CachyOS (EAC)": that entry
boots CachyOS's signed kernel through CachyOS's signed systemd-boot.
