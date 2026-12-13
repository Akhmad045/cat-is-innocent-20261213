#!/usr/bin/env python3
"""The Tree Fell. The Star Stayed.

A pure-stdlib drawing program. It renders one square picture of a very
serene orange cat sitting beside a toppled Christmas tree, with the
tree's gold star sitting crooked on the cat's head and a strand of
tinsel trailing from the cat's neck back to the fallen branches.

No image assets, no third-party libraries: a tiny supersampled
rasterizer (filled polygons, ellipses, thick strokes) draws the scene
into a pixel buffer, which is then encoded as a PNG with zlib/struct.
"""

import math
import os
import struct
import zlib

# ---------------------------------------------------------------- canvas

WIDTH = 1024
HEIGHT = 1024
SS = 2  # supersampling factor, averaged down for smooth edges


class Canvas:
    """An RGB pixel buffer drawn in final-image coordinates."""

    def __init__(self, width, height, scale):
        self.w = width * scale
        self.h = height * scale
        self.s = scale
        self.buf = bytearray(self.w * self.h * 3)

    def _span(self, y, x0, x1, color):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        start = (y * self.w + x0) * 3
        self.buf[start:start + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def fill_all(self, color):
        self.buf[:] = bytes(color) * (self.w * self.h)

    def rect(self, x, y, w, h, color):
        x0, x1 = int(x * self.s), int((x + w) * self.s) - 1
        for yy in range(int(y * self.s), int((y + h) * self.s)):
            self._span(yy, x0, x1, color)

    def ellipse(self, cx, cy, rx, ry, color):
        cx, cy, rx, ry = cx * self.s, cy * self.s, rx * self.s, ry * self.s
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            t = (yy - cy) / ry
            if abs(t) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            self._span(yy, int(cx - dx), int(cx + dx), color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def polygon(self, points, color):
        pts = [(x * self.s, y * self.s) for x, y in points]
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            scan = yy + 0.5
            nodes = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= scan < y2) or (y2 <= scan < y1):
                    nodes.append(x1 + (scan - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(yy, int(nodes[i]), int(nodes[i + 1]), color)

    def rotated_ellipse(self, cx, cy, rx, ry, angle_deg, color):
        a = math.radians(angle_deg)
        ca, sa = math.cos(a), math.sin(a)
        pts = []
        for i in range(72):
            t = 2.0 * math.pi * i / 72
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + ex * ca - ey * sa, cy + ex * sa + ey * ca))
        self.polygon(pts, color)

    def rounded_rect(self, x, y, w, h, r, color):
        self.rect(x + r, y, w - 2 * r, h, color)
        self.rect(x, y + r, w, h - 2 * r, color)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.circle(cx, cy, r, color)

    def thick_line(self, points, width, color):
        r = width / 2.0
        for i in range(len(points) - 1):
            x1, y1 = points[i]
            x2, y2 = points[i + 1]
            steps = max(2, int(math.hypot(x2 - x1, y2 - y1) / max(1.0, r * 0.6)))
            for k in range(steps + 1):
                t = k / steps
                self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, color)

    def arc(self, cx, cy, rx, ry, start_deg, end_deg, width, color):
        steps = max(8, int(abs(end_deg - start_deg) / 3))
        pts = []
        for k in range(steps + 1):
            a = math.radians(start_deg + (end_deg - start_deg) * k / steps)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.thick_line(pts, width, color)

    def star(self, cx, cy, r_out, r_in, angle_deg, color):
        pts = []
        for i in range(10):
            r = r_out if i % 2 == 0 else r_in
            a = math.radians(angle_deg + i * 36)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        self.polygon(pts, color)

    def sparkle(self, cx, cy, r, color):
        pts = [(cx, cy - r), (cx + r * 0.22, cy - r * 0.22),
               (cx + r, cy), (cx + r * 0.22, cy + r * 0.22),
               (cx, cy + r), (cx - r * 0.22, cy + r * 0.22),
               (cx - r, cy), (cx - r * 0.22, cy - r * 0.22)]
        self.polygon(pts, color)

    def downsample(self):
        """Average each SS x SS block down to one final pixel."""
        out = bytearray(WIDTH * HEIGHT * 3)
        s = self.s
        area = s * s
        for y in range(HEIGHT):
            for x in range(WIDTH):
                r = g = b = 0
                for dy in range(s):
                    base = ((y * s + dy) * self.w + x * s) * 3
                    for dx in range(s):
                        i = base + dx * 3
                        r += self.buf[i]
                        g += self.buf[i + 1]
                        b += self.buf[i + 2]
                o = (y * WIDTH + x) * 3
                out[o] = r // area
                out[o + 1] = g // area
                out[o + 2] = b // area
        return bytes(out)


