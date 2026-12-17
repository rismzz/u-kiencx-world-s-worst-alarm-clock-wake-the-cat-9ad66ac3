#!/usr/bin/env python3
"""World's Worst Alarm Clock: Wake the Cat.

Caption-free cartoon, drawn programmatically with the Python standard
library only (no PIL in the program/v1 sandbox): a hand-rolled scanline
rasterizer paints ellipses, polygons, rounded rects and fat strokes onto
a 2x supersampled buffer, which is box-downsampled to a deterministic
1024x1024 PNG (zlib + struct). No randomness anywhere.

The joke is pure contrast: a small red twin-bell alarm clock, sweating
and vibrating, blasts a trumpet straight at the ear of an enormous
orange cat that is sleeping on its back in total bliss, one paw draped
over that very ear. The floor is littered with the clock's failed
earlier attempts: a tipped-over bucket, a drum, a flashlight.
"""
import math
import os
import struct
import zlib

SIZE = 1024
SS = 2                                # supersampling factor
SW = SIZE * SS
pixels = bytearray(SW * SW * 3)

# palette ---------------------------------------------------------------
INK = (38, 30, 44)                    # near-black plum outline
WALL_HI = (64, 92, 140)               # dawn blue, top of wall
WALL_LO = (122, 140, 178)
FLOOR = (150, 96, 62)
FLOOR_LINE = (122, 74, 46)
RUG = (94, 64, 140)
RUG_RING = (120, 88, 168)
SUN = (255, 196, 64)
SKY = (255, 170, 92)
SKY_LO = (255, 214, 140)
CURTAIN = (196, 62, 84)
CURTAIN_D = (160, 44, 68)
CAT = (244, 138, 44)                  # the immovable orange
CAT_LIGHT = (252, 170, 80)
CAT_DARK = (214, 102, 26)             # stripes
CREAM = (255, 238, 205)               # belly / muzzle / clock face
PINK = (250, 150, 150)
NOSE = (226, 96, 110)
CLOCK_RED = (216, 48, 52)
CLOCK_DARK = (168, 30, 38)
BRASS = (240, 178, 52)
BRASS_D = (198, 132, 30)
STEEL = (176, 186, 200)
STEEL_D = (128, 140, 158)
WATER = (96, 178, 232)
WHITE = (255, 255, 255)
ZZZ = (210, 226, 255)


# rasterizer ------------------------------------------------------------
def span(y, x0, x1, colour):
    """Paint one supersampled scanline run."""
    if y < 0 or y >= SW:
        return
    x0 = max(0, x0)
    x1 = min(SW - 1, x1)
    if x1 < x0:
        return
    i = (y * SW + x0) * 3
    pixels[i:i + (x1 - x0 + 1) * 3] = bytes(colour) * (x1 - x0 + 1)


def rect(x0, y0, x1, y1, colour):
    for y in range(int(y0 * SS), int(y1 * SS) + 1):
        span(y, int(x0 * SS), int(x1 * SS), colour)


def ellipse(cx, cy, rx, ry, colour, rot=0.0):
    if rot == 0.0:
        for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            t = ((yy / SS - cy) / ry) ** 2
            if t >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t)
            span(yy, int((cx - dx) * SS), int((cx + dx) * SS), colour)
        return
    a = math.radians(rot)
    ca, sa = math.cos(a), math.sin(a)
    ext_x = math.sqrt((rx * ca) ** 2 + (ry * sa) ** 2) + 2
    ext_y = math.sqrt((rx * sa) ** 2 + (ry * ca) ** 2) + 2
    for yy in range(int((cy - ext_y) * SS), int((cy + ext_y) * SS) + 1):
        dy = yy / SS - cy
        A = (ca / rx) ** 2 + (sa / ry) ** 2
        B = 2 * dy * ca * sa * (1 / rx ** 2 - 1 / ry ** 2)
        C = dy * dy * ((sa / rx) ** 2 + (ca / ry) ** 2) - 1
        disc = B * B - 4 * A * C
        if disc < 0:
            continue
        sq = math.sqrt(disc)
        span(yy, int((cx + (-B - sq) / (2 * A)) * SS),
             int((cx + (-B + sq) / (2 * A)) * SS), colour)


def outlined_ellipse(cx, cy, rx, ry, colour, rot=0.0, ow=6):
    ellipse(cx, cy, rx + ow / 2, ry + ow / 2, INK, rot)
    ellipse(cx, cy, rx - ow / 2, ry - ow / 2, colour, rot)


def disc(cx, cy, r, colour):
    ellipse(cx, cy, r, r, colour)


