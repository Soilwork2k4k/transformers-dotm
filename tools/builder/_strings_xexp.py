import re
import sys
from pathlib import Path

for path in sys.argv[1:]:
    data = Path(path).read_bytes()
    print(f"== {path} ==")
    for enc, pat in (("ascii", b"xexp"), ("utf16", "xexp".encode("utf-16le"))):
        for m in re.finditer(re.escape(pat), data, re.I):
            s = max(0, m.start() - 200)
            e = min(len(data), m.end() + 240)
            chunk = data[s:e]
            out = [x.group().decode("ascii", "replace") for x in re.finditer(rb"[ -~]{4,}", chunk)]
            print(enc, hex(m.start()), " | ".join(out))
