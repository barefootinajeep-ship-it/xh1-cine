"""Film-strip format and frame-rate icons built from local 2.15 menu shapes.

The vector format has a 32-byte block header, command bytes, one to four
bytes of padding and pairs of float coordinates. All reads are from the
original application. Only two new glyphs and a private index are added.
"""
import struct
from mode_data import need, p32

TABLE = 0x369688
BLOCK = b'\x9a\x02\x00\x00'
COUNTS = {0: 0, 2: 2, 4: 2, 12: 6}
FORMAT, RATE = 0xff000bbc, 0xff000bbd


def contours(image, key):
    start = struct.unpack_from('<I', image, TABLE + key * 12 + 8)[0]
    need(image[start:start+4] == b'GVFF', 'glyph header')
    pos = start + 0x114
    need(image[pos:pos+4] == BLOCK, 'glyph block')
    commands, size = struct.unpack_from('<II', image, pos + 24)
    ops = image[pos+32:pos+32+commands]
    coords = pos + 32 + ((commands + 4) & ~3)
    need(size == sum(COUNTS[c] for c in ops) * 4, 'glyph point count')
    parts = []
    for op in ops:
        if op == 2:
            parts.append([])
        pts = struct.unpack_from('<%df' % COUNTS[op], image, coords)
        parts[-1].append((op, pts))
        coords += len(pts) * 4
    return image[start:pos+24], parts


def fit(paths, left, right, top, bottom):
    def axis(i, lo, hi):
        values = [v for path in paths for _, pts in path for v in pts[i::2]]
        first, last = round(min(values), 1), round(max(values), 1)
        scale = (hi - lo) / (last - first)
        return scale, lo - first * scale

    x, dx = axis(0, left, right)
    y, dy = axis(1, top, bottom)
    return [[(op, tuple(p*y+dy if i&1 else p*x+dx for i, p in enumerate(pts)))
             for op, pts in path] for path in paths]


def encode(head, paths):
    ops = bytes(c for shape in paths for c, _ in shape)
    coords = [v for shape in paths for _, pts in shape for v in pts]
    need(len(coords) == sum(COUNTS[c] for c in ops), 'vector geometry')
    need(len(ops) < 1024 and len(coords) < 2048, 'vector dimensions')
    sizes = struct.pack('<II', len(ops), len(coords) * 4)
    floats = struct.pack('<%df' % len(coords), *coords)
    return head + sizes + ops + bytes(4 - len(ops) % 4) + floats


def draw(image):
    frame, a = contours(image, 0x830)
    rate, b = contours(image, 0x83a)
    _, c = contours(image, 0x83c)
    _, d = contours(image, 0x842)
    # Fit the 4K film-strip, then 2, decimal point, 3, 9, colon, 1.
    row = fit(a[7:19], 0.8, 26.2, -29.5, -2.5)
    row += fit([c[7]], 28.2, 35.2, -26.4, -5.9)
    row += fit([c[4]], 36.2, 38.4, -26.4, -23.2)
    row += fit([d[3]], 39.6, 46.6, -26.4, -5.9)
    row += fit(a[:2], 47.6, 54.9, -26.4, -5.9)
    row += fit(a[2:4], 56.4, 59.0, -22.6, -10.2)
    row += fit([a[6]], 61.0, 64.8, -26.4, -5.9)
    fps = b[:2] + b[3:5] + fit(a[4:6], 15.6, 25.1, -27.0, -5.0)
    return encode(frame, row), encode(rate, fps)


def changes(image):
    row, fps = draw(image)
    a, b = 0x1ceb260, 0x1cd0880
    need(a + len(row) <= 0x1cec000 and b + len(fps) <= 0x1cd1000, 'icon storage')
    table = 0x10ec990
    index = image[0x5b5e98:0x5b5ea4] + b''.join(
        struct.pack('<HHII', 66, 32, 1, addr) for addr in (a, b))
    edits = [(addr, bytes(len(v)), v) for addr, v in ((a, row), (b, fps), (table, index))]
    limits = (0x265823c, 0x2659e40, 0x265a164, 0x265a410, 0x265abe8, 0x29fb0e4,
              0x29fb19c, 0x29ffdc8, 0x2a0001c, 0x2a00078, 0x2a000d4,
              0x2a00130, 0x2a00284, 0x2a0037c)
    for addr in limits:
        limit, check = struct.unpack_from('<II', image, addr)
        need(limit & 0xffff0fff == 0xe3000bbb and check in (0xe1520003, 0xe1530002),
             'glyph limit')
        edits.append((addr, b'\xbb', b'\xbd'))

    def address(n):
        def half(x, op):
            return p32(op | ((x & 0xf000) << 4) | (x & 4095))
        return half(n, 0x83002000) + half(n >> 16, 0x83402000)

    for addr in (0x2a00038, 0x2a00094, 0x2a000f0, 0x2a0014c):
        edits.append((addr, address(0x5b5e98), address(table)))
    return edits