# ---------------------------------------------------------------- palette

WALL = (18, 63, 75)          # deep teal
WALL_DARK = (13, 48, 58)
FLOOR = (146, 84, 44)        # warm wood
FLOOR_LINE = (118, 64, 33)
RUG = (238, 220, 183)        # cream
RUG_RING = (196, 74, 62)     # muted red
SHADOW = (10, 38, 46)
FLOOR_SHADOW = (122, 68, 36)

CAT = (242, 140, 40)         # confident orange
CAT_DARK = (214, 108, 24)
CAT_DEEP = (184, 84, 18)
CAT_CREAM = (255, 238, 214)
CAT_PINK = (244, 130, 140)
INK = (43, 30, 24)

TREE = (34, 120, 70)
TREE_DARK = (24, 92, 52)
TREE_DEEP = (16, 68, 40)
TREE_LIGHT = (62, 158, 92)
TRUNK = (110, 70, 40)
TRUNK_DARK = (86, 52, 28)

GOLD = (250, 197, 48)
GOLD_DARK = (214, 152, 20)
GOLD_LIGHT = (255, 224, 110)
RED = (214, 48, 49)
BLUE = (52, 110, 196)
SILVER = (226, 232, 238)
TINSEL = (255, 210, 84)


# ---------------------------------------------------------------- scene

def draw_room(c):
    c.fill_all(WALL)
    # subtle wall panels
    for x in range(64, WIDTH, 170):
        c.rect(x, 0, 5, 700, WALL_DARK)
    # skirting board and floor
    c.rect(0, 688, WIDTH, 16, WALL_DARK)
    c.rect(0, 704, WIDTH, HEIGHT - 704, FLOOR)
    for y in (764, 828, 892, 956):
        c.rect(0, y, WIDTH, 5, FLOOR_LINE)
    for x, y in ((180, 704), (560, 764), (860, 704), (300, 828),
                 (700, 892), (120, 892), (940, 828), (460, 956)):
        c.rect(x, y, 5, 60, FLOOR_LINE)
    # big oval rug under the whole crime scene
    c.ellipse(500, 896, 470, 108, RUG_RING)
    c.ellipse(500, 896, 438, 94, RUG)
    c.ellipse(500, 896, 360, 72, (246, 231, 199))


def draw_garland(c):
    # a swag of lights across the top, one bulb dangling lower (aftermath)
    pts = []
    for x in range(-20, WIDTH + 21, 16):
        y = 36 + 54 * math.sin(math.pi * (x % 512) / 512)
        pts.append((x, y))
    c.thick_line(pts, 5, TREE_DEEP)
    bulb_colors = [RED, GOLD, BLUE, (240, 120, 170), (90, 200, 150)]
    for i, x in enumerate(range(40, WIDTH, 86)):
        y = 36 + 54 * math.sin(math.pi * (x % 512) / 512)
        c.circle(x, y + 16, 13, bulb_colors[i % len(bulb_colors)])
        c.circle(x - 4, y + 11, 4, (255, 255, 255))
    # the one that got pulled loose, hanging by its cord
    c.thick_line([(858, 78), (866, 128), (862, 168)], 4, TREE_DEEP)
    c.circle(862, 186, 15, RED)
    c.circle(857, 180, 5, (255, 255, 255))


