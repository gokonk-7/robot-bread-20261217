#!/usr/bin/env python3
"""One Image: A Friendly Robot Trying to Bake Bread (make.fun entry).

Draws one square 1024x1024 picture with Pillow only: a tiny, earnest
kitchen robot, dusted head to toe in flour, proudly hoisting a
hilariously lopsided sourdough loaf that is bigger than he is.  The
comic idea is a single glance: the loaf's giant right bulge tips the
little baker backwards onto one tiptoe, chef hat sliding, steam curling
into a heart above the crust, while a tipped-over flour sack explains
the white footprints at his feet.

Everything is procedural and deterministic (a fixed seed for the flour
speckles, no network, no clock, no input files).  The scene is painted
at twice the final size and downscaled once, so every edge stays smooth
and the PNG lands well under the 1 MiB gate.
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PIL import Image, ImageDraw, ImageFilter

S = 2  # supersampling factor; the canvas is 2048 and ships as 1024
W = H = 1024 * S

# Palette: warm bakery cream, teal enamel, golden crust.
WALL_TOP = (255, 244, 218)
WALL_BOT = (252, 224, 178)
TILE = (168, 216, 205)
TILE_LINE = (140, 196, 183)
WOOD = (176, 112, 64)
WOOD_DARK = (140, 84, 46)
CREAM = (255, 248, 235)
ENAMEL = (94, 184, 172)
ENAMEL_DARK = (62, 146, 136)
ENAMEL_LIGHT = (150, 219, 206)
FACE = (38, 52, 66)
CHEEK = (255, 150, 140)
CRUST = (214, 138, 62)
CRUST_DARK = (176, 98, 40)
CRUST_LIGHT = (240, 178, 96)
CRUMB = (252, 226, 170)
FLOUR = (255, 252, 246)
RED = (226, 84, 72)
YELLOW = (250, 196, 72)
INK = (74, 52, 40)


def box(x0, y0, x1, y1):
    return [x0 * S, y0 * S, x1 * S, y1 * S]


def pts(coords):
    return [(x * S, y * S) for x, y in coords]


def lerp(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def vertical_gradient(img, top, bottom, y0=0, y1=1024):
    d = ImageDraw.Draw(img)
    for y in range(y0, y1):
        d.line([(0, y * S), (W, y * S + S)], fill=lerp(top, bottom, (y - y0) / max(1, y1 - y0)), width=S)


def blob(d, cx, cy, rx, ry, fill, outline=None, width=1):
    d.ellipse(box(cx - rx, cy - ry, cx + rx, cy + ry), fill=fill,
              outline=outline, width=width * S if outline else 1)


def shadow(img, cx, cy, rx, ry, alpha=70):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse(box(cx - rx, cy - ry, cx + rx, cy + ry), fill=(90, 50, 20, alpha))
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(10 * S)))


def thick_line(d, coords, fill, width):
    d.line(pts(coords), fill=fill, width=width * S, joint="curve")
    for x, y in (coords[0], coords[-1]):
        r = width / 2
        blob(d, x, y, r, r, fill)


def draw_background(img):
    vertical_gradient(img, WALL_TOP, WALL_BOT, 0, 800)
    d = ImageDraw.Draw(img, "RGBA")
    # Soft morning window, upper left, with a sun disc and muntins.
    d.rounded_rectangle(box(56, 64, 330, 420), radius=110 * S, fill=(255, 246, 214, 255))
    d.rounded_rectangle(box(56, 64, 330, 420), radius=110 * S, outline=(196, 138, 84, 255), width=10 * S)
    blob(d, 150, 170, 52, 52, (255, 214, 110, 255))
    thick_line(d, [(193, 70), (193, 414)], (196, 138, 84, 255), 8)
    thick_line(d, [(62, 244), (324, 244)], (196, 138, 84, 255), 8)
    # Light spilling diagonally from the window.
    # Hanging lamp, upper right.
    thick_line(d, [(880, 0), (880, 108)], INK, 6)
    d.polygon(pts([(806, 196), (954, 196), (912, 104), (848, 104)]), fill=RED + (255,))
    blob(d, 880, 202, 22, 14, YELLOW + (255,))
    # Teal tile backsplash behind the counter.
    d.rectangle(box(0, 640, 1024, 812), fill=TILE + (255,))
    for x in range(0, 1025, 128):
        thick_line(d, [(x, 640), (x, 812)], TILE_LINE + (255,), 4)
    thick_line(d, [(0, 726), (1024, 726)], TILE_LINE + (255,), 4)
    # Wooden counter the little baker stands on.
    d.rectangle(box(0, 800, 1024, 1024), fill=WOOD + (255,))
    d.rectangle(box(0, 800, 1024, 830), fill=WOOD_DARK + (255,))
    for y, a in ((880, 90), (946, 70), (1002, 90)):
        thick_line(d, [(0, y), (1024, y)], WOOD_DARK + (a,), 5)
    for cx, cy, rx in ((180, 912, 90), (760, 972, 130), (520, 856, 70)):
        d.arc(box(cx - rx, cy - 16, cx + rx, cy + 16), 8, 172, fill=WOOD_DARK + (110,), width=4 * S)


def loaf_outline():
    """The lopsided loaf: a slumped left tip, one giant right bulge.

    A Catmull-Rom spline through hand-placed control points keeps the
    silhouette organic: the crown climbs steeply into the bulge, then
    falls away to a small drooping end that never quite rose, and the
    bottom sags in the middle under the loaf's own weight.
    """
    ctrl = [(248, 384), (295, 324), (395, 280), (515, 234), (670, 170),
            (772, 214), (848, 300), (854, 400), (798, 454), (658, 480),
            (500, 488), (362, 472), (272, 438)]
    coords = []
    n = len(ctrl)
    for i in range(n):
        p0, p1, p2, p3 = ctrl[i - 1], ctrl[i], ctrl[(i + 1) % n], ctrl[(i + 2) % n]
        for j in range(14):
            t = j / 14
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t +
                       (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 +
                       (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t +
                       (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 +
                       (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            coords.append((x, y))
    return coords


def draw_loaf(img):
    d = ImageDraw.Draw(img, "RGBA")
    outline = loaf_outline()
    d.polygon(pts(outline), fill=CRUST + (255,))
    # Shading: a deep golden belly under the bulge, a pale slumped tip,
    # and a bright sweep of light across the crown.
    blob(d, 690, 408, 150, 62, (196, 116, 48, 255))
    blob(d, 470, 440, 170, 44, (202, 124, 54, 255))
    blob(d, 322, 372, 58, 74, (233, 178, 112, 255))
    blob(d, 660, 268, 150, 84, CRUST_LIGHT + (255,))
    blob(d, 606, 240, 104, 52, (246, 196, 118, 255))
    blob(d, 452, 292, 92, 48, (238, 182, 104, 255))
    # Scoring slashes: three pale ears opening along the crown, each
    # with a toasted lip so they read as cuts, not stickers.
    for cx, cy, ang, ln in ((408, 306, -20, 104), (548, 260, -26, 128), (700, 246, -32, 112)):
        dx, dy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        px, py = -dy, dx
        lip = [(cx - dx * ln / 2, cy - dy * ln / 2 + 13),
               (cx + px * 20, cy + py * 20 + 13),
               (cx + dx * ln / 2, cy + dy * ln / 2 + 13),
               (cx - px * 12, cy - py * 12 + 13)]
        d.polygon(pts(lip), fill=CRUST_DARK + (255,))
        slash = [(cx - dx * ln / 2, cy - dy * ln / 2),
                 (cx + px * 21, cy + py * 21),
                 (cx + dx * ln / 2, cy + dy * ln / 2),
                 (cx - px * 13, cy - py * 13)]
        d.polygon(pts(slash), fill=CRUMB + (255,))
        thick_line(d, [(cx - dx * ln / 3, cy - dy * ln / 3),
                       (cx + dx * ln / 3, cy + dy * ln / 3)], (240, 206, 150, 255), 7)
    # Toasted speckles across the crust.
    rng = random.Random(20261217)
    for _ in range(110):
        x = rng.uniform(290, 830)
        y = rng.uniform(215, 465)
        if y > 175 + 0.22 * abs(x - 680):
            r = rng.uniform(2, 6)
            blob(d, x, y, r, r * 0.7, (150, 84, 34, 255))
    # A light flour dusting in small drifts, kept off the slashes.
    for cx, cy in ((486, 318), (628, 300), (352, 330), (760, 322)):
        for dx, dy, rx in ((-26, 4, 24), (0, -4, 30), (28, 5, 22)):
            blob(d, cx + dx, cy + dy, rx, 6, (250, 238, 214, 255))
    # Outline last so the silhouette stays crisp against the wall.
    d.line(pts(outline + [outline[0]]), fill=(150, 84, 34, 255), width=7 * S, joint="curve")
    # Steam curls rising off the crust, the middle one a small heart.
    for cx, base, top in ((430, 248, 150), (786, 236, 128)):
        curl = [(cx + 24 * math.sin(t * 2.6), base - t * (base - top)) for t in
                (i / 20 for i in range(21))]
        thick_line(d, curl, (232, 238, 244, 255), 9)
    hx, hy, hs = 606, 122, 36
    heart = []
    for i in range(41):
        t = 2 * math.pi * i / 40
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        heart.append((hx + x * hs / 16, hy - y * hs / 16))
    d.polygon(pts(heart), fill=(244, 138, 138, 255))


def draw_robot(img):
    d = ImageDraw.Draw(img, "RGBA")
    shadow(img, 452, 936, 210, 34, 80)
    d = ImageDraw.Draw(img, "RGBA")

    # Legs: one planted, one kicked up as the loaf tips him backwards.
    thick_line(d, [(452, 836), (438, 916)], ENAMEL_DARK + (255,), 34)
    blob(d, 430, 930, 52, 20, RED + (255,))          # planted shoe
    thick_line(d, [(512, 830), (592, 884)], ENAMEL_DARK + (255,), 34)
    blob(d, 612, 892, 50, 20, RED + (255,))          # kicked-up shoe
    blob(d, 430, 922, 52, 12, FLOUR + (220,))        # flour on both shoes
    blob(d, 612, 884, 50, 12, FLOUR + (220,))

    # Arms stretched straight up, hands flat under the loaf's weight.
    thick_line(d, [(398, 700), (326, 580), (306, 472)], ENAMEL + (255,), 40)
    thick_line(d, [(548, 696), (648, 580), (712, 486)], ENAMEL + (255,), 40)
    for cx, cy in ((304, 464), (716, 478)):          # mitten hands
        blob(d, cx, cy, 34, 26, CREAM + (255,), outline=ENAMEL_DARK + (255,), width=5)
        blob(d, cx - 8, cy - 12, 20, 10, FLOUR + (235,))

    # Round enamel body leaning back, belly badge like an oven dial.
    d.rounded_rectangle(box(368, 640, 584, 856), radius=96 * S, fill=ENAMEL + (255,),
                        outline=ENAMEL_DARK + (255,), width=7 * S)
    blob(d, 476, 758, 76, 70, CREAM + (255,))
    d.arc(box(428, 712, 524, 804), 180, 360, fill=ENAMEL_DARK + (255,), width=6 * S)
    thick_line(d, [(476, 758), (508, 726)], RED + (255,), 8)   # dial needle: DONE!
    blob(d, 476, 758, 11, 11, INK + (255,))
    for ang in (200, 245, 290, 335):
        x = 476 + 40 * math.cos(math.radians(ang))
        y = 758 + 40 * math.sin(math.radians(ang))
        blob(d, x, y, 5, 5, ENAMEL_DARK + (255,))
    # Apron strings and a flour handprint on the belly.
    blob(d, 420, 806, 26, 20, FLOUR + (200,))
    for dx, dy in ((-22, -16), (-8, -24), (8, -24), (22, -14)):
        blob(d, 420 + dx, 806 + dy, 7, 11, FLOUR + (200,))

    # Head: a friendly dome with a dark face screen.
    blob(d, 372, 596, 22, 34, YELLOW + (255,))       # ear caps
    blob(d, 580, 596, 22, 34, YELLOW + (255,))
    d.rounded_rectangle(box(366, 472, 586, 668), radius=92 * S, fill=ENAMEL_LIGHT + (255,),
                        outline=ENAMEL_DARK + (255,), width=7 * S)
    d.rounded_rectangle(box(392, 500, 560, 642), radius=66 * S, fill=FACE + (255,))
    # Eyes looking up at the loaf, huge and proud.
    for cx in (446, 510):
        blob(d, cx, 562, 27, 34, (255, 255, 255, 255))
        blob(d, cx + 3, 550, 14, 18, (30, 40, 54, 255))
        blob(d, cx + 8, 542, 6, 8, (255, 255, 255, 255))
        d.arc(box(cx - 30, 516, cx + 30, 556), 200, 330, fill=FACE + (255,), width=7 * S)
    # Open, delighted smile with a little tongue.
    d.pieslice(box(440, 576, 516, 650), 8, 172, fill=(255, 255, 255, 255))
    d.pieslice(box(456, 604, 500, 646), 0, 180, fill=(255, 140, 150, 255))
    blob(d, 420, 604, 22, 13, CHEEK + (220,))        # blush
    blob(d, 536, 604, 22, 13, CHEEK + (220,))
    # Flour dusted across the face screen and dome.
    blob(d, 420, 522, 30, 14, FLOUR + (215,))
    blob(d, 538, 626, 24, 12, FLOUR + (200,))
    blob(d, 476, 486, 58, 18, FLOUR + (225,))

    # Chef hat sliding sideways off the dome, one puff flopped over.
    hat = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    hd = ImageDraw.Draw(hat)
    for cx, cy, rx, ry in ((420, 452, 58, 48), (486, 424, 66, 56), (548, 456, 52, 44)):
        blob(hd, cx, cy, rx, ry, FLOUR + (255,))
    hd.rounded_rectangle(box(398, 452, 574, 512), radius=24 * S, fill=(244, 238, 226, 255))
    thick_line(hd, [(398, 500), (574, 500)], (214, 202, 182, 255), 6)
    blob(hd, 500, 470, 40, 16, (255, 255, 255, 255))
    hat = hat.rotate(13, resample=Image.BICUBIC, center=(486 * S, 470 * S))
    img.alpha_composite(hat)
    # Antenna poking out beside the hat, tipped with a cherry-red light.
    d = ImageDraw.Draw(img, "RGBA")
    thick_line(d, [(560, 486), (618, 420)], ENAMEL_DARK + (255,), 9)
    blob(d, 626, 412, 17, 17, RED + (255,))
    blob(d, 620, 406, 6, 6, (255, 255, 255, 230))


def draw_foreground(img):
    d = ImageDraw.Draw(img, "RGBA")
    # Tipped flour sack at his feet, spilling a white puddle.
    shadow(img, 196, 952, 150, 26, 70)
    d = ImageDraw.Draw(img, "RGBA")
    blob(d, 250, 944, 150, 30, FLOUR + (245,))
    d.rounded_rectangle(box(92, 812, 288, 956), radius=42 * S, fill=(238, 220, 190, 255))
    d.polygon(pts([(96, 952), (120, 830), (196, 796), (262, 848), (282, 952)]),
              fill=(238, 220, 190, 255))
    d.polygon(pts([(120, 830), (196, 796), (262, 848), (226, 872), (150, 866)]),
              fill=(222, 198, 164, 255))
    blob(d, 196, 838, 44, 20, FLOUR + (255,))
    d.rounded_rectangle(box(140, 884, 238, 934), radius=12 * S, outline=RED + (255,), width=6 * S)
    thick_line(d, [(189, 928), (189, 892)], WOOD_DARK + (255,), 5)  # wheat badge
    for dy in (898, 910, 922):
        blob(d, 178, dy, 11, 6, YELLOW + (255,))
        blob(d, 200, dy, 11, 6, YELLOW + (255,))
    # White footprints wandering from the sack to the baker.
    for cx, cy, ang in ((336, 966, -14), (398, 946, 12), (344, 918, -10)):
        fp = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        fd = ImageDraw.Draw(fp)
        blob(fd, cx, cy, 24, 11, FLOUR + (255,))
        blob(fd, cx + 4, cy + 18, 15, 8, FLOUR + (255,))
        img.alpha_composite(fp.rotate(ang, resample=Image.BICUBIC, center=(cx * S, cy * S)))
    d = ImageDraw.Draw(img, "RGBA")
    # A wooden spoon and one brave egg, small witnesses on the counter.
    thick_line(d, [(812, 944), (902, 884)], WOOD_DARK + (255,), 16)
    blob(d, 922, 872, 34, 24, (196, 138, 84, 255))
    blob(d, 922, 868, 24, 15, (222, 172, 112, 255))
    blob(d, 742, 930, 30, 38, CREAM + (255,), outline=(214, 196, 170, 255), width=4)
    blob(d, 732, 916, 10, 14, (255, 255, 255, 220))
    # One strain droplet flying off the hat sells the weight.
    d.polygon(pts([(282, 330), (264, 368), (300, 368)]), fill=(140, 200, 235, 255))
    blob(d, 282, 370, 18, 14, (140, 200, 235, 255))
    # Flour sparkles drifting in the window light.
    rng = random.Random(7)
    for _ in range(46):
        x, y = rng.uniform(120, 920), rng.uniform(120, 780)
        r = rng.uniform(2.5, 6)
        blob(d, x, y, r, r, (255, 255, 255, rng.randint(90, 190)))


def render():
    img = Image.new("RGBA", (W, H), WALL_TOP + (255,))
    draw_background(img)
    draw_loaf(img)       # loaf first: the robot's hands grip it from below
    draw_robot(img)
    draw_foreground(img)
    return img.convert("RGB").resize((1024, 1024), Image.LANCZOS)


def main():
    out_dir = os.environ.get("OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    image = render()
    image.save(path, format="PNG", optimize=True)
    size = os.path.getsize(path)
    assert image.size == (1024, 1024), image.size
    assert size <= 1_048_576, size
    print(f"wrote {path}: 1024x1024 PNG, {size} bytes")


if __name__ == "__main__":
    main()
