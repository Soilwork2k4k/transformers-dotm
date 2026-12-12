#!/usr/bin/env python3
"""Refresh dotm_runtime.ini after editing Coalesced.ini or Coalesced.int.

The port applies these SHA1 values to guest memory at launch. Without a
matching entry the game shows Dirty Disc shortly after startup.

Example:
    py -3 tools/update_runtime_hashes.py --game-root "<game folder>"
"""

from __future__ import annotations

import argparse
import hashlib
import os


def sha1_file(path: str) -> str:
    digest = hashlib.sha1()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--game-root", required=True,
                        help="installed game root (contains dotm_runtime.ini)")
    parser.add_argument("--ini", help="default: TransGame/Config/Xenon/Cooked/Coalesced.ini")
    parser.add_argument("--int", help="default: TransGame/Localization/Cooked/Xenon/Coalesced.int")
    args = parser.parse_args(argv)

    root = os.path.abspath(args.game_root)
    ini = args.ini or os.path.join(root, "TransGame", "Config", "Xenon", "Cooked",
                                   "Coalesced.ini")
    int_file = args.int or os.path.join(root, "TransGame", "Localization",
                                        "Cooked", "Xenon", "Coalesced.int")
    for path in (ini, int_file):
        if not os.path.isfile(path):
            raise SystemExit("error: file not found: %s" % path)

    ini_hash = sha1_file(ini)
    int_hash = sha1_file(int_file)
    target = os.path.join(root, "dotm_runtime.ini")
    with open(target, "w", encoding="ascii", newline="\n") as handle:
        handle.write("ini_sha1=%s\nint_sha1=%s\n" % (ini_hash, int_hash))
    print("dotm_runtime.ini: %s" % target)
    print("ini_sha1=%s" % ini_hash)
    print("int_sha1=%s" % int_hash)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
