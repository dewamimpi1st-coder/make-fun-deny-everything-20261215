#!/usr/bin/env python3
"""Deny Everything: The Golden Retriever Sofa Cushion Contest.

Draws one 1024x1024 editorial cartoon PNG using only the Python standard
library: a hand-rolled framebuffer with shape primitives, 2x supersampling
for anti-aliasing, and a manual PNG encoder (zlib + struct). Deterministic:
no network, no randomness, no clock. The joke is told in a single frame --
a golden retriever sits proudly in the crater of the sofa cushion that
has just exploded around him, white stuffing everywhere, wearing the
calm, smug expression of a dog to whom absolutely nothing has happened.
"""

import math
import os
import struct
import zlib

SIZE = 1024
SS = 2  # supersampling factor

# Limited, punchy editorial palette.
INK = (43, 32, 24)
WALL = (247, 217, 170)
WALL_STRIPE = (240, 202, 148)
FLOOR = (186, 118, 66)
FLOOR_LINE = (152, 90, 46)
CREAM = (255, 243, 222)
SOFA = (23, 107, 110)
SOFA_DARK = (15, 79, 84)
SOFA_LIGHT = (38, 134, 136)
CUSHION = (233, 94, 63)
CUSHION_DARK = (196, 68, 44)
CUSHION_LINING = (250, 178, 138)
DOG = (234, 165, 66)
DOG_LIGHT = (248, 199, 108)
DOG_DARK = (197, 121, 39)
DOG_EAR = (219, 146, 54)
FLUFF = (255, 253, 247)
FLUFF_SHADE = (233, 226, 212)
NOSE = (52, 36, 32)
COLLAR = (198, 44, 44)
TAG = (250, 200, 70)
BLUSH = (246, 178, 138)
WOOD = (122, 76, 42)
GREY = (120, 124, 128)


