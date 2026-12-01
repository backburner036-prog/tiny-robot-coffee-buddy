#!/usr/bin/env python3
"""Tiny Robot Coffee Buddy — procedural art generator.

Draws "First sip, best friend": a tiny round robot holding a cup of
coffee with both hands, warm morning palette, steam rising in a small
heart. Pure Python standard library only (zlib + struct for the PNG
encoder). No network, no randomness, no time: two runs produce byte
identical output.

Run:  python3 main.py        -> writes /output/entry.png (1024x1024)
"""

import math
import os
import struct
import zlib

W = H = 1024
OUT = "/output/entry.png"

# ---------------------------------------------------------------- palette
CREAM = (255, 244, 222)   # robot head / belly
CREAM_DK = (250, 228, 196)
TEAL = (111, 191, 178)    # body, accents
TEAL_DK = (87, 169, 156)
TEAL_LT = (150, 214, 203)
AMBER = (240, 160, 24)    # eyes, antenna light
AMBER_LT = (246, 196, 83)
BROWN = (107, 66, 38)     # coffee
BROWN_DK = (74, 50, 38)   # outlines
BROWN_MD = (122, 74, 43)  # beans
BLUSH = (244, 158, 143)
WHITE = (255, 253, 246)
GOLD = (246, 196, 83)     # rim light
BG_TOP = (253, 235, 210)
BG_BOT = (249, 217, 174)
GLOW = (255, 247, 230)

# ---------------------------------------------------------------- canvas
buf = bytearray(W * H * 3)


def blend(x, y, rgb, alpha):
    """Alpha-composite rgb over pixel (x, y); alpha in [0, 1]."""
    if alpha <= 0.0 or x < 0 or y < 0 or x >= W or y >= H:
        return
    if alpha > 1.0:
        alpha = 1.0
    i = (y * W + x) * 3
    inv = 1.0 - alpha
    buf[i] = int(rgb[0] * alpha + buf[i] * inv + 0.5)
    buf[i + 1] = int(rgb[1] * alpha + buf[i + 1] * inv + 0.5)
    buf[i + 2] = int(rgb[2] * alpha + buf[i + 2] * inv + 0.5)


def cov_clamp(v):
    if v <= 0.0:
        return 0.0
    if v >= 1.0:
        return 1.0
    return v


def circle(cx, cy, r, rgb, alpha=1.0):
    """Filled anti-aliased circle."""
    x0 = max(0, int(cx - r - 1))
    x1 = min(W - 1, int(cx + r + 1))
    y0 = max(0, int(cy - r - 1))
    y1 = min(H - 1, int(cy + r + 1))
    for y in range(y0, y1 + 1):
        dy = y - cy
        for x in range(x0, x1 + 1):
            dx = x - cx
            d = math.sqrt(dx * dx + dy * dy)
            blend(x, y, rgb, alpha * cov_clamp(r + 0.5 - d))


def ellipse(cx, cy, rx, ry, rgb, alpha=1.0, rot=0.0):
    """Filled anti-aliased ellipse, optional rotation in radians."""
    x0 = max(0, int(cx - max(rx, ry) - 1))
    x1 = min(W - 1, int(cx + max(rx, ry) + 1))
    y0 = max(0, int(cy - max(rx, ry) - 1))
    y1 = min(H - 1, int(cy + max(rx, ry) + 1))
    cr, sr = math.cos(rot), math.sin(rot)
    m = min(rx, ry)
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            dx = x - cx
            dy = y - cy
            # rotate point back
            px = dx * cr + dy * sr
            py = -dx * sr + dy * cr
            q = math.sqrt((px / rx) ** 2 + (py / ry) ** 2)
            blend(x, y, rgb, alpha * cov_clamp((1.0 - q) * m + 0.5))


def rounded_rect(x, y, w, h, r, rgb, alpha=1.0):
    """Filled anti-aliased rounded rectangle."""
    x0 = max(0, int(x - 1))
    x1 = min(W - 1, int(x + w + 1))
    y0 = max(0, int(y - 1))
    y1 = min(H - 1, int(y + h + 1))
    cx, cy = x + w / 2.0, y + h / 2.0
    hx, hy = w / 2.0 - r, h / 2.0 - r
    for yy in range(y0, y1 + 1):
        for xx in range(x0, x1 + 1):
            qx = abs(xx - cx) - hx
            qy = abs(yy - cy) - hy
            ax, ay = max(qx, 0.0), max(qy, 0.0)
            d = math.sqrt(ax * ax + ay * ay) + min(max(qx, qy), 0.0) - r
            blend(xx, yy, rgb, alpha * cov_clamp(0.5 - d))


def stamp_line(x0, y0, x1, y1, width, rgb, alpha=1.0):
    """Thick round-capped line segment, drawn as stamped circles."""
    dx, dy = x1 - x0, y1 - y0
    dist = math.hypot(dx, dy)
    steps = max(2, int(dist / (width * 0.35)) + 1)
    r = width / 2.0
    for i in range(steps + 1):
        t = i / steps
        circle(x0 + dx * t, y0 + dy * t, r, rgb, alpha)


