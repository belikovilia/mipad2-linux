#!/usr/bin/env python3
"""Patch Xiaomi Mi Pad 2 DSDT.aml for mainline Linux support.

Applies two minimal, checksum-verified binary ACPI patches:
1. FTSC0001 (_STA): bypass OSID == 4 check so the FocalTech touchscreen
   controller stays enabled regardless of BIOS BOM Config / _OSI state.
2. PCIO.URT1 -> PCI0.URT1: fix the Xiaomi BIOS typo in BTH0 UART reference
   so the Broadcom BCM4356A2 Bluetooth serdev attaches properly.
"""

from __future__ import annotations

import argparse
import struct
from pathlib import Path


def patch_dsdt(raw: bytes, *, skip_touch: bool = False, skip_bt: bool = False) -> bytes:
    data = bytearray(raw)
    if data[:4] != b"DSDT":
        raise ValueError("Input file is not an ACPI DSDT table")
    if sum(data) % 256 != 0:
        raise ValueError("Input DSDT checksum is invalid")

    changed = False

    if not skip_touch:
        if data.count(b"FTSC0001") != 1:
            raise ValueError("Expected exactly one FTSC0001 device in DSDT")
        start = data.index(b"FTSC0001")
        end = data.index(b"TCSE", start)
        condition = b"\x93OSID\x0a\x04"
        marker = b"_STA\x00\xa0\x0b" + condition + b"\xa4\x0a\x0f"
        if marker in data[start:end]:
            offset = data.index(marker, start, end) + 7
            # Replace `OSID == 0x04` (93 4f 53 49 44 0a 04) with `0x01 == 0x01`
            data[offset : offset + 7] = bytes.fromhex("93 0c 01 00 00 00 01")
            changed = True

    if not skip_bt:
        typo_count = data.count(b"PCIO.URT1")
        if typo_count == 1:
            idx = data.index(b"PCIO.URT1") + 3
            data[idx] = ord("0")
            changed = True
        elif typo_count > 1:
            raise ValueError(f"Expected 0 or 1 PCIO.URT1 occurrences, found {typo_count}")

    if changed:
        revision = struct.unpack_from("<I", data, 24)[0]
        struct.pack_into("<I", data, 24, revision + 1)
        data[9] = (data[9] - sum(data)) % 256

    if sum(data) % 256 != 0:
        raise AssertionError("Patched DSDT checksum failed")
    return bytes(data)


def main() -> None:
    parser = argparse.ArgumentParser(description="Patch Mi Pad 2 DSDT.aml for Linux")
    parser.add_argument("input", type=Path, help="Path to stock DSDT.aml (/sys/firmware/acpi/tables/DSDT)")
    parser.add_argument("output", type=Path, help="Output path for patched DSDT.aml")
    parser.add_argument("--skip-touch", action="store_true", help="Skip FTSC0001 _STA patch")
    parser.add_argument("--skip-bt", action="store_true", help="Skip PCIO.URT1 -> PCI0.URT1 patch")
    args = parser.parse_args()

    patched = patch_dsdt(args.input.read_bytes(), skip_touch=args.skip_touch, skip_bt=args.skip_bt)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(patched)
    print(f"Wrote {args.output} ({len(patched)} bytes, checksum OK)")


if __name__ == "__main__":
    main()
