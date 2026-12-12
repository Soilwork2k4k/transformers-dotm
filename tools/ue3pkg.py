"""Minimal reader for High Moon / UE3 Xenon (big-endian) .xxx packages."""
import struct
import sys

U32 = ">I"
I32 = ">i"


class Package:
    def __init__(self, path):
        self.path = path
        self.data = open(path, "rb").read()
        d = self.data
        if struct.unpack_from(U32, d, 0)[0] != 0x9E2A83C1:
            raise ValueError("bad magic")
        self.version = struct.unpack_from(U32, d, 4)[0]
        self.header_size = struct.unpack_from(U32, d, 0x0C)[0]
        group_len = struct.unpack_from(U32, d, 0x10)[0]
        o = 0x14 + group_len
        # 4 unknown constant bytes, then the standard summary fields
        self.name_count, self.name_offset = struct.unpack_from(U32, d, o + 4)[0], struct.unpack_from(U32, d, o + 8)[0]
        self.export_count, self.export_offset = struct.unpack_from(U32, d, o + 12)[0], struct.unpack_from(U32, d, o + 16)[0]
        self.import_count, self.import_offset = struct.unpack_from(U32, d, o + 20)[0], struct.unpack_from(U32, d, o + 24)[0]
        self.names = self._names()
        self.imports = self._imports()
        self.exports = self._exports()

    def _names(self):
        d, o, out = self.data, self.name_offset, []
        for _ in range(self.name_count):
            ln = struct.unpack_from(U32, d, o)[0]
            out.append(d[o + 4:o + 4 + ln - 1].decode("latin1"))
            o += 4 + ln + 8
        return out

    def name(self, i):
        return self.names[i] if 0 <= i < len(self.names) else f"?{i}"

    def _imports(self):
        d, o, out = self.data, self.import_offset, []
        for _ in range(self.import_count):
            cp, cn = struct.unpack_from(U32, d, o)[0], struct.unpack_from(U32, d, o + 8)[0]
            outer = struct.unpack_from(I32, d, o + 16)[0]
            on = struct.unpack_from(U32, d, o + 20)[0]
            out.append(dict(class_package=self.name(cp), class_name=self.name(cn),
                            outer=outer, object_name=self.name(on), offset=o))
            o += 28
        return out

    def _exports(self):
        d, o, out = self.data, self.export_offset, []
        for _ in range(self.export_count):
            e = dict(
                class_index=struct.unpack_from(I32, d, o)[0],
                super_index=struct.unpack_from(I32, d, o + 4)[0],
                outer_index=struct.unpack_from(I32, d, o + 8)[0],
                name_index=struct.unpack_from(U32, d, o + 12)[0],
                name_number=struct.unpack_from(U32, d, o + 16)[0],
                archetype=struct.unpack_from(U32, d, o + 20)[0],
                flags=struct.unpack_from(U32, d, o + 24)[0],
                serial_size=struct.unpack_from(U32, d, o + 32)[0],
                serial_offset=struct.unpack_from(U32, d, o + 36)[0],
                index=len(out), offset=o)
            e["name"] = self.name(e["name_index"])
            out.append(e)
            o += 45
        return out

    def serial(self, e):
        return self.data[e["serial_offset"]:e["serial_offset"] + e["serial_size"]]


def read_fname(pkg, buf, o):
    idx = struct.unpack_from(U32, buf, o)[0]
    num = struct.unpack_from(U32, buf, o + 4)[0]
    return pkg.name(idx), num


def walk_props(pkg, buf, o):
    """Yield (name, type, size, array_index, value_offset) for a tagged stream."""
    while True:
        name, _ = read_fname(pkg, buf, o)
        if name == "None":
            return
        ptype, _ = read_fname(pkg, buf, o + 8)
        size = struct.unpack_from(U32, buf, o + 16)[0]
        aidx = struct.unpack_from(U32, buf, o + 20)[0]
        yield name, ptype, size, aidx, o + 24
        if ptype == "StructProperty":
            # struct name is an extra FName after the header
            yield from ()
            o = o + 24 + size
        else:
            o = o + 24 + size


def dump(path):
    p = Package(path)
    print(path)
    print(f"  version={p.version:#x} header={p.header_size:#x} names={p.name_count} "
          f"imports={p.import_count} exports={p.export_count}")
    print("  names:", p.names)
    for i in p.imports:
        print(f"  import {i['object_name']!r} class={i['class_package']}.{i['class_name']} outer={i['outer']}")
    for e in p.exports:
        print(f"  export {e['index']} {e['name']!r}#{e['name_number']} class={e['class_index']} "
              f"outer={e['outer_index']} size={e['serial_size']} off={e['serial_offset']:#x}")
    return p


if __name__ == "__main__":
    for f in sys.argv[1:]:
        dump(f)