def polygon(points, colour):
    ys = [p[1] for p in points]
    n = len(points)
    for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
        y = yy / SS
        hits = []
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                hits.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        hits.sort()
        for i in range(0, len(hits) - 1, 2):
            span(yy, int(hits[i] * SS), int(hits[i + 1] * SS), colour)


def stroke(x1, y1, x2, y2, colour, w=6):
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1) * SS / max(1.0, w)))
    for i in range(steps + 1):
        t = i / steps
        disc(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, colour)


def outlined_polygon(points, colour, ow=6):
    polygon(points, colour)
    for i in range(len(points)):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % len(points)]
        stroke(x1, y1, x2, y2, INK, ow)


def rounded_rect(x0, y0, x1, y1, r, colour):
    for yy in range(int(y0 * SS), int(y1 * SS) + 1):
        y = yy / SS
        inset = 0.0
        if y < y0 + r:
            d = (y0 + r) - y
            inset = r - math.sqrt(max(0.0, r * r - d * d))
        elif y > y1 - r:
            d = y - (y1 - r)
            inset = r - math.sqrt(max(0.0, r * r - d * d))
        span(yy, int((x0 + inset) * SS), int((x1 - inset) * SS), colour)


def outlined_rrect(x0, y0, x1, y1, r, colour, ow=6):
    rounded_rect(x0 - ow / 2, y0 - ow / 2, x1 + ow / 2, y1 + ow / 2,
                 r + ow / 2, INK)
    rounded_rect(x0 + ow / 2, y0 + ow / 2, x1 - ow / 2, y1 - ow / 2,
                 max(1, r - ow / 2), colour)


def arc(cx, cy, rx, ry, a0, a1, colour, w=6):
    steps = max(10, int(abs(a1 - a0) * max(rx, ry) / 4))
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        disc(cx + rx * math.cos(a), cy + ry * math.sin(a), w / 2, colour)


def polyline(points, colour, w=6):
    for i in range(len(points) - 1):
        stroke(points[i][0], points[i][1],
               points[i + 1][0], points[i + 1][1], colour, w)


# scene -----------------------------------------------------------------
def room():
    for y in range(0, 800):                       # dawn wall gradient
        t = y / 800
        rect(0, y, SIZE, y + 1,
             tuple(int(WALL_HI[i] + (WALL_LO[i] - WALL_HI[i]) * t)
                   for i in range(3)))
    rect(0, 800, SIZE, SIZE, FLOOR)
    for x in range(-160, SIZE + 200, 190):        # floorboards
        stroke(x, 800, x - 80, SIZE, FLOOR_LINE, 5)
    stroke(0, 800, SIZE, 800, INK, 6)
    # rug the cat has claimed as a bed
    outlined_ellipse(640, 905, 430, 105, RUG, ow=7)
    ellipse(640, 905, 352, 80, RUG_RING)
    ellipse(640, 905, 272, 56, RUG)
    # window with the sunrise the cat is ignoring (top-left)
    outlined_rrect(58, 52, 330, 356, 18, SKY_LO, ow=9)
    for y in range(64, 344):
        t = (y - 64) / 280
        rect(70, y, 318, y + 1,
             tuple(int(SKY[i] + (SKY_LO[i] - SKY[i]) * t)
                   for i in range(3)))
    disc(252, 262, 58, SUN)                       # sun already up
    outlined_ellipse(252, 262, 58, 58, SUN, ow=5)
    for a in range(0, 360, 45):                   # sun rays
        r = math.radians(a)
        stroke(252 + 72 * math.cos(r), 262 + 72 * math.sin(r),
               252 + 94 * math.cos(r), 262 + 94 * math.sin(r), SUN, 9)
    stroke(194, 60, 194, 348, INK, 8)             # window cross
    stroke(66, 204, 322, 204, INK, 8)
    # curtains, one yanked crooked by somebody desperate
    outlined_polygon([(44, 40), (128, 40), (104, 330), (58, 368),
                      (40, 300)], CURTAIN, 6)
    outlined_polygon([(344, 40), (268, 40), (292, 306), (338, 352),
                      (356, 290)], CURTAIN, 6)
    for x in (66, 88, 108):
        stroke(x, 60, x - 14, 330, CURTAIN_D, 7)
    for x in (288, 308, 330):
        stroke(x, 60, x + 12, 320, CURTAIN_D, 7)
    stroke(30, 42, 360, 42, INK, 10)              # curtain rod


