#!/bin/bash
set -euo pipefail
export LC_ALL=C
source_iso=$1
iso=$2
mkdir -p panel
cp files.tar install.py panel/
cp -r debs panel/
(cd panel && sha256sum files.tar install.py debs/*.deb > SHA256SUMS)
chmod 755 hook
cat >grub.cfg <<'EOF'
set default=0
set timeout=8
menuentry 'Panneau - Installation locale' {
 linux /live/vmlinuz boot=live components hooks=file:///run/live/medium/live/config-hooks/panel systemd.mask=getty@tty1.service locales=fr_FR.UTF-8 keyboard-layouts=fr
 initrd /live/initrd.img
}
menuentry 'Debian Live - Maintenance' {
 linux /live/vmlinuz boot=live components
 initrd /live/initrd.img
}
EOF
cat >isolinux.cfg <<'EOF'
default install
prompt 1
timeout 80
say Panneau - install : installation locale / rescue : maintenance
label install
 linux /live/vmlinuz
 initrd /live/initrd.img
 append boot=live components hooks=file:///run/live/medium/live/config-hooks/panel systemd.mask=getty@tty1.service locales=fr_FR.UTF-8 keyboard-layouts=fr
label rescue
 linux /live/vmlinuz
 initrd /live/initrd.img
 append boot=live components
EOF
xorriso -abort_on FAILURE -indev "$source_iso" -outdev "$iso" -map panel /panel -map hook /live/config-hooks/panel -map grub.cfg /boot/grub/grub.cfg -map isolinux.cfg /isolinux/isolinux.cfg -boot_image any replay -commit -end
xorriso -indev "$iso" -report_el_torito plain -report_system_area plain
