#!/usr/bin/env bash
set -euo pipefail

# Build a standalone x86_64 UEFI GRUB image (LATTE72.EFI) for Xiaomi Mi Pad 2.
# Runs on Ubuntu/Debian (or inside a container with dpkg-deb, grub-mkstandalone,
# busybox-static, cpio, gzip, python3).

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
WORK_DIR="${WORK_DIR:-$REPO_ROOT/build}"
OUT_EFI="${OUT_EFI:-$WORK_DIR/LATTE72.EFI}"

KERNEL_DEB="${KERNEL_DEB:-}"
STOCK_DSDT="${STOCK_DSDT:-}"
BASE_INITRAMFS_DIR="${BASE_INITRAMFS_DIR:-}"
BCM_HCD="${BCM_HCD:-}"

LINUX_LATTE_VER="v1.2.0"
LINUX_LATTE_DEB_URL="https://github.com/xiaomi-latte-dev/linux_latte/releases/download/${LINUX_LATTE_VER}/linux-image-7.2.0_7.2.0-gcc25d54906f6-1_amd64.deb"
BCM_HCD_URL="https://raw.githubusercontent.com/xiaomi-latte-dev/docs/main/fix_file/BCM4356A2.hcd"

mkdir -p "$WORK_DIR"/{deb,ram,override/kernel/firmware/acpi}

if [[ -z "$KERNEL_DEB" ]]; then
    KERNEL_DEB="$WORK_DIR/linux-image-7.2.0.deb"
    if [[ ! -f "$KERNEL_DEB" ]]; then
        echo "Downloading linux_latte ${LINUX_LATTE_VER}..."
        curl -fL "$LINUX_LATTE_DEB_URL" -o "$KERNEL_DEB"
    fi
fi

if [[ -z "$BCM_HCD" ]]; then
    BCM_HCD="$WORK_DIR/BCM4356A2.hcd"
    if [[ ! -f "$BCM_HCD" ]]; then
        echo "Downloading BCM4356A2.hcd..."
        curl -fL "$BCM_HCD_URL" -o "$BCM_HCD"
    fi
fi

if [[ -z "$STOCK_DSDT" || ! -f "$STOCK_DSDT" ]]; then
    echo "ERROR: Set STOCK_DSDT=/path/to/DSDT.aml (dumped from /sys/firmware/acpi/tables/DSDT on Mi Pad 2)." >&2
    exit 1
fi

if [[ -z "$BASE_INITRAMFS_DIR" || ! -d "$BASE_INITRAMFS_DIR" ]]; then
    echo "ERROR: Set BASE_INITRAMFS_DIR=/path/to/busybox-rootfs (with /bin/busybox and mountpoints /newroot,/proc,/sys,/dev)." >&2
    exit 1
fi

echo "Extracting kernel package..."
rm -rf "$WORK_DIR/deb"/*
dpkg-deb -x "$KERNEL_DEB" "$WORK_DIR/deb"
VMLINUZ="$(ls "$WORK_DIR/deb/boot/vmlinuz-"* | head -n1)"

echo "Patching DSDT (FTSC0001 touch + PCI0.URT1 Bluetooth)..."
python3 "$SCRIPT_DIR/patch-dsdt.py" "$STOCK_DSDT" "$WORK_DIR/override/kernel/firmware/acpi/DSDT.aml"

echo "Assembling initramfs..."
rm -rf "$WORK_DIR/ram"
cp -a "$BASE_INITRAMFS_DIR" "$WORK_DIR/ram"
cp "$SCRIPT_DIR/initramfs-init" "$WORK_DIR/ram/init"
chmod 755 "$WORK_DIR/ram/init"
mkdir -p "$WORK_DIR/ram"/{newroot,proc,sys,dev,payload/audio-base,payload/modules/firmware/brcm,lib/firmware/brcm}
cp -a "$WORK_DIR/deb/lib/modules/." "$WORK_DIR/ram/payload/modules/"
cp -a "$REPO_ROOT/firmware/alsa-ucm2/." "$WORK_DIR/ram/payload/audio/"
cp "$BCM_HCD" "$WORK_DIR/ram/payload/modules/firmware/brcm/BCM4356A2.hcd"
cp "$BCM_HCD" "$WORK_DIR/ram/lib/firmware/brcm/BCM4356A2.hcd"

(cd "$WORK_DIR/override" && printf '%s\n' kernel/firmware/acpi/DSDT.aml | cpio -o -H newc) > "$WORK_DIR/initrd.img"
(cd "$WORK_DIR/ram" && find . | cpio -o -H newc | gzip -1) >> "$WORK_DIR/initrd.img"

grub-script-check "$SCRIPT_DIR/grub.cfg"
MODS="normal linux boot echo memdisk tar part_gpt part_msdos fat efi_gop all_video efifwsetup test sleep"
grub-mkstandalone -O x86_64-efi -o "$OUT_EFI" \
    --install-modules="$MODS" --modules="$MODS" \
    --fonts="" --locales="" --themes="" \
    "boot/grub/grub.cfg=$SCRIPT_DIR/grub.cfg" \
    "boot/vmlinuz=$VMLINUZ" \
    "boot/initrd.img=$WORK_DIR/initrd.img"

grub-file --is-x86_64-efi "$OUT_EFI"
sha256sum "$OUT_EFI"
echo "Built: $OUT_EFI"
