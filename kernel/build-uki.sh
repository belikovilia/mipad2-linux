#!/usr/bin/env bash
# Build a signed unified kernel image for direct UEFI boot with Secure Boot on.
# No initrd and no DSDT override on purpose: see docs/direct-secure-boot.md.
# Needs: systemd-ukify, systemd-boot-efi (amd64 stub), sbsigntool.
set -euo pipefail
: "${KERNEL_IMAGE:?bzImage built with kernel/patches/latte-osid.patch}"
: "${SIGN_KEY:?private key, keep it out of this repository}"
: "${SIGN_CERT:?matching certificate, already present in the tablet db}"
OUT=${OUT:-LATTE72W.EFI}
UNAME=${UNAME:-7.2.0-latte1}
ROOT_DEV=${ROOT_DEV:-/dev/mmcblk0p13}
STUB=${STUB:-/usr/lib/systemd/boot/efi/linuxx64.efi.stub}
CMDLINE=${CMDLINE:-"root=$ROOT_DEV rootwait rw intel_iommu=igfx_off i915.enable_guc=0 fbcon=rotate:1 systemd.unit=graphical.target systemd.mask=latte-usb.service plymouth.enable=0 console=tty0 module_blacklist=atomisp,atomisp_gmin_platform modules_load=snd_soc_rt5659 loglevel=4 softlockup_panic=1 pstore.kmsg_bytes=65536 panic=15"}
ukify build --linux "$KERNEL_IMAGE" --cmdline "$CMDLINE" --uname "$UNAME" \
  --stub "$STUB" --efi-arch x64 \
  --secureboot-private-key "$SIGN_KEY" --secureboot-certificate "$SIGN_CERT" \
  --output "$OUT"
sbverify --cert "$SIGN_CERT" "$OUT"
sha256sum "$OUT"