def arc(cx, cy, r, a0, a1, width, rgb, alpha=1.0):
    """Thick arc stroke from angle a0 to a1 (radians, y-down screen)."""
    span = abs(a1 - a0)
    steps = max(8, int(span * r / (width * 0.35)) + 1)
    for i in range(steps + 1):
        t = i / steps
        a = a0 + (a1 - a0) * t
        circle(cx + r * math.cos(a), cy + r * math.sin(a), width / 2.0,
               rgb, alpha)


def heart(cx, cy, s, rgb, alpha=1.0, width=None, fill=False):
    """Heart via the classic parametric curve. Stroke (width) or fill."""
    pts = []
    n = 140
    for i in range(n + 1):
        t = 2.0 * math.pi * i / n
        hx = 16.0 * math.sin(t) ** 3
        hy = -(13.0 * math.cos(t) - 5.0 * math.cos(2 * t)
               - 2.0 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + hx * s / 16.0, cy + hy * s / 16.0))
    if fill:
        # scanline fill of the sampled polygon
        min_y = int(min(p[1] for p in pts)) - 1
        max_y = int(max(p[1] for p in pts)) + 1
        for yy in range(max(0, min_y), min(H - 1, max_y) + 1):
            xs = []
            for j in range(len(pts)):
                x_a, y_a = pts[j]
                x_b, y_b = pts[(j + 1) % len(pts)]
                if (y_a <= yy < y_b) or (y_b <= yy < y_a):
                    xs.append(x_a + (yy - y_a) * (x_b - x_a) / (y_b - y_a))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                for xx in range(max(0, int(xs[k])), min(W - 1, int(xs[k + 1])) + 1):
                    blend(xx, yy, rgb, alpha)
    else:
        w = width if width else s * 0.12
        for j in range(len(pts) - 1):
            stamp_line(pts[j][0], pts[j][1], pts[j + 1][0], pts[j + 1][1],
                       w, rgb, alpha)


def sparkle(cx, cy, s, rgb, alpha=1.0):
    """Small 4-point star (two crossed rounded bars)."""
    stamp_line(cx - s, cy, cx + s, cy, s * 0.45, rgb, alpha)
    stamp_line(cx, cy - s, cx, cy + s, s * 0.45, rgb, alpha)


def coffee_bean(cx, cy, r, rot):
    """One small coffee bean: brown ellipse + darker crease arc."""
    ellipse(cx, cy, r, r * 0.72, BROWN_MD, 1.0, rot)
    ellipse(cx - r * 0.18, cy - r * 0.18, r * 0.62, r * 0.45,
            (139, 90, 52), 1.0, rot)
    # crease: short curved stroke across the middle
    cr, sr = math.cos(rot), math.sin(rot)
    pts = []
    for i in range(9):
        t = -0.7 + 1.4 * i / 8.0
        lx, ly = t * r * 0.55, 0.35 * r * math.sin(t * 1.6)
        pts.append((cx + lx * cr - ly * sr, cy + lx * sr + ly * cr))
    for j in range(len(pts) - 1):
        stamp_line(pts[j][0], pts[j][1], pts[j + 1][0], pts[j + 1][1],
                   r * 0.14, BROWN_DK, 1.0)


# ---------------------------------------------------------------- background
def draw_background():
    for y in range(H):
        t = y / (H - 1)
        r = BG_TOP[0] + (BG_BOT[0] - BG_TOP[0]) * t
        g = BG_TOP[1] + (BG_BOT[1] - BG_TOP[1]) * t
        b = BG_TOP[2] + (BG_BOT[2] - BG_TOP[2]) * t
        for x in range(W):
            dx, dy = x - 512, y - 470
            d = math.sqrt(dx * dx + dy * dy)
            glow = max(0.0, 1.0 - d / 470.0)
            a = glow * glow * 0.55
            i = (y * W + x) * 3
            buf[i] = int(r + (GLOW[0] - r) * a + 0.5)
            buf[i + 1] = int(g + (GLOW[1] - g) * a + 0.5)
            buf[i + 2] = int(b + (GLOW[2] - b) * a + 0.5)


