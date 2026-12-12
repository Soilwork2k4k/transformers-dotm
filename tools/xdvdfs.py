"""Read Xbox 360 XDVDFS images (ISO or extracted folder).

Xbox 360 discs use an XDVDFS filesystem.  XGD2/XGD3 images additionally carry
a video partition, so the filesystem starts at 0xFD90000; the volume
descriptor lives at partition+0x10000 and the root directory sector follows it.

This module extracts files without external tools, which keeps the installer
self-contained.  All offsets are little-endian.

Usage:
    py -3 tools/xdvdfs.py list  DotMX360.iso
    py -3 tools/xdvdfs.py extract DotMX360.iso out_dir [path ...]
"""

from __future__ import annotations

import argparse
import os
import struct
import sys

SECTOR = 2048
MAGIC = b"MICROSOFT*XBOX*MEDIA"
XGD_PARTITION = 0xFD90000


class Xdvdfs:
    def __init__(self, path: str):
        self.path = path
        self._handle = open(path, "rb")
        self.partition = self._find_partition()
        self._handle.seek(self.partition + 0x10000)
        vd = self._handle.read(0x100)
        if vd[:20] != MAGIC:
            raise ValueError("not an XDVDFS image: %s" % path)
        self.root_sector, self.root_size = struct.unpack_from("<II", vd, 0x14)

    def _find_partition(self) -> int:
        self._handle.seek(0)
        if self._handle.read(4) == b"XSF\x1a":
            raise ValueError(
                "%s is an XSF container, not a raw Xbox 360 ISO; "
                "unpack it to a raw ISO first" % self.path)
        for base in (0x10000, XGD_PARTITION):
            self._handle.seek(base + 0x10000)
            if self._handle.read(20) == MAGIC:
                return base
        # fall back to a bounded scan of likely 256 KiB boundaries
        for base in range(0x10000, 0x20000000, 0x10000):
            self._handle.seek(base + 0x10000)
            if self._handle.read(20) == MAGIC:
                return base
        raise ValueError(
            "XDVDFS volume descriptor not found in %s; a raw Xbox 360 ISO is "
            "required (unpack GoD/XSF containers first)" % self.path)

    def _read(self, sector: int, size: int) -> bytes:
        self._handle.seek(self.partition + sector * SECTOR)
        return self._handle.read(size)

    def _entries(self, sector: int, size: int):
        data = self._read(sector, size)
        result = []
        seen = set()

        def walk(off: int):
            if off in seen or off + 14 > len(data):
                return
            seen.add(off)
            left, right, start, fsize, attr, nlen = struct.unpack_from(
                "<HHIIBB", data, off)
            name = data[off + 14:off + 14 + nlen].decode("latin-1")
            result.append(dict(name=name, sector=start, size=fsize,
                               is_dir=bool(attr & 0x10)))
            if left != 0xFFFF:
                walk(left * 4)
            if right != 0xFFFF:
                walk(right * 4)

        walk(0)
        return result

    def listdir(self, path: str = "/"):
        node = self._lookup(path)
        return self._entries(node["sector"], node["size"])

    def _lookup(self, path: str) -> dict:
        node = dict(name="/", sector=self.root_sector, size=self.root_size,
                    is_dir=True)
        parts = [p for p in path.replace("\\", "/").split("/") if p]
        for part in parts:
            entries = self._entries(node["sector"], node["size"])
            match = next((e for e in entries if e["name"].lower() == part.lower()),
                         None)
            if match is None:
                raise FileNotFoundError(path)
            node = match
        return node

    def read_file(self, path: str) -> bytes:
        node = self._lookup(path)
        if node["is_dir"]:
            raise IsADirectoryError(path)
        return self._read(node["sector"], node["size"])

    def extract(self, path: str, dst: str) -> None:
        node = self._lookup(path)
        if node["is_dir"]:
            os.makedirs(dst, exist_ok=True)
            for entry in self._entries(node["sector"], node["size"]):
                self.extract(path.rstrip("/") + "/" + entry["name"],
                             os.path.join(dst, entry["name"]))
            return
        os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
        remaining = node["size"]
        with open(dst, "wb") as out:
            sector = node["sector"]
            while remaining:
                chunk = self._read(sector, min(SECTOR, remaining))
                if not chunk:
                    raise EOFError(path)
                out.write(chunk)
                remaining -= len(chunk)
                sector += 1

    def extract_all(self, dst: str) -> int:
        count = 0
        stack = [("", self.root_sector, self.root_size)]
        while stack:
            prefix, sector, size = stack.pop()
            for entry in self._entries(sector, size):
                rel = prefix + entry["name"]
                target = os.path.join(dst, *rel.split("/"))
                if entry["is_dir"]:
                    os.makedirs(target, exist_ok=True)
                    stack.append((rel + "/", entry["sector"], entry["size"]))
                    continue
                os.makedirs(os.path.dirname(target) or ".", exist_ok=True)
                remaining = entry["size"]
                with open(target, "wb") as out:
                    sec = entry["sector"]
                    while remaining:
                        chunk = self._read(sec, min(SECTOR, remaining))
                        if not chunk:
                            raise EOFError(rel)
                        out.write(chunk)
                        remaining -= len(chunk)
                        sec += 1
                count += 1
        return count

    def close(self):
        self._handle.close()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("list", "extract", "tree"))
    parser.add_argument("image")
    parser.add_argument("output", nargs="?", help="output folder for extract")
    parser.add_argument("paths", nargs="*", help="paths inside the image")
    args = parser.parse_args(argv)

    img = Xdvdfs(args.image)
    try:
        if args.command == "list":
            for entry in img.listdir(args.output or "/"):
                kind = "DIR " if entry["is_dir"] else "FILE"
                print("%s %10d %s" % (kind, entry["size"], entry["name"]))
            return 0
        if args.command == "tree":
            stack = [("", img.root_sector, img.root_size)]
            while stack:
                prefix, sector, size = stack.pop()
                for entry in img._entries(sector, size):
                    print("%s %s" % ("D" if entry["is_dir"] else "F",
                                      prefix + entry["name"]))
                    if entry["is_dir"]:
                        stack.append((prefix + entry["name"] + "/",
                                      entry["sector"], entry["size"]))
            return 0
        if not args.output:
            parser.error("extract needs an output folder")
        if args.paths:
            for path in args.paths:
                target = os.path.join(args.output, *path.strip("/").split("/"))
                img.extract(path, target)
                print("%s -> %s" % (path, target))
        else:
            count = img.extract_all(args.output)
            print("%d file(s) -> %s" % (count, args.output))
        return 0
    finally:
        img.close()


if __name__ == "__main__":
    raise SystemExit(main())
