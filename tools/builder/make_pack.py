#!/usr/bin/env python3
"""Create a delta pack from a stock ISO and the prepared Russian overlay.

The pack contains no full stock game files. Each changed file is represented
by a delta from its TU0 original; a few genuinely new files are stored as
compressed literals inside their delta.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(PROJECT, "tools"))
sys.path.insert(0, HERE)

from delta import apply_delta, create_delta, sha256  # noqa: E402
from xdvdfs import Xdvdfs  # noqa: E402

SKIP_DIRS = {"__pycache__", ".git", "logs"}
SKIP_SUFFIXES = (".bak", ".tmp", ".log", ".pyc")


def skipped(name: str) -> bool:
    lower = name.lower()
    return lower.endswith(SKIP_SUFFIXES) or ".bak_" in lower or ".tmp." in lower


def overlay_root(path: str) -> str:
    path = os.path.abspath(path)
    nested = os.path.join(path, "TransGame")
    return nested if os.path.isdir(nested) else path


def source_candidates(rel: str) -> list[str]:
    rel = rel.replace("\\", "/")
    name = os.path.basename(rel)
    out = [rel]
    if name.endswith("_RUS.xxx"):
        out.append(rel[:-8] + "_int.xxx")
    if name == "Coalesced.RUS":
        out.append(rel[:-4] + ".int")
    return out


def find_stock(image: Xdvdfs, rel: str) -> tuple[str | None, bytes | None]:
    for candidate in source_candidates(rel):
        iso_path = "TransGame/" + candidate
        try:
            data = image.read_file(iso_path)
        except (FileNotFoundError, IsADirectoryError):
            continue
        return candidate, data
    return None, None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--iso", required=True, help="stock Xbox 360 ISO (TU0)")
    parser.add_argument("--target-root", required=True,
                        help="prepared overlay: payload/ru or <game>/TransGame")
    parser.add_argument("--out", default=os.path.join(HERE, "pack"),
                        help="output pack directory")
    parser.add_argument("--no-verify", action="store_true",
                        help="do not apply each produced delta during packing")
    args = parser.parse_args(argv)

    target_root = overlay_root(args.target_root)
    if not os.path.isdir(target_root):
        raise SystemExit("error: target root not found: %s" % target_root)
    out = os.path.abspath(args.out)
    os.makedirs(os.path.join(out, "patches"), exist_ok=True)

    files = []
    total_target = 0
    total_patch = 0
    skipped_identical = 0
    image = Xdvdfs(args.iso)
    try:
        for root, dirs, names in os.walk(target_root):
            dirs[:] = sorted(name for name in dirs if name.lower() not in SKIP_DIRS)
            for name in sorted(names):
                if skipped(name):
                    continue
                path = os.path.join(root, name)
                rel = os.path.relpath(path, target_root).replace("\\", "/")
                with open(path, "rb") as handle:
                    target = handle.read()
                source_rel, source = find_stock(image, rel)
                if source == target:
                    skipped_identical += 1
                    continue
                if source is None:
                    source = b""
                patch = create_delta(source, target)
                if not args.no_verify:
                    if apply_delta(source, patch) != target:
                        raise SystemExit("error: delta verification failed for %s" % rel)
                index = len(files) + 1
                patch_rel = "patches/%04d.bin" % index
                patch_path = os.path.join(out, patch_rel)
                with open(patch_path, "wb") as handle:
                    handle.write(patch)
                files.append({
                    "target": rel,
                    "source": source_rel,
                    "patch": patch_rel,
                    "source_size": len(source),
                    "target_size": len(target),
                    "source_sha256": sha256(source),
                    "target_sha256": sha256(target),
                    "patch_size": len(patch),
                })
                total_target += len(target)
                total_patch += len(patch)
                print("%-72s %8d -> %8d  patch %8d"
                      % (rel, len(source), len(target), len(patch)))
    finally:
        image.close()

    manifest = {
        "format": 1,
        "game": "Transformers: Dark of the Moon (Xbox 360, TU0)",
        "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "files": files,
        "summary": {
            "files": len(files),
            "skipped_identical": skipped_identical,
            "target_bytes": total_target,
            "patch_bytes": total_patch,
        },
    }
    with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    print()
    print("pack:", out)
    print("files: %d, identical skipped: %d" % (len(files), skipped_identical))
    print("target: %.1f MB, patches: %.1f MB"
          % (total_target / 1048576.0, total_patch / 1048576.0))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
