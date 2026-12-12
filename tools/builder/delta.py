#!/usr/bin/env python3
"""Small binary delta format used by the local DOTM builder.

The patch stores chunk copies from the original file plus literal replacement
data. Chunks are compared with difflib, so insertions and deletions still
produce useful copy operations. The operation stream is zlib-compressed.
"""

from __future__ import annotations

import difflib
import hashlib
import os
import struct
import zlib

MAGIC = b"DOTMDP1\0"
HEADER = struct.Struct("<8sIQQ32s32sQ")
CHUNK = 4096


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _chunks(data: bytes) -> list[bytes]:
    return [data[pos:pos + CHUNK] for pos in range(0, len(data), CHUNK)]


def _pack_ops(ops: list[tuple[int, int, bytes]]) -> bytes:
    out = bytearray()
    for kind, offset, payload in ops:
        if kind == 0:
            out += struct.pack("<BQQ", 0, offset, payload)
        else:
            out += struct.pack("<BQ", 1, len(payload))
            out += payload
    return zlib.compress(bytes(out), 9)


def _unpack_ops(blob: bytes) -> list[tuple[int, int, bytes]]:
    raw = zlib.decompress(blob)
    ops = []
    pos = 0
    while pos < len(raw):
        kind = raw[pos]
        pos += 1
        if kind == 0:
            offset, length = struct.unpack_from("<QQ", raw, pos)
            pos += 16
            ops.append((0, offset, length))
            continue
        if kind != 1:
            raise ValueError("unknown delta operation %d" % kind)
        (length,) = struct.unpack_from("<Q", raw, pos)
        pos += 8
        if pos + length > len(raw):
            raise ValueError("truncated literal in delta")
        ops.append((1, 0, raw[pos:pos + length]))
        pos += length
    return ops


def create_delta(source: bytes, target: bytes) -> bytes:
    if not source:
        ops = [(1, 0, target)] if target else []
    else:
        src_chunks = _chunks(source)
        tgt_chunks = _chunks(target)
        matcher = difflib.SequenceMatcher(None, src_chunks, tgt_chunks,
                                          autojunk=False)
        ops = []
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                length = sum(len(chunk) for chunk in tgt_chunks[j1:j2])
                ops.append((0, i1 * CHUNK, length))
            elif tag in ("replace", "insert"):
                start = j1 * CHUNK
                end = min(j2 * CHUNK, len(target))
                ops.append((1, 0, target[start:end]))
    body = _pack_ops(ops)
    header = HEADER.pack(MAGIC, 1, len(source), len(target),
                         bytes.fromhex(sha256(source)),
                         bytes.fromhex(sha256(target)), len(body))
    return header + body


def apply_delta(source: bytes, patch: bytes) -> bytes:
    if len(patch) < HEADER.size:
        raise ValueError("truncated delta header")
    magic, version, source_size, target_size, source_hash, target_hash, body_len = \
        HEADER.unpack_from(patch)
    if magic != MAGIC:
        raise ValueError("bad delta magic")
    if version != 1:
        raise ValueError("unsupported delta version %d" % version)
    if source_size != len(source):
        raise ValueError("source size mismatch: %d != %d"
                         % (len(source), source_size))
    if hashlib.sha256(source).digest() != source_hash:
        raise ValueError("source SHA256 mismatch")
    if len(patch) < HEADER.size + body_len:
        raise ValueError("truncated delta body")
    out = bytearray()
    for kind, offset, payload in _unpack_ops(patch[HEADER.size:HEADER.size + body_len]):
        if kind == 0:
            if offset + payload > len(source):
                raise ValueError("delta copy outside source")
            out += source[offset:offset + payload]
        else:
            out += payload
    if len(out) != target_size:
        raise ValueError("target size mismatch: %d != %d"
                         % (len(out), target_size))
    if hashlib.sha256(out).digest() != target_hash:
        raise ValueError("target SHA256 mismatch")
    return bytes(out)


def create_patch_file(source_path: str, target_path: str, patch_path: str) -> dict:
    with open(source_path, "rb") as handle:
        source = handle.read()
    with open(target_path, "rb") as handle:
        target = handle.read()
    patch = create_delta(source, target)
    os.makedirs(os.path.dirname(os.path.abspath(patch_path)), exist_ok=True)
    with open(patch_path, "wb") as handle:
        handle.write(patch)
    return {
        "source_size": len(source),
        "target_size": len(target),
        "source_sha256": sha256(source),
        "target_sha256": sha256(target),
        "patch_size": len(patch),
    }


def apply_patch_file(source_path: str, patch_path: str, target_path: str) -> None:
    with open(source_path, "rb") as handle:
        source = handle.read()
    with open(patch_path, "rb") as handle:
        patch = handle.read()
    target = apply_delta(source, patch)
    os.makedirs(os.path.dirname(os.path.abspath(target_path)), exist_ok=True)
    with open(target_path, "wb") as handle:
        handle.write(target)
