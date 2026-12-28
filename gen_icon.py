"""Generate a 256x256 PNG-in-ICO app icon (dark rounded square + white </> glyph)."""
import math, struct, zlib, sys

N = 256
RADIUS = 52
BG = (24, 23, 23)      # GitHub near-black
FG = (255, 255, 255)

SEGMENTS = [
    ((90, 96), (58, 128)), ((58, 128), (90, 160)),
    ((146, 80), (118, 176)),
    ((166, 96), (198, 128)), ((198, 128), (166, 160)),
]
THICK = 13.0


def dist_seg(px, py, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    t = ((px - ax) * dx + (py - ay) * dy) / float(dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    cx, cy = ax + t * dx, ay + t * dy
    return math.hypot(px - cx, py - cy)


def inside_round_rect(x, y, n, r):
    if x < 0 or y < 0 or x > n or y > n:
        return False
    cx = min(max(x, r), n - r)
    cy = min(max(y, r), n - r)
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


rows = bytearray()
for y in range(N):
    rows.append(0)
    for x in range(N):
        px, py = x + 0.5, y + 0.5
        if not inside_round_rect(px, py, N, RADIUS):
            rows += bytes((0, 0, 0, 0))
            continue
        d = min(dist_seg(px, py, a, b) for a, b in SEGMENTS)
        if d <= THICK:
            rows += bytes((FG[0], FG[1], FG[2], 255))
        else:
            rows += bytes((BG[0], BG[1], BG[2], 255))


def chunk(tag, data):
    c = struct.pack(">I", len(data)) + tag + data
    return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


ihdr = struct.pack(">IIBBBBB", N, N, 8, 6, 0, 0, 0)
png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(rows), 9)) + chunk(b"IEND", b"")

ico = struct.pack("<HHH", 0, 1, 1)
ico += struct.pack("<BBBBHHII", 0, 0, 0, 0, 1, 32, len(png), 22)
ico += png

out = sys.argv[1] if len(sys.argv) > 1 else "app.ico"
with open(out, "wb") as f:
    f.write(ico)
print("wrote", out, len(ico), "bytes")
