#!/usr/bin/env bash
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
release=7.2.0-latte1
: "${OUT_DIR:?Set an empty staging directory, not a mounted ESP}"
: "${STOCK_DSDT:?Set the unmodified Mi Pad 2 DSDT}"
: "${MODULES_DIR:?Set path to installed modules for this kernel release}"
: "${KERNEL_IMAGE:?Set path to bzImage}"
: "${SIGN_KEY:?Set a protected signing key outside the output directory}"
: "${SIGN_CERT:?Set the matching public certificate in PEM format}"
busybox=${BUSYBOX_AMD64:-/bin/busybox}
lib=${UBUNTU_LIB:-/usr/lib}
test "$(basename "$MODULES_DIR")" = "$release"
file -Lb "$busybox" | grep -Eq 'x86-64.*static(ally linked|-pie linked)'
grub-file --is-x86_64-efi "$KERNEL_IMAGE"
grub-script-check "$here/grub.usb.cfg"
test ! -e "$OUT_DIR/EFI"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
dest="$OUT_DIR/EFI/ubuntu"
ram="$work/ram"
mkdir -p "$dest" "$ram"/{bin,dev,proc,sys,newroot,payload/modules}
install -m755 "$busybox" "$ram/bin/busybox"
install -m755 "$here/initramfs-init" "$ram/init"
cp -a "$MODULES_DIR" "$ram/payload/modules/$release"
rm -f "$ram/payload/modules/$release"/{build,source}
mkdir -p "$ram/lib"
ln -s ../payload/modules "$ram/lib/modules"
depmod -b "$ram" "$release"
test -s "$ram/payload/modules/$release/modules.dep.bin"
test "$(du -sk "$ram/payload/modules" | cut -f1)" -lt 32768
python3 "$here/patch-dsdt.py" "$STOCK_DSDT" "$work/acpi/kernel/firmware/acpi/DSDT.aml"
image="$dest/latte-$release.img"
(cd "$work/acpi" && echo kernel/firmware/acpi/DSDT.aml | cpio -o --owner=0:0 -H newc) >"$image"
(cd "$ram" && find . | LC_ALL=C sort | cpio -o --owner=0:0 -H newc | gzip -n -1) >>"$image"
install -m644 "$lib/shim/shimx64.efi.signed.latest" "$dest/shimx64.efi"
install -m644 "$lib/shim/mmx64.efi" "$dest/mmx64.efi"
install -m644 "$lib/grub/x86_64-efi-signed/grubx64.efi.signed" "$dest/grubx64.efi"
install -m644 "$here/grub.usb.cfg" "$dest/grub.cfg"
sbsign --key "$SIGN_KEY" --cert "$SIGN_CERT" --output "$dest/latte-$release.efi" "$KERNEL_IMAGE"
sbverify --cert "$SIGN_CERT" "$dest/latte-$release.efi"
openssl x509 -in "$SIGN_CERT" -outform DER -out "$dest/latte-owner.cer"
(cd "$dest" && sha256sum *.efi *.cer *.img grub.cfg > SHA256SUMS)
