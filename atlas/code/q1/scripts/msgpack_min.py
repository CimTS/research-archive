"""Minimal pure-Python MessagePack decoder (read-only; stdlib only), for the pinned hipBLASLt/rocBLAS solution tables."""
import struct
def unpack(b):
    v, i = _u(b, 0)
    return v
def _u(b, i):
    t = b[i]; i += 1
    if t <= 0x7f: return t, i
    if 0x80 <= t <= 0x8f: return _map(b, i, t & 0x0f)
    if 0x90 <= t <= 0x9f: return _arr(b, i, t & 0x0f)
    if 0xa0 <= t <= 0xbf: n = t & 0x1f; return b[i:i+n].decode("utf-8", "replace"), i + n
    if t >= 0xe0: return t - 0x100, i
    if t == 0xc0: return None, i
    if t == 0xc2: return False, i
    if t == 0xc3: return True, i
    if t in (0xc4, 0xc5, 0xc6): n, i = _len(b, i, {0xc4: 1, 0xc5: 2, 0xc6: 4}[t]); return bytes(b[i:i+n]), i + n
    if t == 0xca: return struct.unpack(">f", b[i:i+4])[0], i + 4
    if t == 0xcb: return struct.unpack(">d", b[i:i+8])[0], i + 8
    if t in (0xcc, 0xcd, 0xce, 0xcf): s = {0xcc: 1, 0xcd: 2, 0xce: 4, 0xcf: 8}[t]; return int.from_bytes(b[i:i+s], "big"), i + s
    if t in (0xd0, 0xd1, 0xd2, 0xd3): s = {0xd0: 1, 0xd1: 2, 0xd2: 4, 0xd3: 8}[t]; return int.from_bytes(b[i:i+s], "big", signed=True), i + s
    if t in (0xd9, 0xda, 0xdb): n, i = _len(b, i, {0xd9: 1, 0xda: 2, 0xdb: 4}[t]); return b[i:i+n].decode("utf-8", "replace"), i + n
    if t in (0xdc, 0xdd): n, i = _len(b, i, {0xdc: 2, 0xdd: 4}[t]); return _arr(b, i, n)
    if t in (0xde, 0xdf): n, i = _len(b, i, {0xde: 2, 0xdf: 4}[t]); return _map(b, i, n)
    raise ValueError(f"unsupported msgpack type 0x{t:02x} at {i-1}")
def _len(b, i, s): return int.from_bytes(b[i:i+s], "big"), i + s
def _arr(b, i, n):
    out = []
    for _ in range(n): v, i = _u(b, i); out.append(v)
    return out, i
def _map(b, i, n):
    out = {}
    for _ in range(n):
        k, i = _u(b, i); v, i = _u(b, i)
        out[k if not isinstance(k, (list, dict)) else str(k)] = v
    return out, i