def draw_fallen_tree(c):
    """The tree lies on its side: trunk at lower-left, tip toward the cat."""
    # ground shadow
    c.rotated_ellipse(330, 872, 330, 52, -8, FLOOR_SHADOW)
    # trunk, sticking out at the lower-left, cut end visible
    c.polygon([(36, 796), (150, 742), (196, 800), (84, 862)], TRUNK)
    c.rotated_ellipse(60, 830, 34, 44, 32, (196, 150, 98))
    c.rotated_ellipse(60, 830, 20, 28, 32, (222, 182, 128))
    c.thick_line([(96, 806), (168, 762)], 7, TRUNK_DARK)
    # toppled stand, one leg in the air
    c.thick_line([(120, 848), (58, 916)], 16, (70, 74, 82))
    c.thick_line([(120, 848), (196, 912)], 16, (70, 74, 82))
    c.thick_line([(120, 848), (96, 756)], 16, (88, 94, 104))
    c.circle(120, 848, 20, (52, 56, 64))
    # layered foliage tiers along the fallen axis: the trunk end sits at
    # lower-left and the tip points up-right, straight at the suspect.
    # Each tier is a triangle whose base is perpendicular to the axis,
    # so the whole silhouette reads as a Christmas tree lying on its side.
    axis = (0.92, -0.39)     # unit vector, trunk -> tip
    perp = (0.39, 0.92)      # unit vector across the tree
    origin = (110, 806)
    tiers = [
        # (distance along axis, half width, tier length, colour)
        (0, 188, 216, TREE_DEEP),
        (82, 168, 206, TREE_DARK),
        (164, 146, 196, TREE),
        (244, 122, 184, TREE_DARK),
        (320, 96, 170, TREE),
        (392, 66, 152, TREE_LIGHT),
    ]
    for dist, hw, length, colour in tiers:
        cx = origin[0] + axis[0] * dist
        cy = origin[1] + axis[1] * dist
        # dark rim first, then the tier itself, so layers stay distinct
        for grow, fill in ((7, TREE_DEEP), (0, colour)):
            w = hw + grow
            base_a = (cx - perp[0] * w, cy - perp[1] * w)
            base_b = (cx + perp[0] * w, cy + perp[1] * w)
            apex = (cx + axis[0] * (length + grow), cy + axis[1] * (length + grow))
            c.polygon([base_a, apex, base_b], fill)
    # string of lights still wound around the fallen branches
    light_pts = [(150, 700), (226, 764), (292, 676), (366, 726),
                 (428, 640), (494, 676), (540, 606), (592, 624)]
    c.thick_line(light_pts, 5, (30, 60, 40))
    bulb_colors = [RED, GOLD, BLUE, (240, 120, 170)]
    for i, (x, y) in enumerate(light_pts):
        c.circle(x, y + 12, 12, bulb_colors[i % len(bulb_colors)])
        c.circle(x - 4, y + 8, 4, (255, 255, 255))
    # baubles still hanging on, plus a few that rolled away
    baubles = [(208, 822, RED), (330, 768, GOLD), (452, 700, BLUE),
               (272, 706, BLUE), (398, 660, RED), (516, 640, GOLD)]
    for x, y, colour in baubles:
        c.circle(x, y, 21, colour)
        c.circle(x - 7, y - 7, 6, (255, 255, 255))
        c.rect(x - 5, y - 27, 10, 9, GOLD_DARK)
    rolled = [(150, 934, RED), (286, 962, BLUE), (428, 936, GOLD),
              (556, 966, RED), (664, 940, BLUE)]
    for x, y, colour in rolled:
        c.ellipse(x, y + 20, 24, 7, FLOOR_SHADOW)
        c.circle(x, y, 22, colour)
        c.circle(x - 7, y - 7, 6, (255, 255, 255))
    # a candy cane that escaped
    c.arc(724, 918, 26, 26, 180, 360, 15, (255, 255, 255))
    c.thick_line([(750, 918), (750, 972)], 15, (255, 255, 255))
    c.thick_line([(706, 900), (724, 884)], 8, RED)
    c.thick_line([(736, 896), (752, 908)], 8, RED)
    c.thick_line([(742, 940), (758, 950)], 8, RED)