class Canvas:
    """RGB framebuffer drawn in 1024-space, stored at SS resolution."""

    def __init__(self):
        self.w = SIZE * SS
        self.buf = bytearray(self.w * self.w * 3)
        self.dx = 0.0
        self.dy = 0.0

    def _span(self, y, x0, x1, color):
        if y < 0 or y >= self.w:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        self.buf[i:i + n * 3] = bytes(color) * n

    def rect(self, x0, y0, x1, y1, color):
        x0, x1, y0, y1 = x0+self.dx, x1+self.dx, y0+self.dy, y1+self.dy
        for y in range(int(y0 * SS), int(y1 * SS)):
            self._span(y, int(x0 * SS), int(x1 * SS) - 1, color)

    def ellipse(self, cx, cy, rx, ry, color, angle=0.0):
        cx, cy = cx+self.dx, cy+self.dy
        a = math.radians(angle)
        ca, sa = math.cos(a), math.sin(a)
        ex = math.sqrt((rx * ca) ** 2 + (ry * sa) ** 2)
        ey = math.sqrt((rx * sa) ** 2 + (ry * ca) ** 2)
        qa = (ca / rx) ** 2 + (sa / ry) ** 2
        for yi in range(int((cy - ey) * SS), int((cy + ey) * SS) + 1):
            dy = (yi + 0.5) / SS - cy
            qb = 2.0 * dy * ca * sa * (1.0 / rx ** 2 - 1.0 / ry ** 2)
            qc = (dy * sa / rx) ** 2 + (dy * ca / ry) ** 2 - 1.0
            disc = qb * qb - 4.0 * qa * qc
            if disc < 0:
                continue
            root = math.sqrt(disc)
            dx0 = (-qb - root) / (2.0 * qa)
            dx1 = (-qb + root) / (2.0 * qa)
            self._span(yi, int((cx + dx0) * SS), int((cx + dx1) * SS), color)

    def ellipse_o(self, cx, cy, rx, ry, color, angle=0.0, ow=5.0, outline=INK):
        self.ellipse(cx, cy, rx + ow, ry + ow, outline, angle)
        self.ellipse(cx, cy, rx, ry, color, angle)

    def polygon(self, points, color):
        points = [(x+self.dx, y+self.dy) for x, y in points]
        ys = [p[1] for p in points]
        n = len(points)
        for yi in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
            y = (yi + 0.5) / SS
            xs = []
            for i in range(n):
                x0, y0 = points[i]
                x1, y1 = points[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(yi, int(xs[i] * SS), int(xs[i + 1] * SS), color)

    def polyline(self, points, r, color, closed=False):
        pts = list(points)
        if closed:
            pts.append(pts[0])
        for i in range(len(pts) - 1):
            self.capsule(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], r, color)
        for x, y in pts:
            self.ellipse(x, y, r, r, color)

    def capsule(self, x0, y0, x1, y1, r, color):
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        if length < 0.01:
            self.ellipse(x0, y0, r, r, color)
            return
        nx, ny = -dy / length * r, dx / length * r
        self.polygon([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
                      (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], color)
        self.ellipse(x0, y0, r, r, color)
        self.ellipse(x1, y1, r, r, color)

    def polygon_o(self, points, color, ow=5.0, outline=INK):
        self.polygon(points, color)
        self.polyline(points, ow / 2.0, outline, closed=True)

    def rounded_rect_points(self, x0, y0, x1, y1, r):
        pts = []
        for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0),
                           (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
            for i in range(9):
                a = math.radians(a0 + i * 11.25)
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        return pts

    def rounded_rect(self, x0, y0, x1, y1, r, color):
        self.polygon(self.rounded_rect_points(x0, y0, x1, y1, r), color)

    def rounded_rect_o(self, x0, y0, x1, y1, r, color, ow=6.0, outline=INK):
        self.polygon_o(self.rounded_rect_points(x0, y0, x1, y1, r), color, ow, outline)

    def arc(self, cx, cy, rx, ry, a0, a1, r, color):
        steps = max(8, int(abs(a1 - a0) / 6))
        pts = []
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.polyline(pts, r, color)

    def bezier(self, p0, p1, p2, p3, r, color):
        pts = []
        for i in range(25):
            t = i / 24.0
            mt = 1.0 - t
            x = mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0] + 3 * mt * t * t * p2[0] + t ** 3 * p3[0]
            y = mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1] + 3 * mt * t * t * p2[1] + t ** 3 * p3[1]
            pts.append((x, y))
        self.polyline(pts, r, color)

    def puff(self, cx, cy, r, variant=0):
        """A cloud of cushion stuffing: clustered lobes, ink outline, shade."""
        lobes = [(0.0, 0.0, 0.72), (-0.62, 0.18, 0.52), (0.62, 0.16, 0.55),
                 (-0.34, -0.38, 0.5), (0.36, -0.4, 0.52), (0.0, 0.34, 0.55)]
        flip = -1.0 if variant % 2 else 1.0
        for dx, dy, s in lobes:
            self.ellipse(cx + flip * dx * r, cy + dy * r, s * r + 4, s * r * 0.88 + 4, INK)
        for dx, dy, s in lobes:
            self.ellipse(cx + flip * dx * r, cy + dy * r, s * r, s * r * 0.88, FLUFF)
        self.arc(cx - flip * 0.25 * r, cy + 0.28 * r, 0.34 * r, 0.2 * r, 15, 150, 2.6, FLUFF_SHADE)
        self.arc(cx + flip * 0.38 * r, cy - 0.12 * r, 0.26 * r, 0.16 * r, 20, 140, 2.4, FLUFF_SHADE)

    def fluff_bit(self, cx, cy, rx, ry, angle):
        a = math.radians(angle)
        lobes = [(-0.55, 0.72), (0.0, 1.0), (0.55, 0.72)]
        for t, s_ in lobes:
            self.ellipse(cx + t * rx * math.cos(a), cy + t * rx * math.sin(a),
                         ry * s_ + 3.5, ry * s_ * 0.85 + 3.5, INK, angle)
        for t, s_ in lobes:
            self.ellipse(cx + t * rx * math.cos(a), cy + t * rx * math.sin(a),
                         ry * s_, ry * s_ * 0.85, FLUFF, angle)

    def downsample(self):
        """Box-average the supersampled buffer down to SIZE x SIZE."""
        out = bytearray(SIZE * SIZE * 3)
        buf, w = self.buf, self.w
        for y in range(SIZE):
            r0 = (2 * y) * w * 3
            r1 = r0 + w * 3
            o = y * SIZE * 3
            for x in range(SIZE):
                i = x * 6
                out[o] = (buf[r0 + i] + buf[r0 + i + 3] + buf[r1 + i] + buf[r1 + i + 3] + 2) // 4
                out[o + 1] = (buf[r0 + i + 1] + buf[r0 + i + 4] + buf[r1 + i + 1] + buf[r1 + i + 4] + 2) // 4
                out[o + 2] = (buf[r0 + i + 2] + buf[r0 + i + 5] + buf[r1 + i + 2] + buf[r1 + i + 5] + 2) // 4
                o += 3
        return bytes(out)


