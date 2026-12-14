#!/usr/bin/env python3
"""Rewrite variable-length subtitle strings inside UE3 Xenon packages.

The game stores dialogue subtitles in SoundNodeWaveEx exports as
ArrayProperty 'Subtitles' of struct SubtitleCue { FString Text; float Time; }.
Changing text length requires updating:
  - the FString length and the StrProperty tag size,
  - the ArrayProperty size,
  - every following export's SerialSize/SerialOffset,
  - the LZO chunk table.

Translation file format: UTF-8 TSV, one `original<TAB>translation` pair per
line. Only exact matches are replaced. The translation is encoded as cp1251.

Usage:
    py -3 tools/ru/subsrewrite.py input_LOC_int.xxx output_LOC_int.xxx ru.tsv
"""

from __future__ import annotations

import argparse
import hashlib
import os
import struct
import sys
import tempfile

import upkprops as up
from pkg import Pkg


def summary(img):
    o = 0x10
    gl = up.be32(img, o)
    o += 4 + gl
    return dict(
        header_size=up.be32(img, 0x0C),
        name_count=up.be32(img, o + 4),
        name_off=up.be32(img, o + 8),
        export_count=up.be32(img, o + 12),
        export_off=up.be32(img, o + 16),
    )


def find_export_fields(img, sm):
    lo = sm["export_off"]
    hi = min(len(img), lo + sm["export_count"] * 96)
    target = len(img)
    cands = {}
    for p in range(lo, hi - 8):
        s = up.be32(img, p)
        o = up.be32(img, p + 4)
        if s <= 0 or o <= 0 or o + s > target:
            continue
        if o < lo + sm["export_count"] * 40:
            continue
        cands.setdefault(o, {}).setdefault(s, []).append(p)
    n = sm["export_count"]
    sys.setrecursionlimit(max(10000, n * 4))
    seen = set()

    def dfs(o, d):
        if d == n:
            return [] if o == target else None
        key = (o, d)
        if key in seen:
            return None
        seen.add(key)
        for s in cands.get(o, ()):
            if o + s not in cands and d + 1 < n:
                continue
            r = dfs(o + s, d + 1)
            if r is not None:
                return [(o, s)] + r
        return None

    chain = None
    order = sorted(cands)
    hs = sm["header_size"]
    if hs in cands:
        order.remove(hs)
        order.insert(0, hs)
    for o0 in order:
        r = dfs(o0, 0)
        if r is not None:
            chain = r
            break
    if chain is None:
        raise RuntimeError("export chain not found (%d offsets, want %d, end %d)"
                           % (len(cands), n, target))
    out = []
    for o, s in chain:
        pos = cands[o][s]
        if len(pos) != 1:
            raise RuntimeError("ambiguous field pos for (%d,%d): %s" % (s, o, pos))
        out.append((pos[0], s, o))
    return out


def collect_string_edits(img, tr, hashed=False, counts=None):
    sm = summary(img)
    names = up.Names(img, sm["name_off"], sm["name_count"])
    arrays = up.find_subtitle_arrays(img, names, 0, len(img))
    field_edits = []
    str_edits = []
    for tag, cues in arrays:
        total = 0
        for cue in cues:
            old = cue["length"]
            src = cue["text"].decode("cp1251", "replace")
            if hashed:
                key = hashlib.sha256(cue["text"]).hexdigest()
                occurrence = counts.get(key, 0)
                counts[key] = occurrence + 1
                if occurrence:
                    key = "%s#%d" % (key, occurrence)
                ru = tr.get(key)
            else:
                ru = tr.get(src)
            if ru is None:
                continue
            nb = ru.encode("cp1251") + b"\0"
            newlen = len(nb)
            if newlen == old and nb == cue["text"]:
                continue
            if up.be32(img, cue["text_off"] - 4) != old:
                continue
            if up.be32(img, cue["text_off"] - 12) != 4 + old:
                continue
            field_edits.append((cue["text_off"] - 12, struct.pack(">i", 4 + newlen)))
            field_edits.append((cue["text_off"] - 4, struct.pack(">i", newlen)))
            str_edits.append((cue["text_off"], old, nb))
            total += newlen - old
        if total != 0 or str_edits:
            apos = tag["val_off"] - 8
            if up.be32(img, apos) == tag["size"]:
                field_edits.append((apos, struct.pack(">i", tag["size"] + total)))
    return field_edits, str_edits, sm


