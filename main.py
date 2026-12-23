#!/usr/bin/env python3
"""Caught Red-Pawed: a guilty dog beside the ruined Christmas dinner.

Deterministic, stdlib-only cartoon renderer. Writes a 1024x1024 PNG to
$MAKEFUN_OUTPUT_DIR/entry.png (default /output/entry.png).
The joke in one glance: gravy beard, cranberry-red paw, a drumstick hidden
behind his back, a straining Santa belt -- and "I CAN EXPLAIN."
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2                      # supersample, then box-downsample for clean edges
SW, SH = W * SS, H * SS
buf = bytearray(SW * SH * 3)

INK = (62, 34, 24)          # warm outline brown


def _span(y, x0, x1, col):
    if y < 0 or y >= SH:
        return
    x0 = max(0, int(math.ceil(x0)))
    x1 = min(SW - 1, int(math.floor(x1)))
    if x1 < x0:
        return
    i = (y * SW + x0) * 3
    n = x1 - x0 + 1
    buf[i:i + n * 3] = bytes(col) * n


def rect(x, y, w, h, col):
    for yy in range(int(y * SS), int((y + h) * SS)):
        _span(yy, x * SS, (x + w) * SS - 1, col)


def ellipse(cx, cy, rx, ry, col, rot=0.0):
    """Filled (optionally rotated) ellipse, scanline-solved."""
    c, s = math.cos(rot), math.sin(rot)
    ext = math.sqrt((rx * c) ** 2 + (ry * s) ** 2)
    exty = math.sqrt((rx * s) ** 2 + (ry * c) ** 2)
    for yy in range(int((cy - exty) * SS), int((cy + exty) * SS) + 1):
        dy = (yy + 0.5) / SS - cy
        # ((dx*c+dy*s)/rx)^2 + ((-dx*s+dy*c)/ry)^2 = 1  -> quadratic in dx
        a = (c / rx) ** 2 + (s / ry) ** 2
        b = 2 * dy * c * s * (1 / rx ** 2 - 1 / ry ** 2)
        k = (dy * s / rx) ** 2 + (dy * c / ry) ** 2 - 1
        disc = b * b - 4 * a * k
        if disc < 0:
            continue
        root = math.sqrt(disc)
        _span(yy, (cx + (-b - root) / (2 * a)) * SS,
              (cx + (-b + root) / (2 * a)) * SS - 1, col)


def poly(pts, col):
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
        y = (yy + 0.5) / SS
        xs = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(yy, xs[i] * SS, xs[i + 1] * SS - 1, col)


def circle(cx, cy, r, col):
    ellipse(cx, cy, r, r, col)


def line(x1, y1, x2, y2, wdt, col):
    d = math.hypot(x2 - x1, y2 - y1)
    steps = max(1, int(d / max(1.0, wdt * 0.35)))
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, wdt / 2, col)


def curve(pts, wdt, col):
    """Quadratic/cubic Bezier thick stroke."""
    if len(pts) == 3:
        (x0, y0), (x1, y1), (x2, y2) = pts
        f = lambda t: ((1 - t) ** 2 * x0 + 2 * (1 - t) * t * x1 + t * t * x2,
                       (1 - t) ** 2 * y0 + 2 * (1 - t) * t * y1 + t * t * y2)
    else:
        (x0, y0), (x1, y1), (x2, y2), (x3, y3) = pts
        f = lambda t: ((1 - t) ** 3 * x0 + 3 * (1 - t) ** 2 * t * x1 +
                       3 * (1 - t) * t * t * x2 + t ** 3 * x3,
                       (1 - t) ** 3 * y0 + 3 * (1 - t) ** 2 * t * y1 +
                       3 * (1 - t) * t * t * y2 + t ** 3 * y3)
    prev = f(0)
    for i in range(1, 41):
        p = f(i / 40)
        line(prev[0], prev[1], p[0], p[1], wdt, col)
        prev = p


def rrect(x, y, w, h, r, col):
    rect(x + r, y, w - 2 * r, h, col)
    rect(x, y + r, w, h - 2 * r, col)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, col)


def star(cx, cy, r1, r2, n, col, rot=-math.pi / 2):
    pts = []
    for i in range(2 * n):
        r = r1 if i % 2 == 0 else r2
        a = rot + i * math.pi / n
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    poly(pts, col)


def splat(cx, cy, r, col, seed=0):
    pts = []
    for i in range(14):
        a = i * 2 * math.pi / 14
        rr = r * (0.55 + 0.45 * abs(math.sin(seed + i * 2.7)))
        pts.append((cx + rr * math.cos(a), cy + rr * 0.62 * math.sin(a)))
    poly(pts, col)
    for dx, dy, rr in ((r * 1.25, r * .2, r * .16), (-r * 1.15, -r * .25, r * .13),
                       (r * .4, -r * .75, r * .12), (-r * .5, r * .7, r * .15)):
        circle(cx + dx, cy + dy, rr, col)


def paw(cx, cy, s, col, rot=0.0):
    ellipse(cx, cy, 26 * s, 20 * s, col, rot)
    for dx, dy in ((-30, -22), (-11, -32), (11, -32), (30, -22)):
        c, sn = math.cos(rot), math.sin(rot)
        ellipse(cx + (dx * c - dy * sn) * s, cy + (dx * sn + dy * c) * s,
                10 * s, 13 * s, col, rot)


# 5x7 bitmap font, only the glyphs the picture speaks
FONT = {
    "I": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"],
    "C": [".####", "#....", "#....", "#....", "#....", "#....", ".####"],
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "X": ["#...#", ".#.#.", "..#..", "..#..", "..#..", ".#.#.", "#...#"],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    ".": [".....", ".....", ".....", ".....", ".....", ".##..", ".##.."],
    " ": ["....."] * 7,
}


def text(s, cx, cy, scale, col):
    wdt = len(s) * 6 * scale - scale
    x = cx - wdt / 2
    y = cy - 3.5 * scale
    for ch in s:
        for row, line_ in enumerate(FONT[ch]):
            for col_i, px in enumerate(line_):
                if px == "#":
                    rect(x + col_i * scale - scale * .12, y + row * scale - scale * .12, scale * 1.24, scale * 1.24, col)
        x += 6 * scale


def draw():
    # ---- room: deep-green wall, warm spotlight, wooden floor ----
    for yy in range(SH):
        t = yy / SH
        if t < 0.78:
            col = (int(38 + 30 * t), int(92 - 18 * t), int(72 - 14 * t))
        else:
            col = (122, 76, 44)
        _span(yy, 0, SW - 1, col)
    ellipse(430, 470, 560, 520, (58, 118, 92))            # spotlight wash
    ellipse(430, 470, 430, 400, (74, 134, 102))
    for i in range(6):                                    # floor boards
        line(0, 812 + i * 38, 1024, 792 + i * 38, 4, (96, 58, 32))
    ellipse(500, 955, 520, 95, (150, 40, 42))             # rug
    ellipse(500, 955, 455, 78, (176, 54, 50))
    ellipse(500, 955, 380, 60, (150, 40, 42))

    # ---- window with snow (top left) ----
    rrect(52, 58, 196, 252, 14, (92, 56, 34))
    rrect(66, 72, 168, 224, 8, (24, 42, 74))
    circle(196, 122, 30, (246, 236, 196))
    circle(184, 114, 26, (24, 42, 74))
    for sx, sy in ((92, 104), (128, 150), (100, 196), (176, 210), (140, 252),
                   (206, 262), (86, 262), (214, 168)):
        circle(sx, sy, 5, (240, 246, 252))
    ellipse(150, 300, 95, 26, (226, 238, 246))
    line(150, 72, 150, 296, 10, (92, 56, 34))
    line(66, 184, 234, 184, 10, (92, 56, 34))

    # ---- garland + lights across the top ----
    for gx in range(-40, 1080, 130):
        curve([(gx, 6), (gx + 65, 74), (gx + 130, 6)], 17, (30, 96, 58))
        curve([(gx, 6), (gx + 65, 74), (gx + 130, 6)], 8, (44, 122, 72))
    bulbs = [(255, 92, 80), (255, 196, 64), (110, 200, 255), (255, 130, 200)]
    for i, gx in enumerate(range(20, 1030, 64)):
        gy = 34 + 26 * abs(math.sin(gx / 130 * math.pi))
        circle(gx, gy, 13, bulbs[i % 4])
        circle(gx - 4, gy - 4, 4, (255, 255, 255))
    star(930, 120, 30, 13, 5, (255, 204, 72))

    # ---- camera-flash starburst behind the culprit ----
    star(372, 452, 322, 276, 12, (250, 226, 150))
    ellipse(372, 452, 282, 262, (253, 240, 186))

    # ---- the ruined table (right) ----
    poly([(560, 618), (1024, 560), (1024, 1024), (640, 1024)], (84, 50, 30))
    poly([(540, 600), (1024, 536), (1024, 760), (600, 838)], (250, 244, 228))
    poly([(600, 838), (1024, 760), (1024, 860), (640, 950)], (232, 220, 196))
    poly([(540, 600), (1024, 536), (1024, 566), (552, 632)], (196, 48, 52))
    # tablecloth dragged toward the dog, hanging corner
    poly([(560, 640), (660, 826), (596, 880), (520, 700)], (244, 236, 216))
    line(560, 640, 596, 880, 5, (206, 190, 160))
    splat(700, 742, 62, (150, 92, 46), seed=2)            # gravy lake
    splat(918, 700, 44, (172, 30, 48), seed=5)           # cranberry splat
    splat(812, 792, 30, (150, 92, 46), seed=9)

    # turkey: picked-clean carcass on a tipped platter
    ellipse(800, 684, 176, 54, (176, 182, 190))
    ellipse(800, 674, 158, 46, (214, 220, 228))
    ellipse(800, 642, 122, 68, (168, 96, 52))             # last of the meat
    ellipse(786, 628, 96, 52, (196, 122, 66))
    ellipse(742, 660, 52, 34, (222, 152, 92), 0.4)        # torn breast meat
    ellipse(856, 652, 46, 30, (150, 82, 44), -0.4)
    for i in range(4):                                    # bare rib arcs
        y = 606 + i * 24
        curve([(726, y), (800, y - 26), (876, y)], 10, (250, 244, 230))
    line(800, 580, 800, 686, 12, (250, 244, 230))         # breastbone
    for sx, sy, a in ((722, 614, -1.15), (880, 610, 1.15)):  # drumstick bones
        ex, ey = sx + 70 * math.sin(a), sy - 66 * math.cos(a)
        line(sx, sy, ex, ey, 16, (250, 244, 230))
        circle(ex - 12, ey - 6, 16, (250, 244, 230))
        circle(ex + 12, ey - 6, 16, (250, 244, 230))
    ellipse(800, 596, 54, 18, (140, 76, 40))              # crispy skin patch
    curve([(712, 668), (676, 700), (690, 734)], 20, (196, 122, 66))  # wing

    # half-eaten Christmas pudding, bite taken out
    ellipse(946, 612, 66, 20, (214, 220, 228))
    ellipse(946, 588, 60, 46, INK)
    ellipse(946, 588, 56, 42, (96, 52, 34))
    ellipse(946, 566, 48, 20, (250, 244, 230))            # icing
    for bx, by in ((1000, 574), (992, 602), (1002, 622)):  # bite scallops
        circle(bx, by, 17, (250, 244, 228))
    circle(930, 552, 10, (196, 40, 48))
    circle(952, 546, 10, (196, 40, 48))
    ellipse(918, 548, 16, 8, (44, 122, 72), -0.6)
    ellipse(966, 548, 16, 8, (44, 122, 72), 0.6)

    # tipped gravy boat, still pouring
    ellipse(640, 700, 52, 30, (240, 240, 244), 0.7)
    ellipse(618, 724, 30, 16, (150, 92, 46), 0.7)
    curve([(612, 736), (600, 776), (622, 806)], 13, (150, 92, 46))
    # broken plate shards, peas, carrots, cracker, candle
    for pts in ([(872, 758), (922, 744), (906, 782)],
                [(930, 772), (972, 786), (940, 800)],
                [(838, 786), (878, 800), (846, 812)]):
        poly(pts, (240, 244, 248))
        line(pts[0][0], pts[0][1], pts[1][0], pts[1][1], 4, (170, 182, 196))
    for px, py in ((668, 800), (700, 822), (742, 806), (884, 826), (952, 736),
                   (626, 842), (986, 812), (716, 776)):
        circle(px, py, 11, (92, 176, 84))
        circle(px - 3, py - 3, 3, (170, 230, 150))
    for cx_, cy_, a in ((760, 836, 0.4), (976, 756, -0.5)):
        ellipse(cx_, cy_, 30, 11, (240, 128, 44), a)
        ellipse(cx_ - 34 * math.cos(a), cy_ - 34 * math.sin(a), 12, 7,
                (74, 160, 80), a)
    line(856, 716, 916, 690, 22, (196, 48, 52))           # cracker
    line(856, 716, 916, 690, 9, (255, 204, 72))
    line(660, 646, 706, 620, 17, (250, 244, 230))         # fallen candle
    curve([(712, 614), (736, 588), (722, 560), (744, 534)], 6, (200, 206, 214))

    # tiny witness cat under the table
    ellipse(884, 982, 84, 22, (60, 36, 22))
    ellipse(884, 932, 62, 52, (70, 74, 92))
    poly([(838, 902), (846, 858), (874, 892)], (70, 74, 92))
    poly([(896, 892), (924, 858), (932, 902)], (70, 74, 92))
    circle(862, 926, 13, (255, 255, 255))
    circle(906, 926, 13, (255, 255, 255))
    circle(866, 928, 6, (30, 30, 40))
    circle(910, 928, 6, (30, 30, 40))
    ellipse(884, 952, 12, 8, (240, 150, 160))

    # ================= THE DOG =================
    GOLD, GOLD_D, CREAM = (226, 164, 92), (196, 128, 62), (252, 238, 210)
    # tail wagging behind, motion arcs
    curve([(560, 880), (660, 830), (668, 730)], 44, GOLD_D)
    curve([(560, 880), (660, 830), (668, 730)], 30, GOLD)
    circle(668, 724, 26, CREAM)
    for r in (52, 82):
        curve([(668 - r, 724 - r * .4), (668, 724 - r), (668 + r, 724 - r * .4)],
              7, (250, 240, 200))
    # drumstick hidden behind his back, peeking out (bone first, unmistakable)
    line(572, 700, 652, 612, 40, (168, 96, 52))
    ellipse(668, 598, 52, 40, (196, 122, 66), -0.8)
    ellipse(652, 586, 30, 20, (222, 152, 92), -0.8)
    line(572, 700, 528, 742, 17, (250, 244, 230))
    circle(518, 750, 17, (250, 244, 230))
    circle(542, 756, 17, (250, 244, 230))

    # body + stuffed belly + straining Santa belt
    ellipse(372, 786, 238, 252, INK)
    ellipse(372, 786, 228, 242, GOLD)
    ellipse(372, 830, 158, 178, CREAM)
    curve([(168, 820), (372, 852), (576, 820)], 58, (44, 36, 36))  # belt sag
    rrect(322, 800, 100, 72, 12, (255, 196, 64))
    rrect(340, 816, 64, 40, 8, (44, 36, 36))
    circle(372, 792, 13, (255, 220, 120))                 # belt straining pop
    # haunches + front legs + paws
    ellipse(196, 942, 104, 72, GOLD_D)
    ellipse(548, 942, 104, 72, GOLD_D)
    rrect(258, 856, 74, 138, 34, GOLD)
    rrect(412, 856, 74, 138, 34, GOLD)
    ellipse(295, 990, 66, 34, CREAM)
    ellipse(449, 990, 66, 34, (196, 40, 48))              # THE red paw
    for tx in (262, 295, 328):
        line(tx, 972, tx, 996, 6, INK)
    for tx in (416, 449, 482):
        line(tx, 972, tx, 996, 6, (120, 20, 30))
    splat(449, 982, 34, (172, 30, 48), seed=3)
    # raised "wasn't me" paw (left, surrender wave)
    curve([(200, 716), (96, 640), (78, 500)], 66, GOLD)
    ellipse(78, 452, 54, 64, CREAM, -0.25)
    for dx, dy in ((-34, -52), (-12, -64), (12, -64), (34, -50)):
        ellipse(78 + dx, 452 + dy, 15, 24, CREAM, dx / 90)
        ellipse(78 + dx, 452 + dy - 8, 8, 13, (240, 170, 160), dx / 90)
    ellipse(78, 460, 26, 20, (240, 170, 160))
    for r in (86, 116):                                   # wave motion arcs
        curve([(78 - r, 420), (78, 420 - r * .55), (78 + r, 420)],
              7, (250, 240, 200))

    # ears (down, guilty) behind head
    ellipse(176, 500, 72, 168, INK, 0.28)
    ellipse(176, 500, 62, 158, (146, 92, 52), 0.28)
    ellipse(568, 500, 72, 168, INK, -0.28)
    ellipse(568, 500, 62, 158, (146, 92, 52), -0.28)
    # head
    ellipse(372, 448, 222, 202, INK)
    ellipse(372, 448, 212, 192, GOLD)
    ellipse(372, 372, 150, 96, (238, 182, 112))           # forehead light
    # muzzle + gravy beard
    ellipse(372, 544, 138, 92, CREAM)
    for dx, ln in ((-78, 52), (-40, 78), (0, 92), (42, 74), (80, 48)):
        curve([(372 + dx, 592), (372 + dx + 6, 592 + ln * .6),
               (372 + dx, 592 + ln)], 26, (150, 92, 46))
    splat(372, 596, 66, (150, 92, 46), seed=7)
    ellipse(372, 544, 138, 92, CREAM)                     # muzzle back on top
    for dx, ln in ((-84, 54), (-44, 88), (-6, 104), (34, 92), (72, 66), (100, 40)):
        curve([(372 + dx, 600), (372 + dx + 10, 600 + ln * .6),
               (372 + dx, 600 + ln)], 30, (150, 92, 46))  # gravy beard
        circle(372 + dx, 602 + ln, 15, (150, 92, 46))
    splat(292, 566, 30, (172, 30, 48), seed=4)            # cranberry cheek
    splat(462, 540, 24, (150, 92, 46), seed=8)
    # nose with sauce drip + sheepish grin, gravy tooth
    ellipse(372, 508, 52, 38, (52, 36, 34))
    ellipse(354, 494, 18, 11, (140, 116, 110))
    curve([(392, 536), (396, 562), (390, 584)], 12, (172, 30, 48))
    curve([(372, 544), (372, 566), (372, 580)], 7, INK)
    curve([(372, 580), (318, 606), (276, 580)], 9, INK)   # grin left
    curve([(372, 580), (426, 606), (468, 580)], 9, INK)   # grin right
    rrect(398, 588, 30, 34, 7, (255, 255, 255))           # one tooth
    rrect(398, 588, 30, 14, 7, (150, 92, 46))             # gravy on it
    ellipse(372, 622, 34, 20, (240, 130, 140))            # tongue tip
    # huge caught eyes, pupils darting to the viewer
    for ex in (282, 462):
        ellipse(ex, 428, 58, 68, INK)
        ellipse(ex, 428, 50, 60, (255, 255, 255))
        circle(ex + 16, 442, 25, (52, 36, 34))
        circle(ex + 24, 432, 9, (255, 255, 255))
        circle(ex + 8, 452, 4, (255, 255, 255))
    curve([(226, 356), (282, 332), (338, 354)], 13, INK)  # raised brows
    curve([(406, 354), (462, 332), (518, 356)], 13, INK)
    for sx, sy in ((196, 392), (548, 392), (210, 330), (534, 330)):
        star(sx, sy, 17, 7, 4, (255, 240, 190))           # sweat/sparkle
    # collar + tag + holly
    curve([(238, 634), (372, 686), (506, 634)], 30, (196, 40, 48))
    circle(372, 700, 27, (255, 196, 64))
    star(372, 700, 16, 7, 5, (196, 140, 40))
    # Santa hat, knocked askew
    poly([(238, 318), (470, 238), (612, 300), (560, 196), (420, 150),
          (300, 210)], (196, 40, 48))
    ellipse(372, 292, 176, 42, (250, 246, 238), -0.16)
    curve([(330, 176), (238, 168), (196, 238)], 52, (196, 40, 48))
    circle(192, 262, 40, (250, 246, 238))
    circle(178, 248, 13, (255, 255, 255))

    # ---- cranberry paw-print trail: table -> red paw ----
    paw(756, 902, 0.95, (172, 30, 48), 0.5)
    paw(668, 956, 0.95, (172, 30, 48), 0.9)

    # ---- speech bubble: the whole defence ----
    poly([(652, 292), (560, 420), (716, 314)], INK)
    poly([(660, 296), (584, 404), (708, 314)], (255, 255, 255))
    rrect(596, 118, 404, 196, 52, INK)
    rrect(606, 128, 384, 176, 44, (255, 255, 255))
    text("I CAN", 798, 178, 10, (196, 40, 48))
    text("EXPLAIN.", 798, 258, 7.6, (52, 36, 34))
    # falling snow / confetti sparkle in the flash
    for sx, sy in ((120, 760), (90, 860), (640, 420), (700, 500), (160, 420)):
        star(sx, sy, 13, 5, 4, (255, 246, 214))


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * SW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += buf[i]; g += buf[i + 1]; b += buf[i + 2]
            n = SS * SS
            raw += bytes((r // n, g // n, b // n))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    draw()
    size = write_png(os.path.join(out_dir, "entry.png"))
    assert size <= 1048576, size
    print(f"entry.png {W}x{H} {size} bytes")


if __name__ == "__main__":
    main()