def cat():
    """Enormous orange cat asleep on its back, dead centre-right."""
    # tail curling out front, tip thumping in a dream
    arc(848, 836, 150, 92, -30, 150, INK, 52)
    arc(848, 836, 150, 92, -30, 150, CAT, 40)
    for a in (96, 122, 148):                      # tail stripes
        r = math.radians(a)
        disc(848 + 150 * math.cos(r), 836 + 92 * math.sin(r), 21, CAT_DARK)
    arc(848, 836, 150, 92, 132, 152, CREAM, 38)   # cream tail tip
    # hind legs splayed, toe beans up
    outlined_ellipse(486, 836, 92, 56, CAT, rot=24, ow=7)
    outlined_ellipse(884, 852, 96, 58, CAT, rot=-20, ow=7)
    for fx, fy in [(452, 862), (918, 878)]:
        outlined_ellipse(fx, fy, 44, 34, CREAM, ow=5)
        disc(fx, fy + 8, 13, PINK)
        for dx in (-26, 0, 26):
            disc(fx + dx, fy - 16, 8, PINK)
    # the great round body, belly to the ceiling
    outlined_ellipse(676, 676, 330, 238, CAT, ow=9)
    ellipse(676, 706, 222, 168, CREAM)            # belly
    ellipse(676, 748, 150, 104, (255, 246, 224))
    # body stripes peeking round the belly
    for sx, sy, rot in [(420, 600, 40), (408, 690, 8), (446, 776, -34),
                        (932, 600, -40), (944, 692, -8), (906, 778, 34)]:
        ellipse(sx, sy, 44, 15, CAT_DARK, rot=rot)
    # far front paw flopped in the air, totally limp
    outlined_ellipse(848, 512, 52, 104, CAT, rot=-30, ow=7)
    outlined_ellipse(892, 442, 50, 44, CREAM, rot=-30, ow=6)
    for dx in (-24, 0, 24):
        disc(892 + dx, 428, 8, PINK)
    disc(892, 454, 13, PINK)
    # ears (the near one is about to be covered by a paw)
    outlined_polygon([(452, 392), (470, 268), (566, 348)], CAT, 7)
    polygon([(478, 368), (488, 302), (538, 350)], PINK)
    outlined_polygon([(726, 330), (806, 238), (830, 376)], CAT, 7)
    polygon([(752, 336), (798, 282), (810, 362)], PINK)
    # head: a huge serene moon
    outlined_ellipse(640, 452, 212, 182, CAT, ow=9)
    ellipse(640, 372, 128, 66, CAT_LIGHT)         # forehead light
    for sx in (576, 640, 704):                    # forehead stripes
        stroke(sx, 300, sx, 348, CAT_DARK, 15)
    # muzzle, tiny nose, dreamy smile
    outlined_ellipse(640, 532, 104, 66, CREAM, ow=5)
    outlined_polygon([(616, 500), (664, 500), (640, 528)], NOSE, 5)
    stroke(640, 528, 640, 548, INK, 6)
    arc(640, 534, 58, 36, 24, 88, INK, 7)         # smile, both halves
    arc(640, 534, 58, 36, 92, 156, INK, 7)
    ellipse(516, 520, 36, 20, PINK)               # blush
    ellipse(764, 520, 36, 20, PINK)
    # closed eyes: two peaceful downward curves
    arc(548, 452, 46, 34, 18, 162, INK, 11)
    arc(732, 452, 46, 34, 18, 162, INK, 11)
    # whiskers, unbothered
    for wy, tilt in [(516, -16), (540, 2), (564, 20)]:
        stroke(548, wy, 428, wy + tilt, INK, 5)
        stroke(732, wy, 852, wy + tilt, INK, 5)
    # near front paw draped over the near ear: not hearing a thing
    outlined_ellipse(468, 428, 52, 118, CAT, rot=26, ow=7)
    outlined_ellipse(424, 340, 54, 48, CREAM, rot=26, ow=6)
    for dx, dy in [(-30, -18), (-6, -28), (20, -20)]:
        disc(424 + dx, 340 + dy, 9, PINK)
    disc(424, 354, 14, PINK)
    # dreamy Zzz drifting up (sleep symbol, not a caption)
    for zx, zy, s in [(828, 312, 25), (878, 240, 35), (920, 152, 45)]:
        pts = [(zx - s, zy - s), (zx + s, zy - s),
               (zx - s, zy + s), (zx + s, zy + s)]
        polyline(pts, INK, int(s * 0.52))
        polyline(pts, ZZZ, int(s * 0.34))