def rotated_rect_points(cx, cy, w, h, angle):
    a = math.radians(angle)
    ca, sa = math.cos(a), math.sin(a)
    pts = []
    for dx, dy in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)):
        pts.append((cx + dx * ca - dy * sa, cy + dx * sa + dy * ca))
    return pts


def draw_room(c):
    c.rect(0, 0, SIZE, 762, WALL)
    for x in range(20, SIZE, 92):
        c.rect(x, 0, x + 40, 762, WALL_STRIPE)
    c.rect(0, 762, SIZE, SIZE, FLOOR)
    for y in (812, 866, 924, 982):
        c.rect(0, y, SIZE, y + 5, FLOOR_LINE)
    for x, y in ((140, 762), (430, 812), (760, 762), (250, 866), (620, 924), (880, 866), (90, 924)):
        c.rect(x, y, x + 5, y + 50, FLOOR_LINE)
    c.rect(0, 738, SIZE, 764, CREAM)
    c.rect(0, 738, SIZE, 744, INK)
    # Rug.
    c.ellipse_o(512, 938, 398, 72, CREAM, ow=6)
    c.ellipse(512, 938, 398, 72, CUSHION)
    c.ellipse(512, 938, 352, 54, CREAM)
    c.ellipse(512, 938, 300, 40, WALL_STRIPE)

    # Crooked picture frame, knocked askew by the blast.
    c.capsule(205, 62, 128, 108, 3, INK)
    c.capsule(205, 62, 282, 92, 3, INK)
    c.ellipse_o(205, 60, 8, 8, WOOD, ow=3)
    c.polygon_o(rotated_rect_points(205, 168, 208, 152, -9), WOOD, ow=6)
    c.polygon_o(rotated_rect_points(205, 168, 176, 120, -9), CREAM, ow=4)
    c.ellipse(160, 140, 26, 26, TAG)                       # sun
    c.polygon([(138, 204), (196, 152), (244, 204)], SOFA)  # hills
    c.polygon([(204, 206), (252, 168), (280, 196)], SOFA_LIGHT)

    # Clock, also knocked crooked; hands stopped at the moment of the crime.
    c.ellipse_o(828, 158, 66, 66, WOOD, ow=6)
    c.ellipse(828, 158, 54, 54, CREAM)
    for ang in range(0, 360, 30):
        a = math.radians(ang + 11)
        c.capsule(828 + 42 * math.cos(a), 158 + 42 * math.sin(a),
                  828 + 50 * math.cos(a), 158 + 50 * math.sin(a), 3, INK)
    c.capsule(828, 158, 806, 128, 5, INK)
    c.capsule(828, 158, 862, 146, 4, INK)
    c.ellipse(828, 158, 7, 7, CUSHION)


