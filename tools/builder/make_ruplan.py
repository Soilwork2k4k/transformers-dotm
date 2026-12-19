#!/usr/bin/env python3
"""Build port and localization plans from a stock ISO and a prepared overlay.

The port plan carries language-neutral PC changes (graphics/60 FPS settings,
PC menu UI, HUD key labels); the localization plan carries translations,
font glyph edits and Coalesced language selection and expects the port plan
to be applied first. Stock game bytes are used for verification here and are
not written to either plan: the player's own files are patched during
installation.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import struct
import sys
import tempfile
import time
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(PROJECT, "tools"))
sys.path.insert(0, os.path.join(PROJECT, "tools", "ru"))
sys.path.insert(0, HERE)

import upkprops as up  # noqa: E402
from coalx import decrypt_bytes, encrypt_bytes  # noqa: E402
from pkg import Pkg  # noqa: E402
from ruplan import (  # noqa: E402
    PLAN_FORMAT, UI_MAGIC, UI_OP, _changed_chunks, _rebuild_chunks,
    apply_line_ops, apply_ui_ops, sha256_file,
)
from subsrewrite import rewrite_bytes, summary  # noqa: E402
from xdvdfs import Xdvdfs  # noqa: E402

SKIP_DIRS = {"__pycache__", ".git"}
SKIP_SUFFIXES = (".bak", ".tmp", ".log", ".pyc", ".probe")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def skipped(name: str) -> bool:
    lower = name.lower()
    return lower.endswith(SKIP_SUFFIXES) or ".bak_" in lower or ".tmp." in lower


def logical_from_bytes(data: bytes) -> bytes | None:
    handle = tempfile.NamedTemporaryFile(delete=False, suffix=".xxx")
    handle.write(data)
    handle.close()
    try:
        return Pkg(handle.name).decompress()
    except Exception:
        return None
    finally:
        os.remove(handle.name)


def encode_ui_ops(ops: list[tuple[int, int, bytes]]) -> bytes:
    raw = bytearray(UI_MAGIC)
    raw += struct.pack("<I", len(ops))
    for offset, delete, data in ops:
        raw += UI_OP.pack(offset, delete, len(data))
        raw += data
    return zlib.compress(bytes(raw), 9)


def encode_line_ops(ops: list[dict]) -> bytes:
    return zlib.compress(json.dumps(ops, ensure_ascii=False).encode("utf-8"), 9)


def diff_runs(old: bytes, new: bytes) -> list[tuple[int, int, bytes]]:
    if len(old) != len(new):
        raise ValueError("logical images differ in size")
    ops = []
    index = 0
    size = len(old)
    while index < size:
        if old[index] == new[index]:
            index += 1
            continue
        start = index
        while index < size and old[index] != new[index]:
            index += 1
        ops.append((start, index - start, new[start:index]))
    return ops


def coalesced_ops(stock_text: bytes, target_text: bytes) -> list[dict]:
    import difflib
    if not stock_text.startswith(b"..BE") or not target_text.startswith(b"..BE"):
        raise ValueError("unexpected Coalesced magic")
    stock_blocks = stock_text[4:].split(b"ENDBLOCK")
    target_blocks = target_text[4:].split(b"ENDBLOCK")
    if len(stock_blocks) != len(target_blocks):
        raise ValueError("Coalesced block count changed")
    ops = []
    for block, (old, new) in enumerate(zip(stock_blocks, target_blocks)):
        old_lines = old.split(b"\n")
        new_lines = new.split(b"\n")
        matcher = difflib.SequenceMatcher(None, old_lines, new_lines,
                                          autojunk=False)
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                continue
            ops.append({
                "block": block,
                "at": i1,
                "delete": i2 - i1,
                "insert": [base64.b64encode(line).decode("ascii")
                           for line in new_lines[j1:j2]],
            })
    return ops


def subtitle_plan(stock_image: bytes, target_image: bytes) -> list[list[str]]:
    stock_summary = summary(stock_image)
    target_summary = summary(target_image)
    stock_names = up.Names(stock_image, stock_summary["name_off"],
                           stock_summary["name_count"])
    target_names = up.Names(target_image, target_summary["name_off"],
                            target_summary["name_count"])
    stock_arrays = up.find_subtitle_arrays(stock_image, stock_names, 0,
                                           len(stock_image))
    target_arrays = up.find_subtitle_arrays(target_image, target_names, 0,
                                            len(target_image))
    stock_cues = [(tag, cue) for tag, cues in stock_arrays for cue in cues]
    target_cues = [(tag, cue) for tag, cues in target_arrays for cue in cues]
    if len(stock_cues) != len(target_cues):
        raise ValueError("subtitle cue count changed")
    counts: dict[str, int] = {}
    table = []
    for (_, old), (_, new) in zip(stock_cues, target_cues):
        key = hashlib.sha256(old["text"]).hexdigest()
        occurrence = counts.get(key, 0)
        counts[key] = occurrence + 1
        if occurrence:
            key = "%s#%d" % (key, occurrence)
        if old["text"] == new["text"]:
            continue
        text = new["text"].decode("cp1251").rstrip("\x00")
        text.encode("cp1251")
        table.append([key, text])
    return table


def store_subtitles(plan_dir: str, index: int, table: list[list[str]]) -> str:
    rel = "subs/%04d.json.z" % index
    path = os.path.join(plan_dir, *rel.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as handle:
        handle.write(zlib.compress(
            json.dumps(table, ensure_ascii=False).encode("utf-8"), 9))
    return rel


def store_ui(plan_dir: str, index: int, ops) -> str:
    rel = "ui/%04d.bin" % index
    path = os.path.join(plan_dir, *rel.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as handle:
        handle.write(encode_ui_ops(ops))
    return rel


def store_coalesced(plan_dir: str, index: int, ops) -> str:
    rel = "coalesced/%04d.bin" % index
    path = os.path.join(plan_dir, *rel.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as handle:
        handle.write(encode_line_ops(ops))
    return rel


# TransGame logical-image ranges that hold localization font remaps.
# Everything else that differs in TransGame (HUD key labels, aim CDO) is a
# port change shared by both installer modes.
TRANSGAME_LOC_RANGES = ((0x3C0000, 0x3D0000), (0x7C0000, 0x7D0000))


def is_transgame_loc_offset(offset: int) -> bool:
    return any(lo <= offset < hi for lo, hi in TRANSGAME_LOC_RANGES)


def split_language_text(stock_text: bytes, target_text: bytes) -> bytes:
    """Return target_text with its Language= lines restored to stock values."""
    if not stock_text.startswith(b"..BE") or not target_text.startswith(b"..BE"):
        raise ValueError("unexpected Coalesced magic")
    stock_blocks = stock_text[4:].split(b"ENDBLOCK")
    target_blocks = target_text[4:].split(b"ENDBLOCK")
    if len(stock_blocks) != len(target_blocks):
        raise ValueError("Coalesced block count changed")
    out = []
    for old, new in zip(stock_blocks, target_blocks):
        old_lines = old.split(b"\n")
        new_lines = new.split(b"\n")
        old_lang = [line for line in old_lines
                    if line.lstrip().startswith(b"Language=")]
        new_idx = [i for i, line in enumerate(new_lines)
                   if line.lstrip().startswith(b"Language=")]
        if len(old_lang) != len(new_idx):
            raise ValueError("Language= line count changed")
        restored = list(new_lines)
        for index, line in zip(new_idx, old_lang):
            prefix = restored[index][:len(restored[index])
                                      - len(restored[index].lstrip())]
            restored[index] = prefix + line.lstrip()
        out.append(b"\n".join(restored))
    return b"..BE" + b"ENDBLOCK".join(out)


def port_transgame_package_hash(stock: bytes, port_image: bytes,
                                 port_ops, label: str) -> str:
    handle = tempfile.NamedTemporaryFile(delete=False, suffix=".xxx")
    handle.write(stock)
    handle.close()
    try:
        package = Pkg(handle.name)
        chunks = _changed_chunks(package, port_ops)
        _rebuild_chunks(handle.name, port_image, chunks, label,
                        lambda *_: None, partial=True)
        return sha256_file(handle.name)
    finally:
        os.remove(handle.name)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--iso", required=True, help="stock Xbox 360 ISO (TU0)")
    parser.add_argument("--overlay", required=True,
                        help="prepared Russian overlay (TransGame or its parent)")
    parser.add_argument("--out", default=os.path.join(PROJECT, "payload_builder",
                                                      "ruplan"),
                        help="output localization plan directory")
    parser.add_argument("--port-out", default=os.path.join(PROJECT,
                                                           "payload_builder",
                                                           "portplan"),
                        help="output port plan directory")
    args = parser.parse_args(argv)

    overlay = os.path.abspath(args.overlay)
    nested = os.path.join(overlay, "TransGame")
    if os.path.isdir(nested):
        overlay = nested
    if not os.path.isdir(overlay):
        raise SystemExit("error: overlay not found: %s" % overlay)
    out = os.path.abspath(args.out)
    port_out = os.path.abspath(args.port_out)
    for plan_dir in (out, port_out):
        if os.path.isdir(plan_dir):
            for name in ("ui", "subs", "coalesced"):
                folder = os.path.join(plan_dir, name)
                if os.path.isdir(folder):
                    for item in os.listdir(folder):
                        os.remove(os.path.join(folder, item))
        os.makedirs(plan_dir, exist_ok=True)

    image = Xdvdfs(args.iso)
    files = []
    port_files = []
    startup_spec = None
    counters = {"ui": 0, "subs": 0, "coalesced": 0}
    port_counters = {"ui": 0, "coalesced": 0}
    total_target = 0
    port_total_target = 0
    skipped_identical = 0
    failures = []

    def stock_path(rel: str) -> str:
        return "TransGame/" + rel.replace("\\", "/")

    def read_stock(rel: str) -> bytes | None:
        try:
            return image.read_file(stock_path(rel))
        except (FileNotFoundError, IsADirectoryError):
            return None

    try:
        paths = []
        for root, dirs, names in os.walk(overlay):
            dirs[:] = sorted(name for name in dirs if name.lower() not in SKIP_DIRS)
            for name in sorted(names):
                if skipped(name):
                    continue
                path = os.path.join(root, name)
                rel = os.path.relpath(path, overlay).replace("\\", "/")
                paths.append(rel)
        paths.sort()

        for rel in paths:
            path = os.path.join(overlay, *rel.split("/"))
            target = open(path, "rb").read()
            if rel == "CookedXenon/Startup_RUS.xxx":
                continue
            source_rel = rel
            stock = read_stock(rel)
            if rel == "Localization/Cooked/Xenon/Coalesced.RUS":
                source_rel = "Localization/Cooked/Xenon/Coalesced.int"
                stock = read_stock(source_rel)
                if stock is None:
                    raise SystemExit("error: %s not found in ISO" % source_rel)
                source_text = decrypt_bytes(stock)
                target_text = decrypt_bytes(target)
                ops = coalesced_ops(source_text, target_text)
                if apply_line_ops(source_text, ops) != target_text:
                    raise SystemExit("error: Coalesced plan verification failed: %s"
                                     % rel)
                if encrypt_bytes(target_text) != target:
                    raise SystemExit("error: Coalesced re-encryption failed: %s" % rel)
                counters["coalesced"] += 1
                data_rel = store_coalesced(out, counters["coalesced"], ops)
                files.append({
                    "mode": "coalesced",
                    "target": rel,
                    "source": source_rel,
                    "data": data_rel,
                    "stock_sha256": sha256_bytes(stock),
                    "target_sha256": sha256_bytes(target),
                })
                print("%-72s coalesced %6d op(s)" % (rel, len(ops)))
                total_target += len(target)
                continue
            if stock is None:
                failures.append("%s: not found in ISO" % rel)
                continue
            if stock == target:
                skipped_identical += 1
                continue
            if rel.endswith("_LOC_int.xxx"):
                stock_image = logical_from_bytes(stock)
                target_image = logical_from_bytes(target)
                if stock_image is None or target_image is None:
                    failures.append("%s: cannot decompress" % rel)
                    continue
                table = subtitle_plan(stock_image, target_image)
                handle = tempfile.NamedTemporaryFile(delete=False, suffix=".xxx")
                handle.write(stock)
                handle.close()
                try:
                    rebuilt, _, _ = rewrite_bytes(handle.name,
                                                  dict(table), hashed=True)
                finally:
                    os.remove(handle.name)
                if rebuilt is None or logical_from_bytes(rebuilt) != target_image:
                    failures.append("%s: subtitle table verification failed" % rel)
                    continue
                counters["subs"] += 1
                data_rel = store_subtitles(out, counters["subs"], table)
                files.append({
                    "mode": "subs",
                    "target": rel,
                    "data": data_rel,
                    "stock_sha256": sha256_bytes(stock),
                    "target_sha256": sha256_bytes(target_image),
                })
                print("%-72s subs %6d change(s)"
                      % (rel, len(table)))
                total_target += len(target_image)
                continue
            if rel == "Config/Xenon/Cooked/Coalesced.ini":
                source_text = decrypt_bytes(stock)
                target_text = decrypt_bytes(target)
                try:
                    port_text = split_language_text(source_text, target_text)
                except ValueError as exc:
                    failures.append("%s: %s" % (rel, exc))
                    continue
                port_ops = coalesced_ops(source_text, port_text)
                loc_ops = coalesced_ops(port_text, target_text)
                if apply_line_ops(source_text, port_ops) != port_text:
                    failures.append("%s: port plan verification failed" % rel)
                    continue
                if apply_line_ops(port_text, loc_ops) != target_text:
                    failures.append("%s: Coalesced plan verification failed" % rel)
                    continue
                if encrypt_bytes(target_text) != target:
                    failures.append("%s: Coalesced re-encryption failed" % rel)
                    continue
                port_bytes = encrypt_bytes(port_text)
                port_sha = sha256_bytes(port_bytes)
                if port_text != source_text:
                    port_counters["coalesced"] += 1
                    data_rel = store_coalesced(port_out,
                                               port_counters["coalesced"],
                                               port_ops)
                    port_files.append({
                        "mode": "coalesced",
                        "target": rel,
                        "source": rel,
                        "data": data_rel,
                        "stock_sha256": sha256_bytes(stock),
                        "target_sha256": port_sha,
                    })
                    port_total_target += len(target)
                    print("%-72s port coalesced %6d op(s)"
                          % (rel, len(port_ops)))
                if loc_ops:
                    counters["coalesced"] += 1
                    data_rel = store_coalesced(out, counters["coalesced"], loc_ops)
                    files.append({
                        "mode": "coalesced",
                        "target": rel,
                        "source": rel,
                        "data": data_rel,
                        "stock_sha256": port_sha,
                        "target_sha256": sha256_bytes(target),
                    })
                    total_target += len(target)
                    print("%-72s coalesced %6d op(s)" % (rel, len(loc_ops)))
                continue

            stock_image = logical_from_bytes(stock)
            target_image = logical_from_bytes(target)
            if stock_image is not None and target_image is not None:
                if rel == "CookedXenon/UI_FrontEnd_m.xxx":
                    try:
                        ops = diff_runs(stock_image, target_image)
                    except ValueError:
                        failures.append("%s: logical size changed" % rel)
                        continue
                    if apply_ui_ops(stock_image, ops) != target_image:
                        failures.append("%s: port UI plan verification failed" % rel)
                        continue
                    port_counters["ui"] += 1
                    data_rel = store_ui(port_out, port_counters["ui"], ops)
                    port_files.append({
                        "mode": "ui_pkg",
                        "target": rel,
                        "data": data_rel,
                        "stock_sha256": sha256_bytes(stock),
                        "target_sha256": sha256_bytes(target_image),
                    })
                    port_total_target += len(target_image)
                    print("%-72s port ui %6d run(s), %d bytes"
                          % (rel, len(ops),
                             sum(len(item[2]) for item in ops)))
                    continue
                if rel == "CookedXenon/TransGame.xxx":
                    try:
                        ops = diff_runs(stock_image, target_image)
                    except ValueError:
                        failures.append("%s: logical size changed" % rel)
                        continue
                    port_ops = [item for item in ops
                                if not is_transgame_loc_offset(item[0])]
                    loc_ops = [item for item in ops
                               if is_transgame_loc_offset(item[0])]
                    port_image = apply_ui_ops(stock_image, port_ops)
                    if apply_ui_ops(port_image, loc_ops) != target_image:
                        failures.append("%s: TransGame split verification failed"
                                        % rel)
                        continue
                    port_pkg_sha = sha256_bytes(stock)
                    if port_ops:
                        port_counters["ui"] += 1
                        data_rel = store_ui(port_out, port_counters["ui"],
                                            port_ops)
                        port_files.append({
                            "mode": "ui_pkg",
                            "target": rel,
                            "data": data_rel,
                            "stock_sha256": sha256_bytes(stock),
                            "target_sha256": sha256_bytes(port_image),
                            "partial_blocks": True,
                        })
                        port_pkg_sha = port_transgame_package_hash(
                            stock, port_image, port_ops, rel)
                        port_total_target += len(target_image)
                        print("%-72s port ui %6d run(s), %d bytes"
                              % (rel, len(port_ops),
                                 sum(len(item[2]) for item in port_ops)))
                    if loc_ops:
                        counters["ui"] += 1
                        data_rel = store_ui(out, counters["ui"], loc_ops)
                        files.append({
                            "mode": "ui_pkg",
                            "target": rel,
                            "data": data_rel,
                            "stock_sha256": port_pkg_sha,
                            "target_sha256": sha256_bytes(target_image),
                            "partial_blocks": True,
                        })
                        total_target += len(target_image)
                        print("%-72s ui %6d run(s), %d bytes"
                              % (rel, len(loc_ops),
                                 sum(len(item[2]) for item in loc_ops)))
                    continue
                if rel == "CookedXenon/Startup_int.xxx":
                    if stock_image == target_image:
                        skipped_identical += 1
                        continue
                try:
                    ops = diff_runs(stock_image, target_image)
                except ValueError:
                    failures.append("%s: logical size changed" % rel)
                    continue
                if apply_ui_ops(stock_image, ops) != target_image:
                    failures.append("%s: UI plan verification failed" % rel)
                    continue
                counters["ui"] += 1
                data_rel = store_ui(out, counters["ui"], ops)
                files.append({
                    "mode": "ui_pkg",
                    "target": rel,
                    "data": data_rel,
                    "stock_sha256": sha256_bytes(stock),
                    "target_sha256": sha256_bytes(target_image),
                })
                print("%-72s ui %6d run(s), %d bytes"
                      % (rel, len(ops), sum(len(item[2]) for item in ops)))
                total_target += len(target_image)
                continue

            ops = diff_runs(stock, target)
            if apply_ui_ops(stock, ops) != target:
                failures.append("%s: raw plan verification failed" % rel)
                continue
            counters["ui"] += 1
            data_rel = store_ui(out, counters["ui"], ops)
            files.append({
                "mode": "raw",
                "target": rel,
                "data": data_rel,
                "stock_sha256": sha256_bytes(stock),
                "target_sha256": sha256_bytes(target),
            })
            print("%-72s raw %6d run(s)" % (rel, len(ops)))
            total_target += len(target)

        startup_int_rel = "CookedXenon/Startup_int.xxx"
        startup_rus_rel = "CookedXenon/Startup_RUS.xxx"
        target_int = open(os.path.join(overlay, *startup_int_rel.split("/")),
                          "rb").read() if os.path.isfile(
            os.path.join(overlay, *startup_int_rel.split("/"))) else None
        target_rus = open(os.path.join(overlay, *startup_rus_rel.split("/")),
                          "rb").read() if os.path.isfile(
            os.path.join(overlay, *startup_rus_rel.split("/"))) else None
        if target_int is None or target_rus is None:
            failures.append("Startup_RUS.xxx: overlay package missing")
        else:
            int_image = logical_from_bytes(target_int)
            rus_image = logical_from_bytes(target_rus)
            if int_image is None or rus_image is None:
                failures.append("Startup_RUS.xxx: cannot decompress")
            else:
                try:
                    runs = diff_runs(int_image, rus_image)
                except ValueError:
                    runs = None
                edits = []
                if runs is not None and len(int_image) == len(rus_image):
                    for offset, length, data in runs:
                        old = int_image[offset:offset + length]
                        if len(old) != len(data):
                            runs = None
                            break
                        edits.append([offset, old.hex(), data.hex()])
                if runs is None or not edits:
                    failures.append("Startup_RUS.xxx: derivation is not possible")
                else:
                    startup_spec = {
                        "source": startup_int_rel,
                        "target": startup_rus_rel,
                        "target_sha256": sha256_bytes(rus_image),
                        "edits": edits,
                    }
                    print("%-72s derived %d edit(s)"
                          % (startup_rus_rel, len(edits)))
    finally:
        image.close()

    if failures:
        for failure in failures:
            print("error:", failure)
        return 1

    created = time.strftime("%Y-%m-%dT%H:%M:%S")
    game = "Transformers: Dark of the Moon (Xbox 360, TU0)"
    port_manifest = {
        "format": PLAN_FORMAT,
        "kind": "port",
        "game": game,
        "created": created,
        "files": port_files,
        "summary": {
            "files": len(port_files),
            "ui": port_counters["ui"],
            "subtitles": 0,
            "coalesced": port_counters["coalesced"],
            "target_bytes": port_total_target,
        },
    }
    manifest = {
        "format": PLAN_FORMAT,
        "kind": "localization",
        "game": game,
        "created": created,
        "files": files,
        "startup_rus": startup_spec,
        "summary": {
            "files": len(files),
            "skipped_identical": skipped_identical,
            "ui": counters["ui"],
            "subtitles": counters["subs"],
            "coalesced": counters["coalesced"],
            "target_bytes": total_target,
        },
    }
    for plan_dir, data in ((port_out, port_manifest), (out, manifest)):
        with open(os.path.join(plan_dir, "manifest.json"), "w",
                  encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
    print()
    print("portplan:", port_out)
    print("files: %d (%d UI, %d Coalesced)"
          % (len(port_files), port_counters["ui"],
             port_counters["coalesced"]))
    print("ruplan:", out)
    print("files: %d, identical skipped: %d" % (len(files), skipped_identical))
    print("data: %d UI, %d subtitle, %d Coalesced"
          % (counters["ui"], counters["subs"], counters["coalesced"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