def rewrite_bytes(in_path, tr, hashed=False):
    pk = Pkg(in_path)
    img = bytearray(pk.decompress())
    old_len = len(img)
    field_edits, str_edits, sm = collect_string_edits(
        img, tr, hashed=hashed, counts={} if hashed else None)
    if not str_edits:
        return None, 0, []
    exports = find_export_fields(img, sm)
    deltas = [0] * len(exports)
    for off, old, nb in str_edits:
        for k, (fp, s, o) in enumerate(exports):
            if o <= off < o + s:
                deltas[k] += len(nb) - old
                break
        else:
            raise RuntimeError("string edit outside exports at %d" % off)
    total_delta = sum(deltas)
    all_edits = [(p, 4, b) for p, b in field_edits]
    all_edits += [(off, old, nb) for off, old, nb in str_edits]
    all_edits.sort(key=lambda e: e[0], reverse=True)
    for pos, oldlen, blob in all_edits:
        img[pos:pos + oldlen] = blob
    cum = 0
    for k, (fp, s, o) in enumerate(exports):
        struct.pack_into(">i", img, fp, s + deltas[k])
        struct.pack_into(">i", img, fp + 4, o + cum)
        cum += deltas[k]
    assert len(img) == old_len + total_delta
    chunk_delta = [0] * len(pk.chunks)
    for off, old, nb in str_edits:
        for i, (uoff, usize, coff, csize) in enumerate(pk.chunks):
            if uoff <= off < uoff + usize:
                chunk_delta[i] += len(nb) - old
                break
        else:
            raise RuntimeError("string edit outside chunks at %d" % off)
    cum = 0
    for i, (uoff, usize, coff, csize) in enumerate(pk.chunks):
        pk.chunks[i][0] = uoff + cum
        pk.chunks[i][1] = usize + chunk_delta[i]
        if chunk_delta[i]:
            bs = pk.chunk_blobs[i]["block_size"] or 131072
            newsize = usize + chunk_delta[i]
            us = [bs] * (newsize // bs) + [newsize % bs]
            if us[-1] == 0:
                us.pop()
            pk.chunk_blobs[i]["blocks"] = [(0, u) for u in us]
        cum += chunk_delta[i]
    out = pk.rebuild(bytes(img), 0, len(img) + 1)
    with tempfile.NamedTemporaryFile(delete=False, suffix=".xxx") as handle:
        handle.write(out)
        tmp_path = handle.name
    try:
        dec = Pkg(tmp_path).decompress()
        if dec != bytes(img):
            raise RuntimeError("rebuild mismatch")
        sm2 = summary(dec)
        names2 = up.Names(dec, sm2["name_off"], sm2["name_count"])
        arrays2 = up.find_subtitle_arrays(dec, names2, 0, len(dec))
        got = [c["text"].decode("cp1251", "replace") for _, cs in arrays2 for c in cs]
    finally:
        os.unlink(tmp_path)
    return out, total_delta, got


def load_translations(path):
    table = {}
    with open(path, encoding="utf-8-sig") as handle:
        for line in handle:
            line = line.rstrip("\r\n")
            if not line or line.startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) < 2:
                continue
            table[parts[0]] = parts[1]
    return table


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("input", help="original *_LOC_int.xxx")
    parser.add_argument("output", help="output package")
    parser.add_argument("translations", help="UTF-8 TSV: original<TAB>translation")
    args = parser.parse_args(argv)

    table = load_translations(args.translations)
    out, delta, cues = rewrite_bytes(args.input, table)
    if out is None:
        print("no matching subtitles; nothing written")
        return 1
    with open(args.output, "wb") as handle:
        handle.write(out)
    print("%s -> %s: %d lines, size delta %+d"
          % (args.input, args.output, len(cues), delta))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
