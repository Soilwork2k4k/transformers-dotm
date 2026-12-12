"""Self-contained LZO1X compressor and decompressor.

Used to repack UE3 Xenon packages after editing their logical image. The
token format was verified against minilzo 2.10 in both directions, so no
external `lzomain` binary is required.
"""

M2_MAX = 0x0800
M3_MAX = 0x4000
M4_MAX = 0xBFFF


def _lit_ext(out, value):
    assert value >= 1
    while value > 255:
        out.append(0)
        value -= 255
    out.append(value)


def compress(data, hash_bits=14):
    n = len(data)
    out = bytearray()
    if n == 0:
        out += b'\x11\x00\x00'
        return bytes(out)

    hs = 1 << hash_bits
    head = [-1] * hs
    prev = [-1] * n

    def hh(i):
        return ((data[i] * 0x9E37 + data[i + 1] * 0x79B1 + data[i + 2] * 0x2C1B) >> 3) & (hs - 1)

    lit_start = 0
    pos = 0
    pending_initial = True
    last_match_lit_off = -1

    def flush_literals(start, length, initial):
        nonlocal out
        if length == 0:
            return
        if initial:
            if length <= 238:
                out.append(17 + length)
            else:
                out.append(0)
                _lit_ext(out, length - 18)
            out += data[start:start + length]
        else:
            if 4 <= length <= 18:
                out.append(length - 3)
                out += data[start:start + length]
            else:
                out.append(0)
                _lit_ext(out, length - 18)
                out += data[start:start + length]

    while pos + 2 < n:
        hv = hh(pos)
        cand = head[hv]
        prev[pos] = cand
        head[hv] = pos
        best_len = 0
        best_dist = 0
        tries = 0
        while cand >= 0 and tries < 24:
            d = pos - cand
            if d > M4_MAX:
                break
            maxl = min(n - pos, 65535)
            l = 0
            while l < maxl and data[cand + l] == data[pos + l]:
                l += 1
            if l > best_len:
                best_len = l
                best_dist = d
                if l >= 512:
                    break
            cand = prev[cand]
            tries += 1

        if best_len >= 3:
            litlen = pos - lit_start
            if litlen > 0:
                if last_match_lit_off >= 0 and litlen <= 3:
                    out[last_match_lit_off] |= litlen
                    out += data[lit_start:pos]
                else:
                    flush_literals(lit_start, litlen, pending_initial)
            pending_initial = False

            d = best_dist
            l = best_len
            last_match_lit_off = -1
            if d <= M2_MAX and l <= 8:
                tok_off = len(out)
                out.append(((l - 1) << 5) | (((d - 1) & 7) << 2))
                out.append((d - 1) >> 3)
                last_match_lit_off = tok_off
            elif d <= M3_MAX:
                if l <= 33:
                    out.append(32 | (l - 2))
                else:
                    out.append(32)
                    _lit_ext(out, l - 33)
                b0_off = len(out)
                out.append(((d - 1) & 63) << 2)
                out.append((d - 1) >> 6)
                last_match_lit_off = b0_off
            else:
                base = d - M3_MAX
                bit = 8 if base >= 0x4000 else 0
                low = base - 0x4000 if bit else base
                if l <= 9:
                    out.append(16 | bit | (l - 2))
                else:
                    out.append(16 | bit)
                    _lit_ext(out, l - 9)
                b0_off = len(out)
                out.append((low & 63) << 2)
                out.append(low >> 6)
                last_match_lit_off = b0_off
            pos += l
            lit_start = pos
            continue
        pos += 1

    litlen = n - lit_start
    if litlen:
        if last_match_lit_off >= 0 and litlen <= 3:
            out[last_match_lit_off] |= litlen
            out += data[lit_start:n]
        else:
            flush_literals(lit_start, litlen, pending_initial)
    out += b'\x11\x00\x00'
    return bytes(out)