def failed_attempts():
    """The clock has already tried everything. The evidence is on the floor."""
    # tipped-over bucket, puddle spreading, cat bone dry
    ellipse(600, 962, 150, 30, WATER)
    ellipse(600, 956, 104, 20, (140, 205, 244))
    outlined_polygon([(492, 884), (588, 884), (572, 972), (508, 972)],
                     STEEL, 6)
    ellipse(540, 884, 48, 13, STEEL_D)
    arc(540, 884, 62, 40, 190, 320, INK, 7)       # fallen handle
    # drum it banged until the stick snapped
    outlined_rrect(128, 884, 268, 972, 14, CURTAIN, ow=7)
    ellipse(198, 886, 70, 16, CREAM)
    outlined_ellipse(198, 886, 70, 16, CREAM, ow=5)
    for x in range(150, 260, 36):
        stroke(x, 900, x + 18, 958, BRASS, 6)
        stroke(x + 18, 900, x, 958, BRASS, 6)
    stroke(238, 852, 316, 906, INK, 13)           # drumstick, abandoned
    stroke(238, 852, 316, 906, (196, 148, 96), 8)
    disc(232, 848, 13, CREAM)
    # flashlight, dropped and still shining uselessly across the rug
    outlined_polygon([(300, 952), (368, 922), (388, 950), (320, 980)],
                     BRASS_D, 6)
    outlined_polygon([(368, 922), (406, 908), (420, 938), (388, 950)],
                     STEEL_D, 6)
    for a in (-30, -12, 6):
        r = math.radians(a)
        stroke(424, 924, 424 + 54 * math.cos(r), 924 + 54 * math.sin(r),
               SUN, 7)


