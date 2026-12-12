#!/usr/bin/env python3
"""Patch a Transformers: Dark of the Moon default.xex (Xbox 360, TU0).

Three independent changes are supported:

  1. Scaleform platform string  "XBOX360 8,0,0,0" -> "WIN 8,0,0,0"
     (0x3CD3F8) makes the UI take its PC branch.
  2. D3D9 swap/present mode byte 2 -> 1 (0x50E0F4..0x50E0F7).
  3. SHA1 slots for Coalesced.ini and Coalesced.int
     (0x18E400E and 0x18E4030), so the game accepts edited configs.

The script only works with the base title update (26,591,232-byte xex).
Title update 1 has different offsets.

Examples:
    python tools/patch_xex.py --input default.xex --check
    python tools/patch_xex.py --input default.xex --output default.xex.patched
    python tools/patch_xex.py --input default.xex --ini TransGame/Config/Xenon/Cooked/Coalesced.ini --int TransGame/Localization/Cooked/Xenon/Coalesced.int
"""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import sys

WIN_OFF = 0x3CD3F8
WIN_OLD = b"XBOX360 8,0,0,0\x00"
WIN_NEW = b"WIN 8,0,0,0" + b"\x00" * 5
if len(WIN_OLD) != 16 or len(WIN_NEW) != 16:
    raise AssertionError("platform string slots must stay 16 bytes")

SWAP_INSN_OFF = 0x50E0F4
SWAP_INSN_OLD = b"\x39\x60\x00\x02"  # li r11, 2
SWAP_INSN_NEW = b"\x39\x60\x00\x01"  # li r11, 1

INI_SLOT = 0x18E400E
INT_SLOT = 0x18E4030
SLOT_SIZE = 20  # SHA1

BASE_SIZE = 26_591_232


class PatchError(RuntimeError):
    pass


def sha1_file(path: str) -> str:
    digest = hashlib.sha1()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def backup_name(path: str) -> str:
    candidate = path + ".bak"
    index = 1
    while os.path.exists(candidate):
        candidate = "%s.bak.%d" % (path, index)
        index += 1
    return candidate


def inspect_image(data: bytes) -> dict:
    region = data[WIN_OFF:WIN_OFF + len(WIN_OLD)]
    if region == WIN_OLD:
        platform = "original"
    elif region == WIN_NEW:
        platform = "patched"
    else:
        platform = "unknown"

    insn = data[SWAP_INSN_OFF:SWAP_INSN_OFF + len(SWAP_INSN_OLD)]
    if insn == SWAP_INSN_OLD:
        swap = "original"
    elif insn == SWAP_INSN_NEW:
        swap = "patched"
    else:
        swap = "unknown"

    return {
        "size": len(data),
        "platform": platform,
        "swap": swap,
        "ini_sha1": data[INI_SLOT:INI_SLOT + SLOT_SIZE].hex(),
        "int_sha1": data[INT_SLOT:INT_SLOT + SLOT_SIZE].hex(),
    }


def patch_image(data: bytes, ini_path: str | None = None,
                int_path: str | None = None) -> bytes:
    state = inspect_image(data)
    if state["platform"] == "unknown":
        raise PatchError(
            "platform string not found at 0x%X; this xex revision is not supported "
            "(the patch targets the base TU0 image). If this file was read from an "
            "ISO, it is still encrypted/compressed: decrypt it first with "
            "`xextool -e u default.xex` and patch the decrypted image." % WIN_OFF)
    if state["swap"] == "unknown":
        raise PatchError(
            "swap instruction not found at 0x%X; this xex revision is not supported"
            % SWAP_INSN_OFF)

    out = bytearray(data)
    if state["platform"] == "original":
        out[WIN_OFF:WIN_OFF + len(WIN_NEW)] = WIN_NEW
    if state["swap"] == "original":
        out[SWAP_INSN_OFF:SWAP_INSN_OFF + len(SWAP_INSN_NEW)] = SWAP_INSN_NEW

    if ini_path:
        out[INI_SLOT:INI_SLOT + SLOT_SIZE] = bytes.fromhex(sha1_file(ini_path))
    if int_path:
        out[INT_SLOT:INT_SLOT + SLOT_SIZE] = bytes.fromhex(sha1_file(int_path))

    return bytes(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", required=True, help="source default.xex")
    parser.add_argument("--output", help="write here instead of patching in place")
    parser.add_argument("--ini", help="Coalesced.ini used to refresh its SHA1 slot")
    parser.add_argument("--int", help="Coalesced.int used to refresh its SHA1 slot")
    parser.add_argument("--check", action="store_true",
                        help="only report the current patch state")
    parser.add_argument("--dry-run", action="store_true",
                        help="show what would change without writing")
    parser.add_argument("--no-backup", action="store_true",
                        help="do not create a .bak next to an in-place patch")
    args = parser.parse_args(argv)

    try:
        with open(args.input, "rb") as handle:
            data = handle.read()
    except OSError as exc:
        print("error: cannot read %s: %s" % (args.input, exc), file=sys.stderr)
        return 2

    state = inspect_image(data)
    print("input       %s" % args.input)
    print("size        %d%s" % (state["size"],
                                "" if state["size"] == BASE_SIZE else
                                "  (warning: expected %d)" % BASE_SIZE))
    print("platform    %s" % state["platform"])
    print("swap        %s" % state["swap"])
    print("ini slot    %s" % state["ini_sha1"])
    print("int slot    %s" % state["int_sha1"])

    if args.check:
        ok = state["platform"] != "unknown" and state["swap"] != "unknown"
        for label, path, slot in (("ini", args.ini, state["ini_sha1"]),
                                  ("int", args.int, state["int_sha1"])):
            if path:
                digest = sha1_file(path)
                match = digest == slot
                print("%s digest  %s %s" % (label, digest,
                                            "OK" if match else "MISMATCH"))
                ok = ok and match
        return 0 if ok else 1

    try:
        patched = patch_image(data, args.ini, args.int)
    except PatchError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 1

    if patched == data:
        print("already patched; nothing to do")
        return 0

    if args.dry_run:
        print("dry run: would update the image")
        return 0

    target = args.output or args.input
    if target == args.input and not args.no_backup:
        backup = backup_name(args.input)
        shutil.copy2(args.input, backup)
        print("backup      %s" % backup)

    tmp = target + ".tmp"
    with open(tmp, "wb") as handle:
        handle.write(patched)
    os.replace(tmp, target)

    after = inspect_image(patched)
    print("written     %s" % target)
    print("platform    %s" % after["platform"])
    print("swap        %s" % after["swap"])
    print("ini slot    %s" % after["ini_sha1"])
    print("int slot    %s" % after["int_sha1"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