def draw_sofa(c):
    # Shadow and legs.
    c.ellipse(512, 892, 430, 42, FLOOR_LINE)
    for x in (196, 788):
        c.polygon_o([(x, 838), (x + 44, 838), (x + 36, 892), (x + 8, 892)], WOOD, ow=5)

    # Backrest and its three back cushions.
    c.rounded_rect_o(128, 302, 896, 648, 72, SOFA, ow=7)
    for x0, x1 in ((168, 384), (400, 624), (640, 856)):
        c.rounded_rect_o(x0, 340, x1, 612, 46, SOFA_LIGHT, ow=5, outline=SOFA_DARK)
        c.ellipse((x0 + x1) / 2, 430, 9, 9, SOFA_DARK)
        c.ellipse((x0 + x1) / 2, 530, 9, 9, SOFA_DARK)

    # Seat cushions: intact teal pair flanking the exploded coral one.
    for x0, x1 in ((202, 362), (662, 822)):
        c.polygon_o([(x0, 622), (x1, 622), (x1 + 8, 706), (x0 - 8, 706)], SOFA_LIGHT, ow=6)
        c.rounded_rect_o(x0 - 8, 700, x1 + 8, 812, 26, SOFA, ow=6)
        c.polyline([(x0 + 14, 728), (x1 - 14, 728)], 3.5, SOFA_DARK)
    # The victim: centre cushion, top face and front face.
    c.polygon_o([(362, 618), (662, 618), (676, 706), (348, 706)], CUSHION, ow=6)
    c.rounded_rect_o(348, 700, 676, 822, 26, CUSHION, ow=6)

    # Peeled-back flaps of cushion fabric, blown outward from the crater.
    c.polygon_o([(424, 636), (230, 474), (262, 652), (352, 732), (432, 718)],
                CUSHION_LINING, ow=6)
    c.polygon_o([(424, 636), (230, 474), (322, 520), (436, 612)], CUSHION, ow=5)
    c.polygon_o([(600, 636), (794, 474), (762, 652), (672, 732), (592, 718)],
                CUSHION_LINING, ow=6)
    c.polygon_o([(600, 636), (794, 474), (702, 520), (588, 612)], CUSHION, ow=5)
    for x, y in ((292, 566), (322, 604), (356, 642)):  # stitches on the flaps
        c.capsule(x, y, x + 16, y + 10, 3.4, CREAM)
    for x, y in ((716, 566), (686, 604), (652, 642)):
        c.capsule(x, y, x - 16, y + 10, 3.4, CREAM)

    # Crater rim of the exploded cushion, peeking out around the dog.
    c.ellipse_o(512, 706, 222, 60, CUSHION_DARK, ow=6)
    c.ellipse(512, 700, 188, 44, (56, 32, 26))

    # A sofa spring, sprung, standing clear of the left flap.
    spring = [(288 + (22 if i % 2 else -22), 684 - i * 19) for i in range(8)]
    c.polyline(spring, 7, GREY)
    c.polyline(spring, 2.6, INK)

    # Arms, in front of the seat ends.
    for x0, x1 in ((78, 228), (796, 946)):
        c.rounded_rect_o(x0, 512, x1, 826, 52, SOFA, ow=7)
        c.ellipse_o((x0 + x1) / 2, 520, (x1 - x0) / 2 - 4, 44, SOFA_LIGHT, ow=6)
        c.rounded_rect_o(x0 + 26, 600, x1 - 26, 782, 36, SOFA_DARK, ow=4, outline=SOFA_DARK)
        c.rounded_rect(x0 + 34, 608, x1 - 34, 774, 30, SOFA)

    # Sofa base below the cushions.
    c.rounded_rect_o(196, 806, 828, 856, 18, SOFA_DARK, ow=6)


def draw_torn_cushion_front(c):
    """Torn seam on the centre cushion's front face (drawn before the dog)."""
    for i, x in enumerate(range(372, 646, 26)):
        if i in (4, 5, 6):
            continue
        c.capsule(x, 724, x + 14, 724, 3.4, CREAM)
    tear = [(442, 738), (474, 766), (498, 740), (524, 770), (550, 742),
            (584, 762), (572, 806), (532, 790), (508, 812), (484, 788),
            (450, 802)]
    c.polygon_o(tear, (56, 32, 26), ow=5)
    for i in range(3):
        c.capsule(372 + i * 24, 756 + i * 14, 388 + i * 24, 766 + i * 14, 3.4, CREAM)
        c.capsule(652 - i * 24, 756 + i * 14, 636 - i * 24, 766 + i * 14, 3.4, CREAM)


