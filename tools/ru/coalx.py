#!/usr/bin/env python3
"""Decrypt/encrypt Transformers: Dark of the Moon Coalesced files.

The game stores Coalesced.ini, Coalesced.int and Coalesced.RUS as a
big-endian block list: a u32 block count, then for each block a u32 size
followed by size bytes of XOR-obfuscated data and a NUL terminator. A size
of 0 means an empty block. The decrypted payload starts with "..BE" and uses
"ENDBLOCK" between the original text files.

Usage:
    py -3 tools/ru/coalx.py decrypt Coalesced.int Coalesced.int.txt
    py -3 tools/ru/coalx.py encrypt Coalesced.int.txt Coalesced.RUS
    py -3 tools/ru/coalx.py roundtrip Coalesced.int

"decrypt" writes the logical text (usually cp1251 for RU, cp1252 for the
original files). "encrypt" expects that logical text and writes the on-disk
format. Always keep a backup of the original file.
"""

from __future__ import annotations

import argparse
import struct
import sys

KEY = b"as;dwepo2345098]qw]{}p2039458pseasdfzcvvp;aseiurwefsdcfszdcvn"


def decrypt_bytes(raw: bytes) -> bytes:
    count = struct.unpack_from(">i", raw, 0)[0]
    if count <= 0:
        raise ValueError("bad block count %d" % count)
    off = 4
    total = 0
    blocks = []
    for _ in range(count):
        size = struct.unpack_from(">i", raw, off)[0]
        off += 4
        if size == 0:
            blocks.append(b"EMPTYBLOCK")
            continue
        if size < 1 or off + size > len(raw):
            raise ValueError("truncated block at 0x%X" % off)
        blob = raw[off:off + size]
        off += size
        body = bytearray(size - 1)
        for i in range(size - 1):
            body[i] = blob[i] ^ KEY[total % len(KEY)]
            total += 1
        if blob[size - 1] != 0:
            raise ValueError("block at 0x%X has no NUL terminator" % off)
        blocks.append(bytes(body))
    if off != len(raw):
        raise ValueError("trailing data after last block")
    return b"..BE" + b"ENDBLOCK".join(blocks)


def encrypt_bytes(text: bytes) -> bytes:
    if not text.startswith(b"..") or text[2:4] not in (b"BE", b"LE"):
        raise ValueError('logical text must start with "..BE"')
    blocks = text[4:].split(b"ENDBLOCK")
    if not blocks or blocks[-1] == b"":
        raise ValueError("empty trailing block")
    out = bytearray(struct.pack(">i", len(blocks)))
    total = 0
    for block in blocks:
        if block == b"EMPTYBLOCK":
            out += struct.pack(">i", 0)
            continue
        out += struct.pack(">i", len(block) + 1)
        for byte in block:
            out.append(byte ^ KEY[total % len(KEY)])
            total += 1
        out.append(0)
    return bytes(out)


def read(path: str) -> bytes:
    with open(path, "rb") as handle:
        return handle.read()


def write(path: str, data: bytes) -> None:
    with open(path, "wb") as handle:
        handle.write(data)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("decrypt", "encrypt", "roundtrip"))
    parser.add_argument("input")
    parser.add_argument("output", nargs="?")
    args = parser.parse_args(argv)

    data = read(args.input)
    try:
        if args.command == "decrypt":
            if not args.output:
                parser.error("decrypt needs an output path")
            write(args.output, decrypt_bytes(data))
            print("%s -> %s (%d bytes)" % (args.input, args.output,
                                           len(read(args.output))))
        elif args.command == "encrypt":
            if not args.output:
                parser.error("encrypt needs an output path")
            write(args.output, encrypt_bytes(data))
            print("%s -> %s (%d bytes)" % (args.input, args.output,
                                           len(read(args.output))))
        else:
            text = decrypt_bytes(data)
            again = encrypt_bytes(text)
            print("roundtrip identical:", again == data,
                  "size", len(data), "logical", len(text))
            if again != data:
                return 1
    except ValueError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
