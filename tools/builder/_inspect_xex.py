import struct
import sys
from pathlib import Path

p = Path(sys.argv[1])
d = p.read_bytes()
be = lambda o: struct.unpack_from(">I", d, o)[0]

print("size", len(d), "magic", d[:4])
print("module_flags", hex(be(4)), "header_size", be(8), "security_offset", hex(be(0x10)), "count", be(0x14))
sec = be(0x10)
print("load_address", hex(be(sec + 0x110)), "image_size", hex(be(sec + 4)), "flags", hex(be(sec + 0x10C)))
for off in (0x3CD3F8, 0x50E0F4, 0x18E400E, 0x18E4030):
    print(hex(off), d[off:off+24].hex(), repr(d[off:off+24]))
idx = d.find(b"XBOX360 8,0,0,0")
print("platform string at", hex(idx) if idx >= 0 else None)
idx2 = d.find(b"WIN 8,0,0,0")
print("WIN string at", hex(idx2) if idx2 >= 0 else None)
# Walk optional headers
cnt = be(0x14)
for i in range(cnt):
    o = 0x18 + i * 8
    k, v = struct.unpack_from(">II", d, o)
    print("hdr", hex(k), hex(v))
    if k == 0x00010100:
        # file format info
        print("  format info", d[v:v+32].hex())
    if k == 0x00040006:
        print("  execution info", d[v:v+24].hex())