def draw_spill(c):
    """Stuffing bulging out of the tear and spilling over the sofa base."""
    c.puff(512, 796, 30, variant=1)
    c.puff(462, 826, 28)
    c.puff(562, 830, 30, variant=1)
    c.puff(512, 856, 36)
    c.bezier((600, 742), (646, 766), (612, 810), (646, 828), 3.2, CREAM)
    c.arc(654, 830, 12, 10, -90, 200, 3.2, CREAM)


def draw_dog(c):
    c.dy = -38.0
    # Feathery tail swept out over the right cushion, scalloped edge.
    for i in range(5):
        c.ellipse(648 + i * 38, 768 - i * 10, 30, 24, INK, angle=-14)
    c.ellipse_o(712, 738, 116, 38, DOG, angle=-22, ow=6)
    for i in range(5):
        c.ellipse(648 + i * 38, 764 - i * 10, 26, 20, DOG, angle=-14)
    for i in range(3):
        c.bezier((640, 742 + i * 13), (706, 722 + i * 13), (764, 710 + i * 11),
                 (806, 702 + i * 9), 3.0, DOG_DARK)

    # Haunches and hind paws with pads.
    c.ellipse_o(408, 664, 98, 112, DOG, angle=16, ow=6)
    c.ellipse_o(616, 664, 98, 112, DOG, angle=-16, ow=6)
    for cx, ang in ((320, 10), (704, -10)):
        c.ellipse_o(cx, 772, 62, 34, DOG_LIGHT, angle=ang, ow=6)
        c.ellipse(cx, 776, 20, 13, DOG_DARK, angle=ang)
        for dx in (-36, 36):
            c.ellipse(cx + dx, 758, 12, 9, DOG_DARK, angle=ang)

    # Torso, chest held high and proud.
    c.ellipse_o(512, 606, 148, 168, DOG, ow=6)
    c.ellipse(512, 642, 96, 128, CREAM)
    c.arc(512, 640, 78, 108, 35, 145, 4, FLUFF_SHADE)  # chest shading

    # Front legs planted either side of the tear, paws neat and innocent.
    for cx in (432, 592):
        c.rounded_rect_o(cx - 34, 618, cx + 34, 756, 30, DOG, ow=6)
        c.ellipse_o(cx, 762, 44, 28, DOG_LIGHT, ow=6)
        for dx in (-17, 17):
            c.capsule(cx + dx, 744, cx + dx, 766, 3.4, INK)

    # Floppy ears behind the head.
    c.ellipse_o(372, 392, 58, 112, DOG_EAR, angle=14, ow=6)
    c.ellipse_o(652, 392, 58, 112, DOG_EAR, angle=-14, ow=6)

    # Head.
    c.ellipse_o(512, 376, 158, 138, DOG, ow=7)
    c.ellipse(512, 322, 104, 72, DOG_LIGHT)
    for dx, ang in ((-118, 24), (118, -24)):  # cheek tufts
        c.ellipse(512 + dx, 452, 34, 52, DOG, angle=ang)
    c.ellipse(412, 440, 30, 18, BLUSH)
    c.ellipse(612, 440, 30, 18, BLUSH)
    # Inner ears.
    c.ellipse(384, 420, 30, 82, DOG_DARK, angle=14)
    c.ellipse(640, 420, 30, 82, DOG_DARK, angle=-14)

    # Muzzle, nose, and the smirk.
    c.ellipse_o(512, 456, 98, 72, CREAM, ow=5, outline=DOG_DARK)
    c.ellipse_o(512, 428, 36, 26, NOSE, ow=4)
    c.ellipse(498, 418, 11, 7, FLUFF, angle=-20)
    c.capsule(512, 452, 512, 478, 4.5, INK)
    c.bezier((512, 478), (488, 496), (462, 494), (452, 478), 5, INK)
    c.bezier((512, 478), (540, 500), (572, 496), (582, 472), 5, INK)  # smug upturn

    # Half-closed eyes glancing sideways: nothing to see here.
    for cx in (448, 576):
        c.ellipse_o(cx, 372, 27, 19, FLUFF, ow=4.5)
        c.ellipse(cx - 10, 376, 13, 14, NOSE)          # pupil averted
        c.ellipse(cx - 14, 370, 4.5, 4.5, FLUFF)
        c.ellipse(cx, 356, 31, 17, DOG)                # heavy lid
        c.arc(cx, 366, 30, 18, 185, 355, 6, INK)       # lid line
        c.arc(cx, 382, 27, 13, 25, 155, 3.6, INK)      # lower lid
    # Innocently raised brows.
    c.arc(448, 330, 34, 20, 200, 335, 6.5, DOG_DARK)
    c.arc(576, 330, 34, 20, 205, 340, 6.5, DOG_DARK)
    # Forehead tuft.
    c.polyline([(478, 252), (500, 228), (516, 250), (534, 226), (548, 252)], 6, DOG_DARK)

    # Collar and tag, sitting pretty above the wreckage.
    c.arc(512, 492, 104, 62, 18, 162, 17, INK)
    c.arc(512, 492, 104, 62, 18, 162, 12, COLLAR)
    c.ellipse_o(512, 566, 24, 24, TAG, ow=5)
    c.ellipse(512, 570, 9, 7, DOG_DARK)
    for dx, dy in ((-11, -8), (0, -12), (11, -8)):
        c.ellipse(512 + dx, 566 + dy, 4.5, 5.5, DOG_DARK)

    c.dy = 0.0