def alarm_clock():
    """Small, red, vibrating, and absolutely losing it."""
    cx, cy, r = 196, 612, 138
    # vibration arcs: this thing is ringing at full tilt
    for rr in (162, 190):
        arc(cx, cy, rr, rr, 128, 232, INK, 8)
        arc(cx, cy, rr, rr, -52, 52, INK, 8)
    # little legs, mid-hop
    stroke(cx - 74, cy + 116, cx - 104, cy + 186, INK, 17)
    stroke(cx + 74, cy + 116, cx + 110, cy + 178, INK, 17)
    outlined_ellipse(cx - 112, cy + 194, 34, 15, CLOCK_DARK, ow=5)
    outlined_ellipse(cx + 118, cy + 186, 34, 15, CLOCK_DARK, ow=5)
    # twin bells and the hammer going berserk between them
    stroke(cx - 62, cy - 104, cx - 96, cy - 150, INK, 15)
    stroke(cx + 62, cy - 104, cx + 96, cy - 150, INK, 15)
    outlined_ellipse(cx - 112, cy - 162, 58, 40, BRASS, rot=32, ow=7)
    outlined_ellipse(cx + 112, cy - 162, 58, 40, BRASS, rot=-32, ow=7)
    ellipse(cx - 128, cy - 176, 26, 14, (252, 214, 110), rot=32)
    ellipse(cx + 128, cy - 176, 26, 14, (252, 214, 110), rot=-32)
    stroke(cx, cy - 128, cx + 40, cy - 196, INK, 11)   # hammer mid-swing
    disc(cx + 46, cy - 202, 17, STEEL_D)
    outlined_ellipse(cx + 46, cy - 202, 17, 17, STEEL, ow=4)
    for mx, my in [(cx - 30, cy - 222), (cx + 84, cy - 232),
                   (cx + 104, cy - 176)]:              # ring marks
        stroke(mx - 14, my, mx + 14, my, INK, 7)
    # body, leaning toward the cat in desperation
    outlined_ellipse(cx, cy, r, r, CLOCK_RED, ow=9)
    outlined_ellipse(cx, cy, r - 30, r - 30, CREAM, ow=6)
    # tick marks only — no numerals, this picture is caption-free
    for a in range(0, 360, 30):
        rad = math.radians(a)
        long_tick = a % 90 == 0
        r1 = r - (58 if long_tick else 50)
        stroke(cx + r1 * math.cos(rad), cy + r1 * math.sin(rad),
               cx + (r - 40) * math.cos(rad), cy + (r - 40) * math.sin(rad),
               INK, 8 if long_tick else 5)
    # hands at seven o'clock sharp: wake-up time, long past
    stroke(cx, cy, cx - 32, cy + 38, INK, 12)          # hour hand -> 7
    stroke(cx, cy, cx, cy - 72, INK, 9)                # minute hand -> 12
    disc(cx, cy, 12, CLOCK_RED)
    outlined_ellipse(cx, cy, 12, 12, CLOCK_RED, ow=4)
    # panicked eyes staring at the cat, squeezed brows
    for ex in (cx - 44, cx + 44):
        outlined_ellipse(ex, cy - 52, 27, 32, WHITE, ow=5)
        disc(ex + 12, cy - 48, 11, INK)                # pupils locked right
        disc(ex + 16, cy - 53, 4, WHITE)
    stroke(cx - 74, cy - 96, cx - 20, cy - 82, INK, 10)
    stroke(cx + 74, cy - 96, cx + 20, cy - 82, INK, 10)
    # screaming open mouth
    outlined_ellipse(cx, cy + 62, 34, 42, (120, 26, 34), ow=6)
    ellipse(cx, cy + 84, 20, 16, PINK)                 # tongue
    rect(cx - 26, cy + 24, cx + 26, cy + 38, WHITE)    # top teeth
    # sweat flying off in every direction
    for sx, sy, rot in [(cx - 158, cy - 96, -40), (cx - 168, cy + 6, -80),
                        (cx + 166, cy - 118, 40), (cx - 132, cy + 128, -130),
                        (cx + 152, cy + 96, 120)]:
        outlined_ellipse(sx, sy, 15, 24, WATER, rot=rot, ow=4)
        ellipse(sx - 4, sy - 6, 5, 9, WHITE, rot=rot)
    # left arm banging a frying pan with a spoon
    stroke(cx - 128, cy + 30, cx - 142, cy + 96, INK, 20)
    stroke(cx - 128, cy + 30, cx - 142, cy + 96, CLOCK_RED, 13)
    disc(cx - 144, cy + 100, 16, CREAM)
    outlined_ellipse(cx - 140, cy + 152, 54, 28, STEEL_D, ow=6)
    ellipse(cx - 140, cy + 146, 41, 19, STEEL)
    stroke(cx - 140, cy + 122, cx - 142, cy + 106, INK, 10)
    # right arm blasting a trumpet straight at the cat's covered ear
    stroke(cx + 126, cy + 16, cx + 178, cy - 34, INK, 20)
    stroke(cx + 126, cy + 16, cx + 178, cy - 34, CLOCK_RED, 13)
    disc(cx + 182, cy - 38, 17, CREAM)
    # trumpet: mouthpiece at the clock's mouth height, bell at the ear
    outlined_polygon([(cx + 60, cy + 44), (470, 356), (470, 470),
                      (cx + 60, cy + 84)], BRASS, 7)
    outlined_ellipse(470, 413, 30, 62, BRASS_D, ow=6)
    ellipse(470, 413, 18, 46, (150, 96, 22))
    for vx, vy in [(322, 566), (366, 512), (408, 462)]:  # valves on the tube
        outlined_rrect(vx, vy - 34, vx + 22, vy + 34, 8, BRASS_D, ow=4)
        disc(vx + 11, vy - 46, 12, BRASS)
        outlined_ellipse(vx + 11, vy - 46, 12, 12, BRASS, ow=3)
    stroke(cx + 60, cy + 64, 470, 413, BRASS_D, 6)
    # sound waves slamming into the paw-covered ear, bouncing off
    for rr in (62, 100):
        arc(462, 352, rr, rr, 128, 232, INK, 8)
    for bx, by in [(392, 252), (352, 316), (404, 176)]:   # bounce stars
        stroke(bx - 18, by, bx + 18, by, BRASS, 9)
        stroke(bx, by - 18, bx, by + 18, BRASS, 9)


def write_png(path):
    """Box-downsample the supersampled buffer and write a PNG."""
    out = bytearray(SIZE * SIZE * 3)
    n = SS * SS
    for y in range(SIZE):
        for x in range(SIZE):
            r = g = b = 0
            for dy in range(SS):
                i = ((y * SS + dy) * SW + x * SS) * 3
                for dx in range(SS):
                    j = i + dx * 3
                    r += pixels[j]
                    g += pixels[j + 1]
                    b += pixels[j + 2]
            o = (y * SIZE + x) * 3
            out[o], out[o + 1], out[o + 2] = r // n, g // n, b // n
    raw = b"".join(b"\x00" + bytes(out[y * SIZE * 3:(y + 1) * SIZE * 3])
                   for y in range(SIZE))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    room()
    failed_attempts()
    cat()
    alarm_clock()
    path = os.environ.get("ENTRY_OUT", "/output/entry.png")
    size = write_png(path)
    print(f"wrote {path}: {SIZE}x{SIZE}, {size} bytes")


if __name__ == "__main__":
    main()
