#!/usr/bin/env python3
"""
Cutest Dog Picture Showdown -- make.fun bounty entry.

A pure-stdlib program that procedurally draws an adorable golden
retriever puppy portrait and writes it to /output/entry.png.

No network, no external files, no Pillow: the PNG encoder is written
by hand (signature + IHDR + IDAT/zlib + IEND, CRC32), and the picture
is rasterised by a small shape engine (vertical gradients, filled
rotated ellipses, soft alpha circles, bezier mouth) rendered at 2x
supersampling and downsampled for smooth edges.

Deterministic: fixed seed, fixed palette, fixed geometry -- two runs
produce byte-identical output.

Run:  python3 main.py
"""

import binascii
import math
import os
import random
import struct
import zlib

# ---------------------------------------------------------------- canvas
W, H = 768, 768          # final image size (gate: <= 1024 x 1024)
SS = 2                   # supersampling factor for smooth edges
SW, SH = W * SS, H * SS  # working buffer size
OUT = "/output/entry.png"
SEED = 20261201

# ---------------------------------------------------------------- palette
PEACH_TOP = (255, 214, 178)     # warm pastel background, top
CREAM_BOT = (255, 246, 232)     # warm pastel background, bottom
GLOW = (255, 236, 205)          # soft halo behind the puppy
FUR_DARK = (176, 118, 58)       # outline / shadow fur
FUR = (246, 200, 126)           # golden head fur
FUR_LIGHT = (251, 227, 176)     # light face + chest fur
EAR = (185, 122, 62)            # floppy ears
EAR_INNER = (143, 90, 40)       # ear inner shading
EYE = (43, 26, 18)              # big dark eyes
NOSE = (31, 20, 16)             # black nose
MOUTH = (90, 52, 32)            # mouth line
TONGUE = (242, 139, 139)        # happy tongue
TONGUE_LINE = (214, 96, 96)
BLUSH = (245, 163, 163)         # soft pink cheeks
BANDANA = (228, 87, 46)         # red bandana
BANDANA_DOT = (255, 246, 232)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)

rng = random.Random(SEED)

# ---------------------------------------------------------------- buffer
# Working buffer: list of bytearray rows, 3 bytes per pixel (RGB).
buf = [bytearray(SW * 3) for _ in range(SH)]


def _put(px, py, color):
    """Set one working-buffer pixel (no bounds check needed by callers)."""
    i = px * 3
    row = buf[py]
    row[i] = color[0]
    row[i + 1] = color[1]
    row[i + 2] = color[2]


def _blend(px, py, color, alpha):
    """Alpha-blend one pixel over the buffer (alpha 0.0..1.0)."""
    if alpha <= 0.0:
        return
    if alpha >= 1.0:
        _put(px, py, color)
        return
    i = px * 3
    row = buf[py]
    row[i] = int(color[0] * alpha + row[i] * (1.0 - alpha) + 0.5)
    row[i + 1] = int(color[1] * alpha + row[i + 1] * (1.0 - alpha) + 0.5)
    row[i + 2] = int(color[2] * alpha + row[i + 2] * (1.0 - alpha) + 0.5)


def fill_span(y, x0, x1, color):
    """Opaque horizontal span on working-buffer row y (clipped)."""
    if y < 0 or y >= SH:
        return
    x0 = max(0, int(x0))
    x1 = min(SW, int(x1) + 1)
    if x1 <= x0:
        return
    row = buf[y]
    row[x0 * 3:x1 * 3] = bytes(color) * (x1 - x0)


def blend_span(y, x0, x1, color, alpha):
    """Alpha-blended horizontal span (used for soft shapes)."""
    if y < 0 or y >= SH or alpha <= 0.0:
        return
    x0 = max(0, int(x0))
    x1 = min(SW, int(x1) + 1)
    if x1 <= x0:
        return
    if alpha >= 1.0:
        fill_span(y, x0, x1, color)
        return
    row = buf[y]
    inv = 1.0 - alpha
    for x in range(x0, x1):
        i = x * 3
        row[i] = int(color[0] * alpha + row[i] * inv + 0.5)
        row[i + 1] = int(color[1] * alpha + row[i + 1] * inv + 0.5)
        row[i + 2] = int(color[2] * alpha + row[i + 2] * inv + 0.5)


def fill_ellipse(cx, cy, rx, ry, color, angle_deg=0.0, alpha=1.0):
    """Filled ellipse, optionally rotated, in final-image coordinates."""
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    th = math.radians(angle_deg)
    ca, sa = math.cos(th), math.sin(th)
    # Vertical extent of the rotated ellipse.
    ext_y = math.sqrt((rx * sa) ** 2 + (ry * ca) ** 2)
    ext_x = math.sqrt((rx * ca) ** 2 + (ry * sa) ** 2)
    a = (ca / rx) ** 2 + (sa / ry) ** 2
    y0 = max(0, int(cy - ext_y))
    y1 = min(SH - 1, int(cy + ext_y) + 1)
    for y in range(y0, y1 + 1):
        dy = y - cy
        b = 2.0 * ca * sa * dy * (1.0 / (rx * rx) - 1.0 / (ry * ry))
        c = (sa * dy / rx) ** 2 + (ca * dy / ry) ** 2 - 1.0
        disc = b * b - 4.0 * a * c
        if disc < 0.0:
            continue
        sq = math.sqrt(disc)
        t0 = (-b - sq) / (2.0 * a)
        t1 = (-b + sq) / (2.0 * a)
        x0 = cx + t0
        x1 = cx + t1
        if alpha >= 1.0:
            fill_span(y, x0, x1, color)
        else:
            blend_span(y, x0, x1, color, alpha)


