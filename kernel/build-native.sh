#!/usr/bin/env bash
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
out=${OUT_DIR:-"$here/../build/native"}
: "${ROOT_UUID:?Set ROOT_UUID to the ext4 filesystem UUID}"
: "${ESP_UUID:?Set ESP_UUID to the FAT filesystem UUID}"
: "${STOCK_DSDT:?Set STOCK_DSDT to the original DSDT.aml}"
: "${KERNEL_DEB:?Set KERNEL_DEB to the v1.2.0 linux-image package}"
busybox=${BUSYBOX_AMD64:-/bin/busybox}
[[ $ROOT_UUID =~ ^[a-fA-F0-9]{8}-([a-fA-F0-9]{4}-){3}[a-fA-F0-9]{12}$ ]]
[[ $ESP_UUID =~ ^[a-fA-F0-9]{4}-[a-fA-F0-9]{4}$ ]]
file -Lb "$busybox" | grep -Eq 'x86-64.*statically linked|x86-64.*static-pie linked' || {
    echo "Expected a static x86-64 BusyBox" >&2
    exit 1
}
echo "7a32137e3f1842d33eb2835a1808c4b9bddf9bea5de35f143c33d12e5cdafc6d  $KERNEL_DEB" | sha256sum -c -
mkdir -p "$out"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
dpkg-deb -x "$KERNEL_DEB" "$work/deb"
install -m 644 "$work/deb/boot/vmlinuz-7.2.0" "$out/vmlinuz-7.2.0"
tar -C "$work/deb/lib/modules" -czf "$out/modules-7.2.0.tar.gz" 7.2.0
mkdir -p "$work/ram"/{bin,dev,proc,sys,newroot}
install -m 755 "$busybox" "$work/ram/bin/busybox"
install -m 755 "$here/initramfs-init" "$work/ram/init"
python3 "$here/patch-dsdt.py" "$STOCK_DSDT" "$work/override/kernel/firmware/acpi/DSDT.aml"
image="$out/initrd-7.2.0.img"
(cd "$work/override" && echo kernel/firmware/acpi/DSDT.aml | cpio --owner=0:0 -o -H newc) > "$image"
(cd "$work/ram" && find . | LC_ALL=C sort | cpio --owner=0:0 -o -H newc | gzip -n -1) >> "$image"
for cfg in embedded grub; do
    sed -e "s/@ROOT_UUID@/$ROOT_UUID/g" -e "s/@ESP_UUID@/$ESP_UUID/g" "$here/$cfg.native.cfg" > "$out/$cfg.cfg"
    grub-script-check "$out/$cfg.cfg"
done
mods="normal linux boot echo memdisk tar part_gpt part_msdos fat ext2 search search_fs_uuid configfile chain efi_gop all_video efifwsetup test sleep"
grub-mkstandalone -O x86_64-efi -o "$out/LATTEGRUB.EFI" --install-modules="$mods" \
    --modules="$mods" --fonts="" --locales="" --themes="" "boot/grub/grub.cfg=$out/embedded.cfg"
grub-file --is-x86_64-efi "$out/LATTEGRUB.EFI"
(cd "$out" && sha256sum LATTEGRUB.EFI grub.cfg vmlinuz-7.2.0 initrd-7.2.0.img modules-7.2.0.tar.gz > SHA256SUMS)