def draw_tinsel(c):
    """One gold strand: from the tree, across the floor, up to the neck."""
    pts = []
    for k in range(41):
        t = k / 40
        x = 486 + (668 - 486) * t
        y = 648 + (616 - 648) * t + 40 * math.sin(t * math.pi * 2.2)
        pts.append((x, y))
    c.thick_line(pts, 9, GOLD_DARK)
    c.thick_line(pts, 5, TINSEL)
    for x, y in pts[::3]:
        c.sparkle(x, y, 11, GOLD_LIGHT)
    # a loop of it still draped around the cat's neck, like a scarf
    c.arc(742, 566, 104, 66, 15, 175, 13, GOLD_DARK)
    c.arc(742, 566, 104, 66, 15, 175, 7, TINSEL)
    for a in range(30, 170, 24):
        rad = math.radians(a)
        c.sparkle(742 + 104 * math.cos(rad), 566 + 66 * math.sin(rad), 12, GOLD_LIGHT)


def draw_cat(c):
    """The suspect: sitting up straight, eyes closed, paws together."""
    # ground shadow
    c.ellipse(756, 946, 216, 40, FLOOR_SHADOW)
    # tail curling around the front, striped, tip resting by the paws
    tail = [(884, 900), (946, 862), (962, 792)]
    c.thick_line(tail, 58, CAT)
    c.thick_line([(940, 828), (958, 796)], 60, CAT_DARK)
    c.circle(962, 788, 29, CAT_DARK)
    front_tail = [(612, 922), (700, 952), (806, 952), (884, 918)]
    c.thick_line(front_tail, 54, CAT)
    for x in (676, 756, 836):
        c.thick_line([(x, 928), (x + 8, 962)], 20, CAT_DARK)
    # body: a calm pear shape
    c.ellipse(752, 726, 188, 228, CAT)
    c.ellipse(836, 736, 104, 206, CAT_DARK)      # shaded side
    c.ellipse(752, 726, 188, 228, CAT)           # restore lit side
    c.rotated_ellipse(872, 740, 62, 178, 8, CAT_DARK)
    # haunches
    c.ellipse(606, 856, 86, 104, CAT)
    c.ellipse(898, 856, 86, 104, CAT)
    c.rotated_ellipse(920, 856, 44, 92, -10, (232, 124, 32))
    # cream chest bib
    c.ellipse(746, 742, 104, 168, CAT_CREAM)
    c.ellipse(746, 640, 92, 84, CAT_CREAM)
    # body stripes peeking at the sides
    for y in (684, 756):
        c.thick_line([(584, y), (622, y + 12)], 13, CAT_DARK)
        c.thick_line([(920, y), (882, y + 12)], 13, CAT_DEEP)
    # front legs straight down, paws together like a choir singer
    c.rounded_rect(688, 742, 56, 196, 28, CAT)
    c.rounded_rect(752, 742, 56, 196, 28, CAT)
    c.rounded_rect(752, 742, 56, 196, 28, CAT)
    c.rotated_ellipse(796, 840, 18, 92, 0, CAT_DARK)
    for x in (716, 780):
        c.ellipse(x, 940, 34, 24, CAT_CREAM)
        c.thick_line([(x - 13, 928), (x - 13, 948)], 5, CAT_DARK)
        c.thick_line([(x + 13, 928), (x + 13, 948)], 5, CAT_DARK)
    # ears, tall and unbothered
    c.polygon([(612, 372), (636, 196), (736, 300)], CAT)
    c.polygon([(892, 372), (868, 196), (768, 300)], CAT)
    c.polygon([(640, 340), (652, 242), (712, 304)], CAT_PINK)
    c.polygon([(864, 340), (852, 242), (792, 304)], CAT_PINK)
    # head: big and round
    c.circle(752, 428, 178, CAT)
    c.rotated_ellipse(884, 448, 62, 142, 12, CAT_DARK)
    c.circle(752, 428, 178, CAT)
    c.rotated_ellipse(896, 456, 36, 112, 14, (232, 124, 32))
    # forehead stripes
    for x, tilt in ((700, -8), (752, 0), (804, 8)):
        c.thick_line([(x, 262), (x + tilt, 322)], 17, CAT_DARK)
    # cream muzzle
    c.ellipse(752, 512, 104, 74, CAT_CREAM)
    # eyes closed in perfect innocence: two serene downward arcs
    c.arc(672, 428, 46, 34, 15, 165, 13, INK)
    c.arc(832, 428, 46, 34, 15, 165, 13, INK)
    # raised, blameless brows
    c.arc(672, 388, 40, 26, 200, 340, 9, CAT_DEEP)
    c.arc(832, 388, 40, 26, 200, 340, 9, CAT_DEEP)
    # nose and a tiny, satisfied mouth
    c.polygon([(728, 492), (776, 492), (752, 520)], CAT_PINK)
    c.arc(728, 516, 26, 20, 0, 130, 8, INK)
    c.arc(776, 516, 26, 20, 50, 180, 8, INK)
    # blush
    c.ellipse(622, 500, 34, 20, (248, 166, 130))
    c.ellipse(882, 500, 34, 20, (248, 166, 130))
    # whiskers, one of them bent from the incident
    for dy, bend in ((-16, 0), (4, 0), (24, 26)):
        c.thick_line([(648, 500 + dy), (540, 488 + dy), (452, 492 + dy + bend)], 6, SILVER)
        c.thick_line([(856, 500 + dy), (954, 488 + dy), (1010, 484 + dy)], 6, SILVER)


