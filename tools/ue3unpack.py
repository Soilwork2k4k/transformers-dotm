"""Decompress UE3 Xenon (Transformers) packages into a plain logical image.

The on-disk file is: summary header (first chunk's UncompressedOffset bytes),
then an FCompressedChunk table, then LZO-compressed blocks. The logical image
is the standard UE3 package the game actually reads.
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "ru"))
from lzo1x import decompress as lzo_decompress  # noqa: E402

TAG = 0x9E2A83C1


def u32(b, o):
    return struct.unpack_from(">I", b, o)[0]


class Summary:
    def __init__(self, data):
        self.data = data
        assert u32(data, 0) == TAG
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
        o = o + 32 + 4 + 16  # unk38, guid
        gens = u32(data, o)
        o += 4 + gens * 12
        self.engine_version = u32(data, o)
        self.cooker_version = u32(data, o + 4)
        self.compression_flags = u32(data, o + 8)
        o += 12
        self.chunk_count = u32(data, o)
        o += 4
        self.chunks = []
        for _ in range(self.chunk_count):
            self.chunks.append(tuple(u32(data, o + 4 * k) for k in range(4)))
            o += 16
        self.summary_end = o
        self.unk60 = u32(data, o)
        o += 4


def decompress(path):
    data = open(path, "rb").read()
    s = Summary(data)
    if not s.chunks:
        return data
    image = bytearray(data[:s.chunks[0][0]])
    for uoff, usize, coff, csize in s.chunks:
        off = coff
        tag, block_size, sum_c, sum_u = struct.unpack_from(">IIII", data, off)
        assert tag == TAG, hex(tag)
        off += 16
        blocks = []
        cc = uu = 0
        while cc < sum_c and uu < sum_u:
            c, u = struct.unpack_from(">II", data, off)
            off += 8
            blocks.append((c, u))
            cc += c
            uu += u
        out = bytearray()
        for c, u in blocks:
            blob = data[off:off + c]
            out += blob if c == u else lzo_decompress(blob, u)
            off += c
        assert len(out) == usize, (len(out), usize)
        if len(image) < uoff:
            image += b"\0" * (uoff - len(image))
        image += out
    return bytes(image)


if __name__ == "__main__":
    for p in sys.argv[1:]:
        img = decompress(p)
        out = p + ".logical"
        open(out, "wb").write(img)
        print(f"{p}: {len(open(p, 'rb').read())} -> {len(img)} bytes -> {out}")
