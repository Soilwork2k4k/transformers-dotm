import struct, sys, os

def png_dims(b):
    if len(b) > 24 and b[:8] == b'\x89PNG\r\n\x1a\n':
        w, h = struct.unpack('>II', b[16:24])
        return w, h
    return None

def jpeg_dims(b):
    i = 2
    while i + 9 < len(b):
        if b[i] != 0xFF:
            i += 1
            continue
        m = b[i+1]
        if m in (0xC0, 0xC1, 0xC2):
            h, w = struct.unpack('>HH', b[i+5:i+9])
            return w, h
        if m in (0xD8, 0xD9) or 0xD0 <= m <= 0xD7:
            i += 2
            continue
        ln = struct.unpack('>H', b[i+2:i+4])[0]
        i += 2 + ln
    return None

def scan(path, start=0, outdir='extracted'):
    data = open(path, 'rb').read()
    os.makedirs(outdir, exist_ok=True)
    found = []
    i = start
    while True:
        i = data.find(b'\x89PNG\r\n\x1a\n', i)
        if i < 0:
            break
        end = data.find(b'IEND', i)
        if end < 0:
            break
        end += 8
        blob = data[i:end]
        dims = png_dims(blob)
        found.append((i, 'png', dims, blob))
        i = end
    i = start
    while True:
        i = data.find(b'\xff\xd8\xff', i)
        if i < 0:
            break
        end = data.find(b'\xff\xd9', i)
        if end < 0:
            break
        end += 2
        blob = data[i:end]
        dims = jpeg_dims(blob)
        if dims and 16 <= dims[0] <= 2048:
            found.append((i, 'jpg', dims, blob))
        i = end
    for n, (off, ext, dims, blob) in enumerate(found):
        fn = os.path.join(outdir, f'{os.path.basename(path)}_{off:08x}.{ext}')
        open(fn, 'wb').write(blob)
        print(f'{fn}  offset={off} dims={dims} size={len(blob)}')

if __name__ == '__main__':
    scan(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 0,
         sys.argv[3] if len(sys.argv) > 3 else 'extracted')
