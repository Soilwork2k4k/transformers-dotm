#!/usr/bin/env python3
"""Point the ReXGlue manifest at your own game dump.

ReXGlue's codegen reads game_root and the entrypoint xex from the manifest.
Both paths are relative to the manifest. This script rewrites them for the
dump you are using. Pass --xex when the patched codegen image is separate from
the game folder.

Example:
    py -3 tools/configure_manifest.py --game-root "<game folder>" --xex build.xex
"""

from __future__ import annotations

import argparse
import os
import re
import sys


def main(argv: list[str] | None = None) -> int:
    project = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--game-root", required=True,
                        help="folder containing default.xex and TransGame")
    parser.add_argument("--xex",
                        help="patched xex for codegen (default: <game-root>/default.xex)")
    parser.add_argument("--manifest",
                        default=os.path.join(project, "transformers_dotm_manifest.toml"),
                        help="manifest to update")
    args = parser.parse_args(argv)

    game_root = os.path.abspath(args.game_root)
    if not os.path.isfile(os.path.join(game_root, "default.xex")):
        raise SystemExit("error: %s does not contain default.xex" % game_root)
    if not os.path.isdir(os.path.join(game_root, "TransGame")):
        print("warning: %s has no TransGame folder" % game_root)

    manifest = os.path.abspath(args.manifest)
    try:
        text = open(manifest, encoding="utf-8").read()
    except OSError as exc:
        raise SystemExit("error: cannot read %s: %s" % (manifest, exc))

    try:
        rel_root = os.path.relpath(game_root, os.path.dirname(manifest))
    except ValueError:
        rel_root = game_root
    rel_root = rel_root.replace("\\", "/")
    xex = os.path.abspath(args.xex) if args.xex else os.path.join(game_root, "default.xex")
    if not os.path.isfile(xex):
        raise SystemExit("error: xex not found: %s" % xex)
    try:
        rel_xex = os.path.relpath(xex, os.path.dirname(manifest))
    except ValueError:
        rel_xex = xex
    rel_xex = rel_xex.replace("\\", "/")

    text, count_root = re.subn(
        r"(?m)^game_root\s*=\s*\"[^\"]*\"",
        'game_root = "%s"' % rel_root, text, count=1)
    text, count_xex = re.subn(
        r"(?m)^file_path\s*=\s*\"[^\"]*\"",
        'file_path = "%s"' % rel_xex, text, count=1)
    if count_root != 1 or count_xex != 1:
        raise SystemExit("error: expected one game_root and one file_path line")

    with open(manifest, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)
    print("manifest: %s" % manifest)
    print("game_root = \"%s\"" % rel_root)
    print("file_path = \"%s\"" % rel_xex)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