def draw_star_on_head(c):
    """The tree topper, now worn at a jaunty, incriminating angle."""
    c.star(742, 196, 104, 44, -102, GOLD_DARK)   # rim
    c.star(742, 190, 96, 40, -102, GOLD)         # face
    c.star(728, 176, 52, 22, -102, GOLD_LIGHT)   # highlight facet
    c.circle(742, 192, 15, GOLD_DARK)
    c.sparkle(636, 116, 30, GOLD_LIGHT)
    c.sparkle(856, 140, 22, GOLD_LIGHT)
    c.sparkle(820, 84, 16, (255, 255, 255))


def draw_scene():
    c = Canvas(WIDTH, HEIGHT, SS)
    draw_room(c)
    draw_garland(c)
    draw_fallen_tree(c)
    draw_cat(c)
    draw_tinsel(c)
    draw_star_on_head(c)
    return c.downsample()


# ---------------------------------------------------------------- png out

def encode_png(pixels):
    raw = bytearray()
    stride = WIDTH * 3
    for y in range(HEIGHT):
        raw.append(0)  # filter type: none
        raw.extend(pixels[y * stride:(y + 1) * stride])

    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(
            ">I", zlib.crc32(body) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", WIDTH, HEIGHT, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    pixels = draw_scene()
    png = encode_png(pixels)
    assert WIDTH <= 1024 and HEIGHT <= 1024, "image too large"
    assert len(png) <= 1024 * 1024, "png over 1 MiB"
    os.makedirs("/output", exist_ok=True)
    with open("/output/entry.png", "wb") as fh:
        fh.write(png)
    print(f"wrote /output/entry.png {WIDTH}x{HEIGHT} {len(png)} bytes")


if __name__ == "__main__":
    main()