def fill_circle(cx, cy, r, color, alpha=1.0):
    fill_ellipse(cx, cy, r, r, color, 0.0, alpha)


def soft_circle(cx, cy, r, color, alpha):
    """Circle whose alpha fades to zero at the rim (bokeh / glow)."""
    cx, cy, r = cx * SS, cy * SS, r * SS
    y0 = max(0, int(cy - r))
    y1 = min(SH - 1, int(cy + r) + 1)
    for y in range(y0, y1 + 1):
        dy = y - cy
        half = math.sqrt(max(0.0, r * r - dy * dy))
        x0 = int(cx - half)
        x1 = int(cx + half)
        row = buf[y]
        for x in range(max(0, x0), min(SW - 1, x1) + 1):
            dx = x - cx
            d = math.sqrt(dx * dx + dy * dy) / r
            a = alpha * (1.0 - d * d)
            if a <= 0.0:
                continue
            i = x * 3
            inv = 1.0 - a
            row[i] = int(color[0] * a + row[i] * inv + 0.5)
            row[i + 1] = int(color[1] * a + row[i + 1] * inv + 0.5)
            row[i + 2] = int(color[2] * a + row[i + 2] * inv + 0.5)


def vgrad(top, bottom):
    """Vertical gradient over the whole canvas."""
    for y in range(SH):
        t = y / (SH - 1)
        c = tuple(int(top[i] * (1.0 - t) + bottom[i] * t + 0.5)
                  for i in range(3))
        buf[y][:] = bytes(c) * SW


def bezier_points(p0, p1, p2, steps):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1.0 - t
        x = mt * mt * p0[0] + 2 * mt * t * p1[0] + t * t * p2[0]
        y = mt * mt * p0[1] + 2 * mt * t * p1[1] + t * t * p2[1]
        pts.append((x, y))
    return pts


def draw_dots(points, r, color):
    for (x, y) in points:
        fill_circle(x, y, r, color)


# ---------------------------------------------------------------- scene
def draw_background():
    vgrad(PEACH_TOP, CREAM_BOT)
    # Warm halo behind the puppy so the portrait pops.
    soft_circle(384, 380, 330, GLOW, 0.55)
    # Pastel bokeh: soft out-of-focus dots, kept away from the face.
    bokeh = [
        (120, 130, 46, (255, 255, 255), 0.34),
        (660, 110, 58, (255, 214, 190), 0.30),
        (700, 330, 34, (255, 255, 255), 0.30),
        (70, 420, 40, (255, 226, 160), 0.32),
        (120, 640, 52, (255, 255, 255), 0.28),
        (660, 640, 44, (255, 200, 200), 0.30),
        (250, 90, 26, (255, 255, 255), 0.32),
        (520, 80, 30, (255, 226, 160), 0.30),
        (60, 210, 24, (255, 200, 200), 0.28),
        (715, 520, 28, (255, 255, 255), 0.26),
    ]
    for (x, y, r, c, a) in bokeh:
        soft_circle(x, y, r, c, a)
    # Tiny sparkles for a cheerful finish.
    for _ in range(26):
        x = rng.uniform(40, 728)
        y = rng.uniform(40, 728)
        if 200 < x < 568 and 170 < y < 600:
            continue  # keep the face clean
        r = rng.uniform(2.0, 4.5)
        soft_circle(x, y, r, WHITE, rng.uniform(0.35, 0.6))