def draw_scene(c):
    draw_room(c)
    draw_sofa(c)

    # Heaped stuffing around the crater, behind the dog.
    for cx, cy, r, v in ((332, 652, 58, 0), (692, 652, 58, 1), (348, 582, 44, 1),
                         (676, 582, 44, 0), (316, 712, 48, 1), (708, 712, 48, 0)):
        c.puff(cx, cy, r, variant=v)
    # Piles on the intact seat cushions and armrests.
    c.puff(286, 660, 46, variant=1)
    c.puff(738, 656, 44)
    c.puff(152, 492, 40)
    c.puff(872, 490, 42, variant=1)

    draw_torn_cushion_front(c)
    draw_dog(c)
    draw_spill(c)

    # A puff perched on his head like a hat he has not noticed, one on an ear.
    c.puff(438, 202, 34, variant=1)
    c.puff(664, 270, 22)
    c.puff(584, 442, 15, variant=1)

    # Stuffing drifted across the floor and rug.
    for cx, cy, r, v in ((196, 924, 58, 0), (822, 918, 52, 1), (512, 922, 46, 0),
                         (348, 956, 38, 1), (684, 952, 44, 0), (112, 856, 34, 1),
                         (914, 850, 36, 0)):
        c.puff(cx, cy, r, variant=v)

    # Fluff still floating in the air from the explosion.
    for cx, cy, r, v in ((176, 322, 26, 0), (262, 196, 18, 1), (842, 286, 28, 1),
                         (902, 404, 20, 0), (128, 470, 18, 1), (748, 128, 16, 0),
                         (340, 104, 14, 1), (660, 76, 20, 0)):
        c.puff(cx, cy, r, variant=v)
    for cx, cy, rx, ry, ang in ((226, 420, 26, 13, -30), (796, 430, 28, 14, 24),
                                (300, 300, 22, 11, 40), (716, 330, 24, 12, -38),
                                (470, 120, 24, 12, 18), (586, 150, 20, 10, -22)):
        c.fluff_bit(cx, cy, rx, ry, ang)


def write_png(path, pixels):
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw += pixels[y * stride:(y + 1) * stride]
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    canvas = Canvas()
    draw_scene(canvas)
    write_png(os.path.join(out_dir, "entry.png"), canvas.downsample())


if __name__ == "__main__":
    main()
