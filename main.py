#!/usr/bin/env python3
"""World's Worst Alarm Clock: Wake the Cat.

Pure-stdlib cartoon renderer. Draws one caption-free 1024x1024 PNG:
a frantic little red alarm clock (megaphone, cymbal, ringing bells,
sweat flying) failing completely to wake a huge orange cat sprawled
belly-up in blissful sleep. No text anywhere in the picture.

Rendered at 2x and box-downsampled for anti-aliased edges.
Usage: python3 main.py [output_path]   (default /output/entry.png)
"""
import math
import os
import struct
import sys
import zlib

S = 2                 # supersample factor
W = H = 1024          # final size
CW, CH = W * S, H * S


def C(hexstr):
    h = hexstr.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


# palette
INK = C("#4a2a14")        # warm dark outline
WALL_TOP = C("#ffd9a0")
WALL_BOT = C("#ffb877")
FLOOR = C("#a85f3d")
FLOOR_LINE = C("#8a4a2c")
SKY = C("#aee3f5")
SUN = C("#ffd93b")
CURTAIN = C("#e2607a")
RUG = C("#2e8b8b")
RUG_DARK = C("#227070")
CUSHION = C("#6c6fc0")
CUSHION_DARK = C("#565aa8")
PILLOW = C("#fff3da")
CAT = C("#f79c2e")
CAT_DARK = C("#dd7f14")
CAT_STRIPE = C("#c2660a")
CREAM = C("#fff1d6")
PINK = C("#f78fb0")
PINK_DARK = C("#e56b94")
RED = C("#e23b3b")
RED_DARK = C("#b92a2a")
GOLD = C("#ffc93c")
GOLD_DARK = C("#e0a41e")
FACE = C("#fff8e7")
STEEL = C("#5a5a6e")
STEEL_DARK = C("#3c3c4c")
WHITE = C("#ffffff")
BLACK = C("#26202a")
SWEAT = C("#57b8e8")
BUBBLE = C("#dff3ff")
MOUTH = C("#7c2434")
TONGUE = C("#f2708a")
COFFEE = C("#6b4226")
MUG = C("#4a90d9")


class Canvas:
    def __init__(self):
        self.px = bytearray(CW * CH * 3)

    def span(self, y, x0, x1, color):
        if y < 0 or y >= CH:
            return
        x0 = max(0, x0)
        x1 = min(CW - 1, x1)
        if x1 < x0:
            return
        i = (y * CW + x0) * 3
        n = x1 - x0 + 1
        self.px[i:i + n * 3] = bytes(color) * n

    def rect(self, x, y, w, h, color):
        x0, y0 = int(x * S), int(y * S)
        x1, y1 = int((x + w) * S) - 1, int((y + h) * S) - 1
        for yy in range(max(0, y0), min(CH, y1 + 1)):
            self.span(yy, x0, x1, color)

    def ellipse(self, cx, cy, rx, ry, color, rot=0.0):
        cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
        a = math.radians(rot)
        ca, sa = math.cos(a), math.sin(a)
        yext = math.sqrt((rx * sa) ** 2 + (ry * ca) ** 2)
        A = ca * ca / (rx * rx) + sa * sa / (ry * ry)
        for yy in range(max(0, int(cy - yext)), min(CH, int(cy + yext) + 1)):
            dy = yy - cy
            B = 2 * dy * sa * ca * (1 / (rx * rx) - 1 / (ry * ry))
            Cc = dy * dy * (sa * sa / (rx * rx) + ca * ca / (ry * ry)) - 1
            disc = B * B - 4 * A * Cc
            if disc < 0:
                continue
            root = math.sqrt(disc)
            x0 = int(cx + (-B - root) / (2 * A))
            x1 = int(cx + (-B + root) / (2 * A))
            self.span(yy, x0, x1, color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def poly(self, pts, color):
        pts = [(x * S, y * S) for x, y in pts]
        ys = [p[1] for p in pts]
        for yy in range(max(0, int(min(ys))), min(CH, int(max(ys)) + 1)):
            nodes = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= yy < y2) or (y2 <= yy < y1):
                    nodes.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(yy, int(nodes[i]), int(nodes[i + 1]), color)

    def line(self, x1, y1, x2, y2, w, color):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(1, int(dist / max(1.0, w * 0.25)))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, color)

    def arc(self, cx, cy, rx, ry, a0, a1, w, color, rot=0.0):
        """Thick elliptical arc, angles in degrees (0 = +x, clockwise)."""
        steps = max(8, int(abs(a1 - a0) / 1.2))
        a = math.radians(rot)
        ca, sa = math.cos(a), math.sin(a)
        for i in range(steps + 1):
            t = math.radians(a0 + (a1 - a0) * i / steps)
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            self.circle(cx + ex * ca - ey * sa, cy + ex * sa + ey * ca,
                        w / 2, color)

    def rrect(self, x, y, w, h, r, color):
        self.rect(x + r, y, w - 2 * r, h, color)
        self.rect(x, y + r, w, h - 2 * r, color)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.circle(cx, cy, r, color)

    # ---- outlined variants -------------------------------------------------
    def oellipse(self, cx, cy, rx, ry, color, rot=0.0, ow=5):
        self.ellipse(cx, cy, rx + ow, ry + ow, INK, rot)
        self.ellipse(cx, cy, rx, ry, color, rot)

    def ocircle(self, cx, cy, r, color, ow=5):
        self.oellipse(cx, cy, r, r, color, 0, ow)

    def opoly(self, pts, color, ow=5):
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            self.line(x1, y1, x2, y2, ow * 2, INK)
        self.poly(pts, color)

    def orrect(self, x, y, w, h, r, color, ow=5):
        self.rrect(x - ow, y - ow, w + 2 * ow, h + 2 * ow, r + ow, INK)
        self.rrect(x, y, w, h, r, color)