def decompress(src, usize=None):
    """Decompress one LZO1X stream (as produced by lzo1x_1_compress).

    `usize` is the expected output size; when given, truncation and
    overruns are reported as errors.
    """
    n = len(src)
    if n < 3:
        raise ValueError("lzo: stream too short")
    out = bytearray()
    ip = 0

    def need_ip(k):
        if ip + k > n:
            raise ValueError("lzo: input overrun")

    def need_op(k):
        if usize is not None and len(out) + k > usize:
            raise ValueError("lzo: output overrun")

    def copy_lit(count):
        nonlocal ip
        need_ip(count)
        out.extend(src[ip:ip + count])
        ip += count

    def copy_match(pos, count):
        if pos < 0 or pos >= len(out):
            raise ValueError("lzo: bad match offset %d at out=%d ip=%d t=%d"
                             % (pos, len(out), ip, t))
        for _ in range(count):
            out.append(out[pos])
            pos += 1

    state = "outer"
    t = 0
    if src[0] > 17:
        t = src[0] - 17
        ip = 1
        if t < 4:
            need_op(t)
            copy_lit(t)
            need_ip(1)
            t = src[ip]
            ip += 1
            state = "match"
        else:
            need_op(t)
            copy_lit(t)
            state = "first"

    while True:
        if state == "outer":
            need_ip(1)
            t = src[ip]
            ip += 1
            if t >= 16:
                state = "match"
                continue
            if t == 0:
                while True:
                    need_ip(1)
                    if src[ip] != 0:
                        break
                    t += 255
                    ip += 1
                need_ip(1)
                t += 15 + src[ip]
                ip += 1
            need_op(t + 3)
            copy_lit(t + 3)
            state = "first"
            continue

        if state == "first":
            need_ip(1)
            t = src[ip]
            ip += 1
            if t >= 16:
                state = "match"
                continue
            need_ip(1)
            pos = len(out) - 0x0801 - (t >> 2) - (src[ip] << 2)
            ip += 1
            need_op(3)
            copy_match(pos, 3)
            state = "match_done"
            continue

        if state == "match":
            if t >= 64:
                need_ip(1)
                pos = len(out) - 1 - ((t >> 2) & 7) - (src[ip] << 3)
                ip += 1
                t = (t >> 5) - 1
            elif t >= 32:
                t &= 31
                if t == 0:
                    while True:
                        need_ip(1)
                        if src[ip] != 0:
                            break
                        t += 255
                        ip += 1
                    need_ip(1)
                    t += 31 + src[ip]
                    ip += 1
                need_ip(2)
                pos = len(out) - 1 - (src[ip] >> 2) - (src[ip + 1] << 6)
                ip += 2
            elif t >= 16:
                high = (t & 8) << 11
                t &= 7
                if t == 0:
                    while True:
                        need_ip(1)
                        if src[ip] != 0:
                            break
                        t += 255
                        ip += 1
                    need_ip(1)
                    t += 7 + src[ip]
                    ip += 1
                need_ip(2)
                pos = len(out) - high - (src[ip] >> 2) - (src[ip + 1] << 6)
                ip += 2
                if pos == len(out):
                    break
                pos -= 0x4000
            else:
                need_ip(1)
                pos = len(out) - 1 - (t >> 2) - (src[ip] << 2)
                ip += 1
                need_op(2)
                copy_match(pos, 2)
                state = "match_done"
                continue
            need_op(t + 2)
            copy_match(pos, t + 2)
            state = "match_done"
            continue

        if state == "match_done":
            t = src[ip - 2] & 3
            if t == 0:
                state = "outer"
                continue
            need_op(t)
            copy_lit(t)
            need_ip(1)
            t = src[ip]
            ip += 1
            state = "match"
            continue

    if ip != n:
        raise ValueError("lzo: %d trailing bytes" % (n - ip))
    if usize is not None and len(out) != usize:
        raise ValueError("lzo: size mismatch %d != %d" % (len(out), usize))
    return bytes(out)