def draw_puppy():
    # ---- chest / shoulders (bottom of frame, overlapping the chin)
    fill_ellipse(384, 840, 310, 230, FUR_LIGHT)

    # ---- floppy ears (behind the head)
    fill_ellipse(172, 400, 64, 148, EAR, angle_deg=16)
    fill_ellipse(596, 400, 64, 148, EAR, angle_deg=-16)
    fill_ellipse(180, 410, 40, 108, EAR_INNER, angle_deg=16)
    fill_ellipse(588, 410, 40, 108, EAR_INNER, angle_deg=-16)

    # ---- head: dark outline, golden fur, light face
    fill_circle(384, 380, 224, FUR_DARK)
    fill_circle(384, 380, 215, FUR)
    # soft side shading so the head reads round, not flat
    fill_ellipse(196, 400, 52, 150, (214, 158, 84), alpha=0.35)
    fill_ellipse(572, 400, 52, 150, (214, 158, 84), alpha=0.35)
    fill_ellipse(384, 402, 166, 176, FUR_LIGHT)

    # ---- forehead tuft: three soft puffs of lighter fur
    fill_circle(358, 188, 26, FUR_LIGHT)
    fill_circle(384, 176, 28, FUR_LIGHT)
    fill_circle(410, 188, 26, FUR_LIGHT)

    # ---- subtle fur speckles on the head (deterministic)
    for _ in range(320):
        ang = rng.uniform(0, 2 * math.pi)
        rad = rng.uniform(40, 208)
        x = 384 + rad * math.cos(ang)
        y = 380 + rad * math.sin(ang) * 0.95
        if 240 < x < 528 and 300 < y < 560:
            continue  # keep the face features crisp
        c = FUR_LIGHT if rng.random() < 0.5 else (238, 186, 108)
        fill_circle(x, y, rng.uniform(1.2, 2.6), c, alpha=0.35)

    # ---- blush cheeks (soft, under the eyes)
    fill_ellipse(252, 482, 44, 26, BLUSH, alpha=0.5)
    fill_ellipse(516, 482, 44, 26, BLUSH, alpha=0.5)

    # ---- muzzle: two slightly deeper cream puffs under the nose
    fill_ellipse(338, 512, 56, 40, (250, 222, 165))
    fill_ellipse(430, 512, 56, 40, (250, 222, 165))
    # soft chin shadow under the muzzle
    fill_ellipse(384, 566, 52, 14, (232, 184, 120), alpha=0.4)

    # ---- big glossy eyes
    for ex in (308, 460):
        fill_circle(ex, 372, 37, EYE)
        # catchlight: large sparkle upper-left + tiny dot lower-right
        fill_circle(ex - 12, 358, 12, WHITE)
        fill_circle(ex + 11, 384, 5, WHITE)
    # happy eye arcs: thin light brows above the eyes
    fill_ellipse(308, 322, 34, 10, FUR_LIGHT, angle_deg=-8)
    fill_ellipse(460, 322, 34, 10, FUR_LIGHT, angle_deg=8)

    # ---- nose: soft rounded triangle
    fill_ellipse(384, 476, 44, 30, NOSE)
    fill_ellipse(372, 466, 13, 8, (90, 80, 76), alpha=0.85)
    # nostrils
    fill_ellipse(360, 482, 7, 5, BLACK)
    fill_ellipse(408, 482, 7, 5, BLACK)

    # ---- mouth: gentle smile curving down from the nose
    left = bezier_points((384, 506), (362, 528), (336, 534), 24)
    right = bezier_points((384, 506), (406, 528), (432, 534), 24)
    draw_dots(left + right, 4.5, MOUTH)

    # ---- tongue peeking out, happy and pink
    fill_ellipse(384, 552, 34, 24, TONGUE)
    fill_ellipse(384, 552, 34, 24, TONGUE, alpha=1.0)
    fill_ellipse(384, 544, 3, 14, TONGUE_LINE)

    # ---- red bandana: a cheerful neckerchief with polka dots
    # triangle: top edge across the neck, point down the chest
    for y in range(600 * SS, 736 * SS):
        t = (y / SS - 600) / 136.0
        half = (168 - 168 * t)  # 168 -> 0
        fill_span(y, 384 * SS - half * SS, 384 * SS + half * SS, BANDANA)
    fill_circle(384, 606, 24, BANDANA)
    for (dx, dy) in ((-70, 26), (70, 26), (0, 62), (-34, 84), (34, 84)):
        fill_circle(384 + dx, 606 + dy, 7, BANDANA_DOT)


# ---------------------------------------------------------------- downsample
def downsample():
    """Average each 2x2 block of the working buffer into final pixels."""
    out = []
    for y in range(H):
        row = bytearray(W * 3)
        sy = y * SS
        for x in range(W):
            sx = x * SS
            r = g = b = 0
            for dy in (0, 1):
                srow = buf[sy + dy]
                for dx in (0, 1):
                    i = (sx + dx) * 3
                    r += srow[i]
                    g += srow[i + 1]
                    b += srow[i + 2]
            i = x * 3
            row[i] = (r + 2) // 4
            row[i + 1] = (g + 2) // 4
            row[i + 2] = (b + 2) // 4
        out.append(row)
    return out


# ---------------------------------------------------------------- PNG write
def _chunk(tag, data):
    out = struct.pack(">I", len(data)) + tag + data
    out += struct.pack(">I", binascii.crc32(tag + data) & 0xFFFFFFFF)
    return out


def write_png(rows, path):
    raw = b"".join(b"\x00" + bytes(row) for row in rows)
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)  # 8-bit RGB
    png = b"\x89PNG\r\n\x1a\n"
    png += _chunk(b"IHDR", ihdr)
    png += _chunk(b"IDAT", zlib.compress(raw, 9))
    png += _chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    draw_background()
    draw_puppy()
    rows = downsample()
    size = write_png(rows, OUT)
    print("wrote %s (%d bytes, %dx%d)" % (OUT, size, W, H))


if __name__ == "__main__":
    main()