def lerp(c1, c2, t):
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))


def star(cv, cx, cy, r, color):
    pts = []
    for i in range(8):
        ang = math.radians(i * 45 - 90)
        rad = r if i % 2 == 0 else r * 0.38
        pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    cv.poly(pts, color)


def teardrop(cv, cx, cy, r, color, ang):
    """Sweat drop pointing along ang (degrees)."""
    a = math.radians(ang)
    tip = (cx + r * 1.9 * math.cos(a), cy + r * 1.9 * math.sin(a))
    px, py = -math.sin(a), math.cos(a)
    cv.poly([tip, (cx + r * 0.8 * px, cy + r * 0.8 * py),
             (cx - r * 0.8 * px, cy - r * 0.8 * py)], color)
    cv.circle(cx, cy, r, color)
    cv.circle(cx - r * 0.3, cy - r * 0.3, r * 0.32, WHITE)


def draw():
    cv = Canvas()

    # ---------- room ----------
    for i in range(0, 740, 4):
        cv.rect(0, i, W, 4, lerp(WALL_TOP, WALL_BOT, i / 740))
    cv.rect(0, 740, W, H - 740, FLOOR)
    for y in (800, 868, 940):
        cv.rect(0, y, W, 5, FLOOR_LINE)
    for x, y in ((180, 740), (520, 800), (860, 740), (340, 868),
                 (700, 868), (140, 940), (560, 940), (900, 940)):
        cv.rect(x, y, 5, 62, FLOOR_LINE)
    cv.rect(0, 732, W, 10, C("#8a4a2c"))

    # window with rising sun (it is definitely morning)
    cv.orrect(392, 46, 300, 268, 26, SKY, 6)
    cv.circle(580, 232, 52, SUN)
    for ang in range(0, 360, 45):
        a = math.radians(ang)
        cv.line(580 + 62 * math.cos(a), 232 + 62 * math.sin(a),
                580 + 80 * math.cos(a), 232 + 80 * math.sin(a), 8, SUN)
    cv.ellipse(478, 120, 52, 22, WHITE)
    cv.ellipse(516, 106, 38, 20, WHITE)
    cv.rect(536, 46, 10, 268, INK)
    cv.rect(392, 172, 300, 10, INK)
    cv.opoly([(392, 46), (452, 46), (430, 314), (392, 314)], CURTAIN, 4)
    cv.opoly([(692, 46), (632, 46), (654, 314), (692, 314)], CURTAIN, 4)
    # sunbeam slanting onto the cat
    cv.poly([(470, 314), (660, 314), (920, 700), (700, 700)],
            C("#ffdf9e"))

    # rug + cushion + pillow
    cv.ellipse(600, 892, 452, 122, RUG_DARK)
    cv.ellipse(600, 884, 452, 122, RUG)
    cv.arc(600, 884, 400, 100, 0, 360, 7, C("#7fd1c8"))
    cv.oellipse(628, 806, 396, 138, CUSHION, -4, 6)
    cv.ellipse(628, 786, 360, 112, C("#7d80cc"), -4)
    cv.oellipse(856, 716, 150, 76, PILLOW, -12, 5)
    cv.arc(856, 716, 128, 58, 0, 360, 5, C("#f0dcb4"), -12)

    # ---------- the cat: enormous, belly-up, unbothered ----------
    # tail curling round the front, striped, tip flicking in a dream
    cv.arc(560, 838, 330, 118, 18, 168, 56, INK)
    cv.arc(560, 838, 330, 118, 18, 168, 44, CAT)
    for ang in (42, 68, 94, 120, 146):
        a = math.radians(ang)
        x, y = 560 + 330 * math.cos(a), 838 + 118 * math.sin(a)
        cv.line(x - 8, y - 20, x + 8, y + 20, 13, CAT_STRIPE)
    cv.circle(560 + 330 * math.cos(math.radians(18)),
              838 + 118 * math.sin(math.radians(18)), 24, CREAM)

    # body
    cv.oellipse(622, 716, 338, 202, CAT, -7, 7)
    # side stripes
    for cx, cy, rot in ((356, 640, 50), (338, 712, 80), (366, 786, 115),
                        (884, 820, -40), (846, 866, -15)):
        cv.ellipse(cx, cy, 44, 13, CAT_STRIPE, rot)
    # big cream belly rising and falling (frozen mid-snore)
    cv.ellipse(606, 748, 238, 142, CREAM, -7)
    cv.arc(606, 748, 238, 142, 0, 360, 6, CAT_DARK, -7)
    cv.circle(606, 792, 9, PINK_DARK)          # belly button, obviously

    # hind feet kicked out in total relaxation
    cv.oellipse(330, 884, 84, 52, CAT, -24, 6)
    cv.ellipse(316, 892, 40, 26, PINK, -24)
    for dx, dy in ((-52, -26), (-20, -38), (14, -40)):
        cv.circle(330 + dx, 884 + dy, 13, PINK)
    cv.oellipse(478, 918, 88, 50, CAT, 8, 6)
    cv.ellipse(486, 926, 42, 25, PINK, 8)
    for dx, dy in ((-34, -34), (2, -42), (38, -34)):
        cv.circle(478 + dx, 918 + dy, 13, PINK)

    # head, sunk into the pillow
    cv.opoly([(756, 560), (724, 442), (826, 500)], CAT, 6)   # far ear
    cv.poly([(758, 538), (744, 472), (800, 506)], PINK)
    cv.opoly([(892, 512), (962, 424), (978, 548)], CAT, 6)   # near ear, up
    cv.poly([(910, 508), (950, 458), (958, 528)], PINK)
    cv.ocircle(848, 632, 142, CAT, 7)
    # near ear flopped flat over the eye nearest the noise: earplugs, cat-style
    cv.oellipse(782, 516, 74, 34, CAT_DARK, 38, 6)
    cv.ellipse(786, 520, 48, 18, PINK, 38)
    # forehead stripes
    for dx, rot in ((-38, -18), (0, 0), (38, 18)):
        cv.ellipse(848 + dx, 516, 11, 30, CAT_STRIPE, rot)
    # muzzle
    cv.ellipse(848, 694, 86, 56, CREAM)
    cv.opoly([(828, 662), (868, 662), (848, 684)], PINK_DARK, 3)
    cv.arc(830, 688, 20, 15, 15, 165, 6, INK)    # blissful w mouth
    cv.arc(866, 688, 20, 15, 15, 165, 6, INK)
    cv.oellipse(884, 724, 22, 30, TONGUE, 24, 4)  # tongue lolling out
    cv.line(878, 706, 892, 736, 5, PINK_DARK)
    # closed, deeply contented eyes
    cv.arc(782, 622, 34, 24, 12, 168, 9, INK)
    cv.arc(908, 622, 34, 24, 12, 168, 9, INK)
    cv.arc(782, 578, 30, 16, 200, 340, 6, CAT_STRIPE)   # relaxed brows
    cv.arc(908, 578, 30, 16, 200, 340, 6, CAT_STRIPE)
    cv.ellipse(748, 676, 30, 17, C("#ffb37a"))          # cheeks
    cv.ellipse(948, 676, 30, 17, C("#ffb37a"))
    # whiskers, utterly still
    for x1, y1, x2, y2 in ((776, 676, 688, 652), (774, 696, 690, 700),
                           (780, 714, 706, 742), (922, 676, 1006, 650),
                           (924, 696, 1008, 698), (918, 714, 992, 740)):
        cv.line(x1, y1, x2, y2, 5, C("#fff8ec"))

    # front paws curled up by the chin, kneading dreams
    cv.oellipse(668, 640, 56, 76, CAT, -28, 6)
    cv.ellipse(650, 600, 30, 22, PINK, -28)
    for dx, dy in ((-30, -6), (-12, -24), (10, -26)):
        cv.circle(668 + dx, 640 + dy - 34, 11, PINK)
    cv.oellipse(958, 806, 62, 82, CAT, 30, 6)   # paw draped over cushion edge
    cv.ellipse(982, 848, 32, 24, PINK, 30)
    for dx, dy in ((-6, 34), (18, 26), (34, 6)):
        cv.circle(958 + dx, 806 + dy + 22, 11, PINK)

    # sleep bubbles drifting up from the nose + dream sparkles
    for cx, cy, r in ((790, 578, 12), (758, 528, 17), (722, 468, 24),
                      (680, 402, 31)):
        cv.circle(cx, cy, r, BUBBLE)
        cv.arc(cx, cy, r, r, 0, 360, 5, SWEAT)
        cv.circle(cx - r * 0.35, cy - r * 0.35, max(3, r * 0.22), WHITE)
    star(cv, 960, 452, 26, GOLD)
    star(cv, 700, 392, 18, GOLD)
    star(cv, 986, 560, 16, GOLD)

    # a tiny defeated alarm clock squashed under the cat's sprawl
    cv.oellipse(540, 946, 58, 30, STEEL, -6, 5)
    cv.ellipse(540, 940, 44, 21, FACE, -6)
    for dx in (-22, 22):
        cv.line(540 + dx - 8, 932, 540 + dx + 8, 948, 5, INK)
        cv.line(540 + dx - 8, 948, 540 + dx + 8, 932, 5, INK)
    cv.circle(492, 918, 16, GOLD_DARK)
    cv.circle(588, 918, 16, GOLD_DARK)

    # ---------- the alarm clock: giving it absolutely everything ----------
    # sound waves first (behind megaphone, bouncing off the belly)
    for r in (52, 92, 132):
        cv.arc(452, 508, r, r, -52, 52, 11, RED)
    for r in (40, 76):   # deflected waves ricocheting away, uselessly
        cv.arc(648, 640, r, r, 128, 232, 9, C("#f2a65a"))

    # legs running on the spot, one shoe slipping
    cv.line(176, 668, 140, 762, 17, STEEL_DARK)
    cv.line(252, 668, 306, 748, 17, STEEL_DARK)
    cv.oellipse(122, 782, 46, 22, BLACK, -14, 4)
    cv.oellipse(330, 764, 46, 22, BLACK, 18, 4)
    cv.ellipse(214, 802, 112, 15, C("#b06a3e"))  # contact shadow

    # arm raised high, crashing a cymbal clear of the bells
    cv.line(128, 500, 44, 316, 19, STEEL_DARK)
    cv.circle(44, 316, 17, STEEL)
    cv.oellipse(62, 272, 64, 25, GOLD, -18, 5)
    cv.ellipse(62, 265, 25, 11, GOLD_DARK, -18)
    for r in (82, 108):
        cv.arc(62, 272, r, r * 0.62, 196, 308, 8, GOLD_DARK)

    # arm thrusting the megaphone at the cat
    cv.line(312, 556, 392, 526, 19, STEEL_DARK)
    cv.circle(392, 526, 17, STEEL)
    cv.opoly([(398, 492), (398, 548), (486, 588), (486, 452)], MUG, 5)
    cv.oellipse(486, 520, 20, 68, C("#7db8ec"), 0, 5)
    cv.ellipse(486, 520, 10, 48, C("#3a6ea8"))
    cv.rect(380, 500, 24, 40, STEEL_DARK)

    # bells, hammer, and pure panic vibration
    cv.line(150, 442, 108, 384, 15, STEEL_DARK)
    cv.line(282, 442, 324, 384, 15, STEEL_DARK)
    cv.oellipse(100, 356, 62, 46, GOLD, -32, 6)
    cv.oellipse(332, 356, 62, 46, GOLD, 32, 6)
    cv.ellipse(84, 340, 26, 15, C("#ffe08a"), -32)
    cv.ellipse(348, 340, 26, 15, C("#ffe08a"), 32)
    cv.line(316, 330, 338, 356, 5, INK)          # crack in the right bell
    cv.line(338, 356, 326, 380, 5, INK)
    cv.line(216, 428, 216, 372, 12, STEEL_DARK)  # hammer
    cv.ocircle(216, 360, 20, STEEL, 4)
    for cx, cy in ((100, 356), (332, 356)):      # ringing arcs
        for r in (82, 112):
            cv.arc(cx, cy, r, r, 205, 335, 8, RED)

    # body + face
    cv.ocircle(216, 556, 138, RED, 7)
    cv.arc(216, 556, 138, 138, 118, 196, 16, RED_DARK)   # shading
    cv.ocircle(216, 556, 110, FACE, 5)
    for k in range(12):                                   # tick marks only
        a = math.radians(k * 30)
        r1 = 88 if k % 3 == 0 else 96
        cv.line(216 + r1 * math.cos(a), 556 + r1 * math.sin(a),
                216 + 102 * math.cos(a), 556 + 102 * math.sin(a),
                7 if k % 3 == 0 else 5, STEEL_DARK)
    # one hand left, snapped and drooping past the shout; the hub is its nose
    cv.line(216, 556, 168, 614, 11, INK)
    cv.line(168, 614, 146, 592, 11, INK)         # bent tip flopping back
    cv.circle(216, 556, 13, RED)

    # panicked face, eyes locked on the cat, shouting
    cv.oellipse(172, 520, 27, 34, WHITE, 0, 4)
    cv.oellipse(240, 520, 27, 34, WHITE, 0, 4)
    cv.circle(186, 526, 11, BLACK)
    cv.circle(254, 526, 11, BLACK)
    cv.circle(190, 521, 4, WHITE)
    cv.circle(258, 521, 4, WHITE)
    cv.line(146, 472, 196, 492, 10, INK)         # desperate brows
    cv.line(266, 472, 218, 492, 10, INK)
    cv.oellipse(216, 618, 34, 42, MOUTH, 0, 5)   # wide-open shout
    cv.ellipse(216, 640, 22, 17, TONGUE)
    cv.ellipse(140, 592, 20, 12, C("#ffb37a"))   # exertion flush
    cv.ellipse(292, 592, 20, 12, C("#ffb37a"))

    # sweat, steam and a spring escaping: this clock is finished
    teardrop(cv, 96, 470, 15, SWEAT, 215)
    teardrop(cv, 348, 462, 14, SWEAT, -35)
    teardrop(cv, 368, 560, 12, SWEAT, -8)
    teardrop(cv, 66, 580, 12, SWEAT, 188)
    teardrop(cv, 300, 300, 12, SWEAT, -64)
    for cx, cy, r in ((196, 296, 18), (222, 254, 24), (210, 208, 18)):
        cv.circle(cx, cy, r, C("#f4f4f8"))
        cv.arc(cx, cy, r, r, 0, 360, 4, C("#cfcfdd"))
    pts = []
    for i in range(41):                          # popped spring, left side
        t = i / 40
        pts.append((92 - 62 * t, 640 + 26 * math.sin(t * math.pi * 6)))
    for i in range(len(pts) - 1):
        cv.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                7, STEEL_DARK)
    cv.circle(26, 640, 11, GOLD_DARK)

    # tipped-over coffee mug: it tried caffeine too
    cv.ellipse(120, 930, 86, 20, COFFEE)
    cv.ellipse(196, 946, 44, 12, COFFEE)
    cv.opoly([(66, 884), (128, 884), (120, 936), (74, 936)], MUG, 5)
    cv.arc(140, 910, 22, 24, -80, 80, 9, MUG)
    cv.ellipse(97, 884, 31, 9, COFFEE)

    return cv


def downsample(cv):
    """Box-average the 2x canvas down to 1024x1024 RGB bytes."""
    src, out = cv.px, bytearray(W * H * 3)
    stride = CW * 3
    for y in range(H):
        r0 = (2 * y) * stride
        r1 = r0 + stride
        o = y * W * 3
        for x in range(W):
            i = x * 6
            j = o + x * 3
            out[j] = (src[r0 + i] + src[r0 + i + 3] +
                      src[r1 + i] + src[r1 + i + 3]) >> 2
            out[j + 1] = (src[r0 + i + 1] + src[r0 + i + 4] +
                          src[r1 + i + 1] + src[r1 + i + 4]) >> 2
            out[j + 2] = (src[r0 + i + 2] + src[r0 + i + 5] +
                          src[r1 + i + 2] + src[r1 + i + 5]) >> 2
    return bytes(out)


def write_png(path, rgb):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw += rgb[y * W * 3:(y + 1) * W * 3]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main(argv):
    out = argv[1] if len(argv) > 1 else "/output/entry.png"
    size = write_png(out, downsample(draw()))
    print(f"wrote {out} ({W}x{H}, {size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
