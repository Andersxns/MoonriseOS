#!/usr/bin/env bash
# shellcheck disable=SC2034
# Moonrise archiso profile. Based on archiso's releng profile (GPL-3.0).

iso_name="moonrise"
iso_label="MOONRISE_$(date --date="@${SOURCE_DATE_EPOCH:-$(date +%s)}" +%Y%m)"
iso_publisher="AndersXn Group"
iso_application="Moonrise Live"
iso_version="$(date --date="@${SOURCE_DATE_EPOCH:-$(date +%s)}" +%Y.%m.%d)"
install_dir="arch"
buildmodes=('iso')
bootmodes=('bios.syslinux'
           'uefi.systemd-boot')
arch="x86_64"
pacman_conf="pacman.conf"
airootfs_image_type="squashfs"
airootfs_image_tool_options=('-comp' 'xz' '-Xbcj' 'x86' '-b' '1M' '-Xdict-size' '1M')
bootstrap_tarball_compression=('zstd' '-c' '-T0' '--auto-threads=logical' '--long' '-19')
file_permissions=(
  ["/etc/shadow"]="0:0:400"
  ["/etc/sudoers.d"]="0:0:750"
  ["/etc/sudoers.d/10-moonrise-live"]="0:0:440"
  ["/root"]="0:0:750"
  ["/root/.gnupg"]="0:0:700"
  ["/usr/local/bin/moonrise-installer"]="0:0:755"
  ["/usr/local/bin/moonrise-windows-notice"]="0:0:755"
  ["/usr/local/bin/moonrise-target-prepare"]="0:0:755"
  ["/usr/local/bin/moonrise-target-finish"]="0:0:755"
)
