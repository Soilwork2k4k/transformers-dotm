#!/usr/bin/env python3
"""Apply a port or localization plan to a DOTM installation.

The plan carries only edit operations and hashes, never stock game bytes:
every operation is validated against the user's own files. UI packages are
edited in the decompressed logical image; only the chunks that actually
change are recompressed. A port plan is applied first in both installer
modes; the Russian localization plan layers on top of it in ru mode.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import shutil
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(PROJECT, "tools", "ru"))

from coalx import decrypt_bytes, encrypt_bytes  # noqa: E402
from pkg import Pkg  # noqa: E402
from subsrewrite import rewrite_bytes  # noqa: E402

PLAN_FORMAT = 1
UI_MAGIC = b"RUUI1\0"
UI_OP = struct.Struct("<QQI")


class PlanError(RuntimeError):
    pass


def sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_plan(plan_dir: str) -> dict:
    path = os.path.join(os.path.abspath(plan_dir), "manifest.json")
    if not os.path.isfile(path):
        raise PlanError("plan manifest not found: %s" % path)
    with open(path, encoding="utf-8") as handle:
        plan = json.load(handle)
    if plan.get("format") != PLAN_FORMAT:
        raise PlanError("unsupported plan format")
    return plan


def plan_targets(plan: dict) -> list[str]:
    return [entry["target"] for entry in plan.get("files", [])]


def _target_path(game_root: str, target: str, base: str = "TransGame") -> str:
    parts = target.replace("\\", "/").split("/")
    return os.path.join(game_root, base, *parts)


def _check_hash(path: str, expected: str, label: str) -> None:
    actual = sha256_file(path)
    if actual != expected:
        raise PlanError("unexpected file: %s (SHA256 %s, expected %s)"
                        % (label, actual[:16], expected[:16]))


def _write_atomic(path: str, data: bytes) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    temp = path + ".dotmnew"
    try:
        with open(temp, "wb") as handle:
            handle.write(data)
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.remove(temp)


def _decode_line_ops(blob: bytes) -> list[dict]:
    raw = zlib.decompress(blob)
    return json.loads(raw.decode("utf-8"))


def apply_line_ops(text: bytes, ops: list[dict]) -> bytes:
    if not text.startswith(b".."):
        raise PlanError("Coalesced logical text has bad magic")
    blocks = text[4:].split(b"ENDBLOCK")
    grouped: dict[int, list[dict]] = {}
    for op in ops:
        grouped.setdefault(int(op["block"]), []).append(op)
    for index, entries in grouped.items():
        if index < 0 or index >= len(blocks):
            raise PlanError("Coalesced block %d out of range" % index)
        lines = blocks[index].split(b"\n")
        for op in sorted(entries, key=lambda item: int(item["at"]), reverse=True):
            at = int(op["at"])
            delete = int(op["delete"])
            insert = [base64.b64decode(item) for item in op["insert"]]
            if at < 0 or at + delete > len(lines):
                raise PlanError("Coalesced line op out of range in block %d" % index)
            lines[at:at + delete] = insert
        blocks[index] = b"\n".join(lines)
    return b"..BE" + b"ENDBLOCK".join(blocks)


def _decode_ui_ops(blob: bytes) -> list[tuple[int, int, bytes]]:
    raw = zlib.decompress(blob)
    if not raw.startswith(UI_MAGIC):
        raise PlanError("bad UI plan magic")
    pos = len(UI_MAGIC)
    (count,) = struct.unpack_from("<I", raw, pos)
    pos += 4
    ops = []
    for _ in range(count):
        offset, delete, length = UI_OP.unpack_from(raw, pos)
        pos += UI_OP.size
        data = raw[pos:pos + length]
        if len(data) != length:
            raise PlanError("truncated UI plan")
        pos += length
        ops.append((offset, delete, data))
    if pos != len(raw):
        raise PlanError("trailing UI plan data")
    return ops


def apply_ui_ops(image: bytes, ops: list[tuple[int, int, bytes]]) -> bytes:
    out = bytearray(image)
    for offset, delete, insert in reversed(ops):
        if offset < 0 or offset + delete > len(out):
            raise PlanError("UI op out of range at 0x%X" % offset)
        out[offset:offset + delete] = insert
    return bytes(out)


def _changed_chunks(pkg: Pkg, ops: list[tuple[int, int, bytes]]) -> list[int]:
    result = []
    for index, (uoff, usize, _, _) in enumerate(pkg.chunks):
        for offset, delete, _ in ops:
            end = offset + max(delete, 1)
            if offset < uoff + usize and end > uoff:
                result.append(index)
                break
    return result


def _rebuild_chunks(path: str, image: bytes, chunks: list[int],
                    label: str, log, partial: bool = False) -> None:
    temp = path + ".dotmnew"
    shutil.copy2(path, temp)
    try:
        for index in sorted(chunks):
            package = Pkg(temp)
            uoff, usize, _, _ = package.chunks[index]
            data = package.rebuild(image, uoff, uoff + usize,
                                   partial=partial)
            with open(temp, "wb") as handle:
                handle.write(data)
        if Pkg(temp).decompress() != image:
            raise PlanError("rebuilt package does not round-trip: %s" % label)
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.remove(temp)
    log("  %s: %d chunk(s) rebuilt" % (label, len(chunks)))


def _apply_package(game_root: str, entry: dict, ops_blob: bytes, log) -> None:
    target = entry["target"]
    path = _target_path(game_root, target)
    if not os.path.isfile(path):
        raise PlanError("game file missing: %s" % target)
    _check_hash(path, entry["stock_sha256"], target)
    package = Pkg(path)
    image = package.decompress()
    ops = _decode_ui_ops(ops_blob)
    edited = apply_ui_ops(image, ops)
    if sha256_bytes(edited) != entry["target_sha256"]:
        raise PlanError("plan edit mismatch: %s" % target)
    chunks = _changed_chunks(package, ops)
    _rebuild_chunks(path, edited, chunks, target, log,
                    partial=bool(entry.get("partial_blocks")))


def _apply_raw(game_root: str, entry: dict, ops_blob: bytes, log) -> None:
    target = entry["target"]
    path = _target_path(game_root, target)
    if not os.path.isfile(path):
        raise PlanError("game file missing: %s" % target)
    _check_hash(path, entry["stock_sha256"], target)
    data = apply_ui_ops(open(path, "rb").read(), _decode_ui_ops(ops_blob))
    if sha256_bytes(data) != entry["target_sha256"]:
        raise PlanError("plan edit mismatch: %s" % target)
    _write_atomic(path, data)
    log("  %s: patched" % target)


def _apply_coalesced(game_root: str, entry: dict, plan_dir: str, log) -> None:
    target = entry["target"]
    path = _target_path(game_root, target)
    source_rel = entry.get("source", target)
    source_path = _target_path(game_root, source_rel)
    if not os.path.isfile(source_path):
        raise PlanError("game file missing: %s" % source_rel)
    _check_hash(source_path, entry["stock_sha256"], source_rel)
    blob = open(os.path.join(plan_dir, entry["data"]), "rb").read()
    ops = _decode_line_ops(blob)
    text = decrypt_bytes(open(source_path, "rb").read())
    edited = apply_line_ops(text, ops)
    data = encrypt_bytes(edited)
    if sha256_bytes(data) != entry["target_sha256"]:
        raise PlanError("plan edit mismatch: %s" % target)
    _write_atomic(path, data)
    log("  %s: %d line op(s)" % (target, len(ops)))


def _apply_subtitles(game_root: str, entry: dict, plan_dir: str, log) -> None:
    target = entry["target"]
    path = _target_path(game_root, target)
    if not os.path.isfile(path):
        raise PlanError("game file missing: %s" % target)
    _check_hash(path, entry["stock_sha256"], target)
    blob = open(os.path.join(plan_dir, entry["data"]), "rb").read()
    entries = json.loads(zlib.decompress(blob).decode("utf-8"))
    table = {key: value for key, value in entries}
    data, delta, cues = rewrite_bytes(path, table, hashed=True)
    if data is None:
        raise PlanError("no subtitles matched in %s" % target)
    temp = path + ".dotmnew"
    try:
        with open(temp, "wb") as handle:
            handle.write(data)
        if sha256_bytes(Pkg(temp).decompress()) != entry["target_sha256"]:
            raise PlanError("subtitle rebuild mismatch: %s" % target)
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.remove(temp)
    log("  %s: %d cue(s), %+d bytes" % (target, len(cues), delta))


def _derive_startup_rus(game_root: str, spec: dict, log) -> None:
    source_rel = spec["source"]
    target_rel = spec["target"]
    source = _target_path(game_root, source_rel)
    target = _target_path(game_root, target_rel)
    if not os.path.isfile(source):
        raise PlanError("game file missing: %s" % source_rel)
    package = Pkg(source)
    image = bytearray(package.decompress())
    changed = set()
    for offset, old_hex, new_hex in spec["edits"]:
        old = bytes.fromhex(old_hex)
        new = bytes.fromhex(new_hex)
        if image[offset:offset + len(old)] == new:
            continue
        if image[offset:offset + len(old)] != old:
            raise PlanError("unexpected bytes in %s at 0x%X" % (source_rel, offset))
        image[offset:offset + len(new)] = new
        changed.add(offset)
    if sha256_bytes(image) != spec["target_sha256"]:
        raise PlanError("startup package mismatch: %s" % target_rel)
    shutil.copy2(source, target)
    _rebuild_chunks(target, bytes(image),
                    _changed_chunks(package,
                                    [(offset, 0, b"") for offset in changed]),
                    target_rel, log)


def apply_plan(game_root: str, plan_dir: str, log, label: str | None = None) -> None:
    plan_dir = os.path.abspath(plan_dir)
    plan = load_plan(plan_dir)
    if label is None:
        label = "portplan" if plan.get("kind") == "port" else "ruplan"
    log("%s: %d file(s)" % (label, len(plan.get("files", []))))
    for entry in plan.get("files", []):
        mode = entry.get("mode")
        if mode == "derived":
            continue
        blob = b""
        if entry.get("data"):
            blob = open(os.path.join(plan_dir, entry["data"]), "rb").read()
        if mode == "coalesced":
            _apply_coalesced(game_root, entry, plan_dir, log)
        elif mode == "ui_pkg":
            _apply_package(game_root, entry, blob, log)
        elif mode == "raw":
            _apply_raw(game_root, entry, blob, log)
        elif mode == "subs":
            _apply_subtitles(game_root, entry, plan_dir, log)
        else:
            raise PlanError("unknown plan mode: %s" % mode)
    startup = plan.get("startup_rus")
    if startup:
        _derive_startup_rus(game_root, startup, log)


def apply_ruplan(game_root: str, plan_dir: str, log) -> None:
    apply_plan(game_root, plan_dir, log)
