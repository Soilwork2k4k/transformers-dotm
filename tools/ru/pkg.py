#!/usr/bin/env python3
"""UE3 Xenon (big-endian, LZO) package reader and repacker.

The on-disk .xxx is a package header followed by a chunk table and
LZO-compressed blocks. Editing happens on the decompressed logical image;
`rebuild` recompresses only the chunks that overlap the edited span and
copies the rest untouched.

LZO1X decompression is implemented in pure Python (`lzo1x.py`); no external
minilzo binary is required.

Usage:
    py -3 tools/ru/pkg.py dump  Startup.xxx Startup.logical
    py -3 tools/ru/pkg.py build Startup.xxx Startup.logical Startup.new.xxx [from to]
    py -3 tools/ru/pkg.py check Startup.xxx
"""

from __future__ import annotations

import argparse
import struct

from lzo1x import compress as lzo_compress
from lzo1x import decompress as lzo_decompress_py

TAG = 0x9E2A83C1


def u32(b, o):
    return struct.unpack_from(">I", b, o)[0]


def lzo_decompress(src, usize=0):
    out = lzo_decompress_py(src, usize or None)
    if usize and len(out) != usize:
        raise RuntimeError("lzo size mismatch: %d != %d" % (len(out), usize))
    return out


class Pkg:
    def __init__(self, path):
        self.path = path
        with open(path, "rb") as handle:
            self.data = handle.read()
        self._parse_summary()
        self._parse_chunks()

    def _parse_summary(self):
        data = self.data
        if u32(data, 0) != TAG:
            raise ValueError("not a UE3 package: %s" % self.path)
        o = 0x10
        group_len = u32(data, o)
        o += 4 + group_len
        self.package_flags = u32(data, o)
        self.name_count = u32(data, o + 4)
        self.name_offset = u32(data, o + 8)
        self.export_count = u32(data, o + 12)
        self.export_offset = u32(data, o + 16)
        self.import_count = u32(data, o + 20)
        self.import_offset = u32(data, o + 24)
        self.depends_offset = u32(data, o + 28)
        self.header_size = u32(data, 0x0C)
        o = o + 32 + 4 + 16
        gens = u32(data, o)
        o += 4 + gens * 12
        self.engine_version = u32(data, o)
        self.cooker_version = u32(data, o + 4)
        self.compression_flags = u32(data, o + 8)
        o += 12
        self.chunk_count = u32(data, o)
        o += 4
        self.chunk_table_off = o
        self.chunks = []
        for _ in range(self.chunk_count):
            self.chunks.append([u32(data, o + 4 * k) for k in range(4)])
            o += 16

    def _parse_chunks(self):
        self.chunk_blobs = []
        for uoff, usize, coff, csize in self.chunks:
            off = coff
            tag, block_size, sum_c, sum_u = struct.unpack_from(">IIII", self.data, off)
            if tag != TAG:
                raise ValueError("bad chunk tag at 0x%X" % off)
            off += 16
            blocks = []
            cc = uu = 0
            while cc < sum_c and uu < sum_u:
                c, u = struct.unpack_from(">II", self.data, off)
                off += 8
                blocks.append((c, u))
                cc += c
                uu += u
            self.chunk_blobs.append(dict(off=coff, block_size=block_size,
                                         sum_c=sum_c, sum_u=sum_u,
                                         blocks=blocks, hdr_end=off))

    @staticmethod
    def _decode_block(raw, u, c):
        if c == u:
            try:
                return lzo_decompress(raw, u)
            except Exception:
                return raw
        return lzo_decompress(raw, u)

    def decompress(self):
        image = bytearray(self.data[:self.chunks[0][0]])
        for i, (uoff, usize, coff, csize) in enumerate(self.chunks):
            blob = self.chunk_blobs[i]
            off = blob["hdr_end"]
            out = bytearray()
            for c, u in blob["blocks"]:
                raw = self.data[off:off + c]
                out += self._decode_block(raw, u, c)
                off += c
            if len(out) != usize:
                raise ValueError("chunk %d size mismatch" % i)
            if len(image) < uoff:
                image += b"\0" * (uoff - len(image))
            image += out
        return bytes(image)

    def decompress_chunk(self, i):
        uoff, usize, coff, csize = self.chunks[i]
        blob = self.chunk_blobs[i]
        off = blob["hdr_end"]
        out = bytearray()
        for c, u in blob["blocks"]:
            raw = self.data[off:off + c]
            out += self._decode_block(raw, u, c)
            off += c
        if len(out) != usize:
            raise ValueError("chunk %d size mismatch" % i)
        return bytes(out)

    def rebuild(self, image, edit_from=0, edit_to=0, partial=False):
        """Rebuild the file using `image` as logical content.

        Chunks overlapping [edit_from, edit_to) are recompressed; the rest are
        copied byte-for-byte from the original package. With partial only
        blocks whose content changed are recompressed (with verified LZO),
        while unchanged blocks and chunks keep their original bytes.
        """
        if len(image) != self.chunks[-1][0] + self.chunks[-1][1]:
            raise ValueError("logical image size mismatch")
        out = bytearray(self.data[:self.chunks[0][2]])
        for i, (uoff, usize, coff, csize) in enumerate(self.chunks):
            blob = self.chunk_blobs[i]
            if uoff >= edit_to or uoff + usize <= edit_from:
                blob_bytes = self.data[blob["off"]:blob["off"] + csize]
            else:
                payload = image[uoff:uoff + usize]
                orig_payload = self.decompress_chunk(i) if partial else None
                parts = []
                p = 0
                orig_off = blob["hdr_end"]
                for bi, (c, u) in enumerate(blob["blocks"]):
                    raw = bytes(payload[p:p + u])
                    keep_orig = False
                    if partial and raw == orig_payload[p:p + u]:
                        keep_orig = True
                        if c == u:
                            try:
                                lzo_decompress(
                                    self.data[orig_off:orig_off + c], u)
                            except Exception:
                                keep_orig = False
                    if keep_orig:
                        comp = self.data[orig_off:orig_off + c]
                    else:
                        comp = lzo_compress(raw)
                        extra = 0
                        while len(comp) == u and extra < 3:
                            extra += 1
                            comp = lzo_compress(raw, hash_bits=14 + extra)
                        if len(comp) == u:
                            raise RuntimeError(
                                "compressed block equals uncompressed size "
                                "chunk %d block %d" % (i, bi))
                        if lzo_decompress(comp, u) != raw:
                            raise RuntimeError("block verify failed chunk %d block %d"
                                               % (i, bi))
                    if partial:
                        orig_off += c
                    parts.append((len(comp), u, comp))
                    p += u
                sum_c = 0
                table = bytearray()
                for c, u, comp in parts:
                    table += struct.pack(">II", c, u)
                    sum_c += c
                header = struct.pack(">IIII", TAG, blob["block_size"], sum_c, usize)
                blob_bytes = header + bytes(table) + b"".join(c for _, _, c in parts)
            new_coff = len(out)
            self.chunks[i][2] = new_coff
            self.chunks[i][3] = len(blob_bytes)
            out += blob_bytes
        for i, chunk in enumerate(self.chunks):
            struct.pack_into(">IIII", out, self.chunk_table_off + 16 * i, *chunk)
        return bytes(out)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("dump", "build", "check"))
    parser.add_argument("input", help="package for dump/check, original package for build")
    parser.add_argument("output", nargs="?",
                        help="logical image for dump, output package for build")
    parser.add_argument("extra", nargs="?", help="edited logical image for build")
    parser.add_argument("span", nargs="*", type=lambda v: int(v, 0))
    args = parser.parse_args(argv)

    if args.command == "build":
        if not args.output or not args.extra:
            parser.error("build needs: reference.xxx edited.logical output.xxx [from to]")
        pkg = Pkg(args.input)
        with open(args.output, "rb") as handle:
            image = handle.read()
        lo, hi = (args.span + [0, len(image) + 1])[:2]
        data = pkg.rebuild(image, lo, hi)
        with open(args.extra, "wb") as handle:
            handle.write(data)
        if Pkg(args.extra).decompress() != image:
            raise SystemExit("rebuilt package does not round-trip")
        print("%s + %s -> %s (%d bytes), verified"
              % (args.input, args.output, args.extra, len(data)))
        return 0

    pkg = Pkg(args.input)
    if args.command == "dump":
        if not args.output:
            parser.error("dump needs an output path")
        image = pkg.decompress()
        with open(args.output, "wb") as handle:
            handle.write(image)
        print("%s -> %s (%d bytes)" % (args.input, args.output, len(image)))
    else:
        image = pkg.decompress()
        print("%s: %d bytes, %d chunks, logical %d bytes"
              % (args.input, len(pkg.data), pkg.chunk_count, len(image)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
