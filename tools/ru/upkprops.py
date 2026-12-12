"""Minimal UE3 tagged-property parser for cooked Xenon packages.

Works on the decompressed logical image. Locates subtitle arrays in
SoundNodeWaveEx exports (ArrayProperty of SubtitleCue structs).
"""

import struct


def be32(d, o):
    return struct.unpack_from(">I", d, o)[0]


def bei32(d, o):
    return struct.unpack_from(">i", d, o)[0]


class Names:
    def __init__(self, d, off, cnt):
        self.names = []
        o = off
        for _ in range(cnt):
            ln = be32(d, o)
            self.names.append(d[o + 4:o + 4 + ln - 1].decode("latin-1", "replace"))
            o += 4 + ln + 8

    def __getitem__(self, i):
        return self.names[i] if 0 <= i < len(self.names) else "?%d" % i

    def idx(self, name):
        try:
            return self.names.index(name)
        except ValueError:
            return -1


def parse_tags(d, o, names, end=None):
    tags = []
    while True:
        if end is not None and o + 8 > end:
            break
        ni = be32(d, o)
        nn = be32(d, o + 4)
        nm = names[ni]
        o += 8
        if nm == "None":
            tags.append(dict(name="None", name_num=nn, type=None, size=0,
                             arr=0, val_off=o, extra=None))
            break
        ti = be32(d, o)
        tn = be32(d, o + 4)
        typ = names[ti]
        o += 8
        size = bei32(d, o)
        o += 4
        arr = bei32(d, o)
        o += 4
        extra = None
        if typ == "StructProperty":
            extra = names[be32(d, o)]
            o += 8
        elif typ == "BoolProperty":
            extra = be32(d, o)
            o += 4
        tag = dict(name=nm, name_num=nn, type=typ, size=size, arr=arr,
                   val_off=o, extra=extra)
        tags.append(tag)
        o += size
        if nm == "None":
            break
        if end is not None and o > end:
            break
    return tags, o


def find_subtitle_arrays(d, names, exp_off, exp_size):
    out = []
    end = exp_off + exp_size
    sub_idx = names.idx("Subtitles")
    if sub_idx < 0:
        return out
    pat = struct.pack(">II", sub_idx, 0)
    start = exp_off
    while True:
        i = d.find(pat, start, end)
        if i < 0:
            break
        start = i + 4
        try:
            if d[i + 8:i + 12] == struct.pack(">I", names.idx("ArrayProperty")):
                tags, _ = parse_tags(d, i, names, end)
                t = tags[0]
                if t["name"] == "Subtitles" and t["type"] == "ArrayProperty":
                    out.append((t, parse_subtitle_value(d, t, names)))
        except Exception:
            pass
    return out


def parse_subtitle_value(d, tag, names):
    o = tag["val_off"]
    cnt = be32(d, o)
    o += 4
    cues = []
    for _ in range(cnt):
        tags, o = parse_tags(d, o, names)
        text = None
        time = None
        text_off = None
        length = None
        for t in tags:
            if t["name"] == "Text" and t["type"] == "StrProperty":
                length = be32(d, t["val_off"])
                text_off = t["val_off"] + 4
                text = d[text_off:text_off + length - 1]
            elif t["name"] == "Time" and t["type"] == "FloatProperty":
                time = struct.unpack_from(">f", d, t["val_off"])[0]
        if text is not None:
            cues.append(dict(text=text, text_off=text_off, length=length, time=time))
    return cues