# ---------------------------------------------------------------- the robot
def draw_robot():
    # soft ground shadow
    ellipse(512, 928, 252, 34, BROWN_DK, 0.16)

    # ---- body (behind head)
    ellipse(512, 720, 252, 202, BROWN_DK, 1.0)          # outline
    ellipse(512, 720, 243, 193, TEAL, 1.0)
    # belly panel
    ellipse(512, 772, 152, 116, CREAM, 1.0)
    # tiny bean emblem on the belly, just below the cup
    coffee_bean(512, 864, 19, 0.35)

    # feet
    ellipse(425, 902, 64, 34, BROWN_DK, 1.0)
    ellipse(425, 902, 57, 27, TEAL_DK, 1.0)
    ellipse(599, 902, 64, 34, BROWN_DK, 1.0)
    ellipse(599, 902, 57, 27, TEAL_DK, 1.0)

    # ---- antenna
    stamp_line(512, 152, 512, 102, 10, BROWN_DK, 1.0)
    circle(512, 88, 26, BROWN_DK, 1.0)
    circle(512, 88, 20, AMBER, 1.0)
    circle(505, 81, 6, WHITE, 0.95)

    # ---- ears
    for ex in (300, 724):
        circle(ex, 370, 36, BROWN_DK, 1.0)
        circle(ex, 370, 29, TEAL, 1.0)
        circle(ex, 370, 14, TEAL_LT, 1.0)

    # ---- head
    circle(512, 360, 222, BROWN_DK, 1.0)                # outline
    circle(512, 360, 213, CREAM, 1.0)
    # soft top-left highlight
    ellipse(430, 262, 78, 42, WHITE, 0.16, rot=-0.5)

    # ---- face
    # eyes: amber, big and sparkling
    for ex in (438, 586):
        ellipse(ex, 352, 54, 68, BROWN_DK, 1.0)         # outline
        ellipse(ex, 352, 48, 62, AMBER, 1.0)
        ellipse(ex, 358, 26, 36, (46, 32, 25), 1.0)     # pupil
        circle(ex - 15, 332, 12, WHITE, 0.95)           # sparkle
        circle(ex + 13, 372, 6, WHITE, 0.9)
    # happy raised brows
    arc(438, 296, 40, math.radians(200), math.radians(340), 9,
        BROWN_DK, 1.0)
    arc(586, 296, 40, math.radians(200), math.radians(340), 9,
        BROWN_DK, 1.0)
    # rosy cheeks
    ellipse(378, 428, 33, 19, BLUSH, 0.9, rot=-0.12)
    ellipse(646, 428, 33, 19, BLUSH, 0.9, rot=0.12)
    # smile
    arc(512, 388, 56, math.radians(25), math.radians(155), 10,
        BROWN_DK, 1.0)

    # ---- arms reaching to the cup (outline then teal)
    stamp_line(318, 700, 442, 750, 62, BROWN_DK, 1.0)
    stamp_line(318, 700, 442, 750, 52, TEAL, 1.0)
    stamp_line(706, 700, 582, 750, 62, BROWN_DK, 1.0)
    stamp_line(706, 700, 582, 750, 52, TEAL, 1.0)

    # ---- coffee cup, held at the chest
    # handle (right side): dark arc, then cream arc
    arc(622, 758, 36, math.radians(-78), math.radians(78), 20,
        BROWN_DK, 1.0)
    arc(622, 758, 36, math.radians(-78), math.radians(78), 11,
        WHITE, 1.0)
    # cup body
    rounded_rect(420, 690, 184, 140, 24, BROWN_DK, 1.0)
    rounded_rect(427, 697, 170, 126, 19, WHITE, 1.0)
    # coffee surface
    ellipse(512, 700, 82, 18, BROWN, 1.0)
    ellipse(512, 700, 66, 13, (125, 78, 45), 1.0)
    heart(512, 699, 13, (255, 240, 214), 0.95, fill=True)
    # little teal heart on the cup
    heart(512, 768, 30, TEAL, 1.0, fill=True)

    # ---- hands hugging the cup
    for hx in (428, 596):
        circle(hx, 760, 36, BROWN_DK, 1.0)
        circle(hx, 760, 29, CREAM, 1.0)
        circle(hx - 8, 752, 6, WHITE, 0.5)

    # ---- steam: a small heart floating between chin and cup
    heart(512, 626, 44, WHITE, 0.9, width=9)
    # two soft steam curls beside it (smooth S-curves)
    for x_base, phase in ((468, 0.0), (556, math.pi)):
        pts = []
        for i in range(13):
            t = i / 12.0
            yy = 688 - 56 * t
            xx = x_base + 9 * math.sin(phase + t * math.pi * 1.6)
            pts.append((xx, yy))
        for j in range(len(pts) - 1):
            stamp_line(pts[j][0], pts[j][1], pts[j + 1][0], pts[j + 1][1],
                       8, WHITE, 0.7)

    # ---- warm golden rim light on the robot's right side
    arc(512, 360, 206, math.radians(-52), math.radians(52), 12,
        GOLD, 0.85)
    arc(512, 720, 236, math.radians(-48), math.radians(48), 12,
        GOLD, 0.6)


def draw_extras():
    # three small coffee beans, bottom corners only
    coffee_bean(148, 895, 34, -0.45)
    coffee_bean(876, 885, 34, 0.32)
    coffee_bean(838, 948, 26, 0.9)
    # two tiny gold sparkles in the sky
    sparkle(182, 178, 16, GOLD, 0.9)
    sparkle(848, 196, 13, GOLD, 0.85)


# ---------------------------------------------------------------- PNG writer
def chunk(typ, data):
    c = struct.pack(">I", len(data)) + typ + data
    c += struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
    return c


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)  # filter: none
        raw += buf[y * W * 3:(y + 1) * W * 3]
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    draw_background()
    draw_extras()
    draw_robot()
    n = write_png(OUT)
    print("wrote %s (%d bytes, %dx%d)" % (OUT, n, W, H))


if __name__ == "__main__":
    main()
