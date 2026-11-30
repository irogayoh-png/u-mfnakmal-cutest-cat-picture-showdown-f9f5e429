#!/usr/bin/env python3
"""Cutest Cat Picture Showdown - u-mfnakmal-cutest-cat-picture-showdown-f9f5e429.

A program that draws one AI-generated picture of a cat, procedurally,
with the Python standard library only (struct, zlib, math, os). No
external image model, no downloaded picture, no copied image: every
pixel is drawn by this file.

Two moods, chosen with CAT_MODE (default: aman):
  aman  - a tiny orange kitten fast asleep, curled in her favourite
          cardboard box, paws draped over the rim.
  gahar - the same kitten caught mid-yawn, wedged tight in the box,
          one paw waving, eyes half closed, tongue out.

Writes entry.png (1024x1024, PNG) to $MAKEFUN_OUTPUT_DIR or /output.
"""

import math
import os
import struct
import zlib

W = 1024
H = 1024
MODE = os.environ.get("CAT_MODE", "gahar").strip().lower()

# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    def _off(self, x, y):
        return (y * self.w + x) * 3

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            o = self._off(x, y)
            self.px[o:o + 3] = bytes(c)

    def blend(self, x, y, c, a):
        """Blend colour c over the pixel with alpha a (0..1)."""
        if 0 <= x < self.w and 0 <= y < self.h:
            o = self._off(x, y)
            for i in range(3):
                self.px[o + i] = int(self.px[o + i] * (1 - a) + c[i] * a)

    def hline(self, x0, x1, y, c):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        o = self._off(x0, y)
        self.px[o:o + (x1 - x0 + 1) * 3] = bytes(c) * (x1 - x0 + 1)

    def rect(self, x0, y0, x1, y1, c):
        for y in range(max(0, y0), min(self.h, y1 + 1)):
            self.hline(x0, x1, y, c)

    def ellipse(self, cx, cy, rx, ry, c):
        for y in range(max(0, cy - ry), min(self.h, cy + ry + 1)):
            t = (y - cy) / float(ry)
            if abs(t) > 1:
                continue
            dx = int(rx * math.sqrt(1 - t * t))
            self.hline(cx - dx, cx + dx, y, c)

    def ellipse_alpha(self, cx, cy, rx, ry, c, a):
        for y in range(max(0, cy - ry), min(self.h, cy + ry + 1)):
            t = (y - cy) / float(ry)
            if abs(t) > 1:
                continue
            dx = int(rx * math.sqrt(1 - t * t))
            for x in range(max(0, cx - dx), min(self.w, cx + dx + 1)):
                self.blend(x, y, c, a)

    def circle(self, cx, cy, r, c):
        self.ellipse(cx, cy, r, r, c)

    def disc(self, cx, cy, r, c):
        """Filled circle with a soft edge (two alpha rings)."""
        self.ellipse_alpha(cx, cy, r + 2, r + 2, c, 0.25)
        self.ellipse(cx, cy, r, r, c)

    def triangle(self, p0, p1, p2, c):
        ys = sorted([p0[1], p1[1], p2[1]])
        for y in range(max(0, ys[0]), min(self.h, ys[2] + 1)):
            xs = []
            for a, b in ((p0, p1), (p1, p2), (p2, p0)):
                if a[1] == b[1]:
                    continue
                if min(a[1], b[1]) <= y <= max(a[1], b[1]):
                    t = (y - a[1]) / float(b[1] - a[1])
                    xs.append(a[0] + t * (b[0] - a[0]))
            if len(xs) >= 2:
                self.hline(int(min(xs)), int(max(xs)), y, c)

    def poly(self, pts, c):
        """Scanline fill for a simple polygon."""
        ys = [p[1] for p in pts]
        for y in range(max(0, min(ys)), min(self.h, max(ys) + 1)):
            xs = []
            n = len(pts)
            for i in range(n):
                a, b = pts[i], pts[(i + 1) % n]
                if a[1] == b[1]:
                    continue
                if min(a[1], b[1]) <= y < max(a[1], b[1]):
                    t = (y - a[1]) / float(b[1] - a[1])
                    xs.append(a[0] + t * (b[0] - a[0]))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.hline(int(xs[i]), int(xs[i + 1]), y, c)

    def rrect(self, x0, y0, x1, y1, r, c):
        self.rect(x0 + r, y0, x1 - r, y1, c)
        self.rect(x0, y0 + r, x1, y1 - r, c)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, c)

    def thick_line(self, x0, y0, x1, y1, w, c):
        steps = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        r = max(1, w // 2)
        for i in range(steps + 1):
            t = i / float(steps)
            x = int(x0 + (x1 - x0) * t)
            y = int(y0 + (y1 - y0) * t)
            self.circle(x, y, r, c)

    def arc(self, cx, cy, r, a0, a1, w, c):
        """Arc sampled in degrees (screen coords, y down)."""
        steps = max(8, int(abs(a1 - a0) * r / 14))
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            self.circle(int(cx + r * math.cos(a)),
                        int(cy + r * math.sin(a)), max(1, w // 2), c)

    def vgrad(self, top, bottom):
        for y in range(self.h):
            t = y / float(self.h - 1)
            c = tuple(int(top[i] * (1 - t) + bottom[i] * t) for i in range(3))
            self.hline(0, self.w - 1, y, c)


# ------------------------------------------------------------------- font
# 5x7 pixel font, only the glyphs the captions need.
FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01111", "10000", "10000", "10000", "10000", "10000", "01111"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "I": ("11111", "00100", "00100", "00100", "00100", "00100", "11111"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    ",": ("00000", "00000", "00000", "00000", "00100", "00100", "01000"),
    "-": ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    "!": ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
}


def text_w(s, scale):
    return len(s) * 6 * scale - scale


def draw_text(cv, x, y, s, scale, c):
    cx = x
    for ch in s:
        g = FONT.get(ch, FONT[" "])
        for row in range(7):
            for col in range(5):
                if g[row][col] == "1":
                    cv.rect(cx + col * scale, y + row * scale,
                            cx + col * scale + scale - 1,
                            y + row * scale + scale - 1, c)
        cx += 6 * scale


# ------------------------------------------------------------------ palette
CREAM = (255, 232, 200)
ORANGE = (245, 165, 74)
ORANGE_D = (214, 120, 40)
ORANGE_L = (250, 190, 110)
PINK = (255, 170, 180)
PINK_D = (232, 110, 120)
DARK = (74, 48, 32)
KRAFT = (198, 155, 106)
KRAFT_D = (168, 126, 82)
KRAFT_L = (216, 176, 126)
TAPE = (233, 206, 162)
HEART = (226, 92, 110)
TONGUE = (255, 130, 150)
MOUTH = (120, 60, 50)


def draw_background(cv):
    cv.vgrad((255, 214, 170), (255, 244, 226))
    # soft sun glow, top left
    cv.ellipse_alpha(190, 150, 260, 260, (255, 238, 196), 0.55)
    cv.ellipse_alpha(190, 150, 170, 170, (255, 244, 214), 0.6)
    cv.disc(190, 150, 62, (255, 250, 224))
    # lazy bokeh dots
    for (x, y, r, a) in ((880, 130, 34, 0.30), (930, 260, 20, 0.35),
                         (110, 700, 26, 0.25), (920, 640, 18, 0.30),
                         (60, 300, 16, 0.30), (860, 470, 12, 0.35)):
        cv.ellipse_alpha(x, y, r, r, (255, 255, 255), a)
    # floor
    cv.rect(0, 800, W - 1, H - 1, (250, 220, 190))
    cv.rect(0, 800, W - 1, 806, (238, 200, 165))
    # soft shadow under the box
    cv.ellipse_alpha(512, 872, 330, 30, (190, 130, 90), 0.28)


def draw_box(cv):
    # open flaps behind the kitten, folded low so the box reads as a box
    cv.poly(((180, 600), (268, 512), (392, 576), (330, 640)), KRAFT_L)
    cv.poly(((844, 600), (756, 512), (632, 576), (694, 640)), KRAFT_L)
    # box body
    cv.rrect(180, 600, 844, 860, 18, KRAFT)
    cv.rect(180, 600, 844, 622, KRAFT_L)
    # tape strip down the middle
    cv.rect(492, 600, 532, 860, TAPE)
    cv.rect(492, 600, 500, 860, (214, 186, 140))
    # little heart stamped on the box
    hx, hy = 512, 748
    cv.circle(hx - 16, hy - 8, 17, HEART)
    cv.circle(hx + 16, hy - 8, 17, HEART)
    cv.triangle((hx - 32, hy - 2), (hx + 32, hy - 2), (hx, hy + 30), HEART)
    # box edge shading
    cv.rect(180, 600, 188, 860, KRAFT_D)
    cv.rect(836, 600, 844, 860, KRAFT_D)


def draw_tail(cv, waving):
    # tail curls up from the right side of the box
    pts = []
    for i in range(41):
        t = i / 40.0
        x = int(820 + 90 * t - 30 * t * t)
        y = int(760 - 260 * t + 60 * math.sin(t * 3.0))
        pts.append((x, y))
    for (x, y) in pts:
        cv.circle(x, y, 20, ORANGE)
    for j, (x, y) in enumerate(pts):
        if j % 9 in (2, 3):
            cv.circle(x, y, 20, ORANGE_D)
    tip = pts[-1]
    cv.circle(tip[0], tip[1], 21, CREAM)


def draw_ears(cv):
    cv.triangle((348, 356), (420, 168), (486, 330), ORANGE)
    cv.triangle((676, 356), (604, 168), (538, 330), ORANGE)
    cv.triangle((382, 330), (424, 218), (462, 322), PINK)
    cv.triangle((642, 330), (600, 218), (562, 322), PINK)
    # ear tip tufts
    cv.triangle((408, 190), (420, 168), (432, 192), ORANGE_D)
    cv.triangle((592, 190), (604, 168), (616, 192), ORANGE_D)


def draw_head(cv, yawning):
    # head
    cv.ellipse(512, 470, 186, 166, ORANGE)
    # cream muzzle + cheeks
    cv.ellipse(512, 540, 118, 82, CREAM)
    cv.ellipse(512, 596, 62, 34, CREAM)
    # forehead stripes
    for x in (468, 512, 556):
        cv.rrect(x - 9, 318, x + 9, 366, 8, ORANGE_D)
    cv.rrect(420, 336, 436, 372, 7, ORANGE_D)
    cv.rrect(588, 336, 604, 372, 7, ORANGE_D)
    # cheek blush
    cv.ellipse_alpha(392, 540, 34, 20, (255, 150, 150), 0.45)
    cv.ellipse_alpha(632, 540, 34, 20, (255, 150, 150), 0.45)
    # whiskers
    for (x0, y0, x1, y1) in ((420, 540, 300, 512), (420, 560, 302, 560),
                             (420, 580, 306, 606), (604, 540, 724, 512),
                             (604, 560, 722, 560), (604, 580, 718, 606)):
        cv.thick_line(x0, y0, x1, y1, 3, (255, 250, 240))
    # nose
    cv.triangle((492, 528), (532, 528), (512, 550), PINK_D)
    cv.circle(512, 530, 4, (255, 190, 200))


def draw_face_aman(cv):
    # closed, content eyes: happy arches
    cv.arc(438, 478, 34, 195, 345, 9, DARK)
    cv.arc(586, 478, 34, 195, 345, 9, DARK)
    # sleepy lashes
    cv.thick_line(408, 462, 396, 448, 5, DARK)
    cv.thick_line(616, 462, 628, 448, 5, DARK)
    # tiny sleepy mouth: a soft "w"
    cv.arc(496, 566, 15, 10, 170, 6, MOUTH)
    cv.arc(528, 566, 15, 10, 170, 6, MOUTH)
    # a floating "z" of sleep above the ear
    cv.circle(700, 250, 4, (255, 255, 255))


def draw_face_gahar(cv):
    # eyes squeezed shut with joy (the softest face) while the yawn
    # tells the story: half-closed lids can read stern, shut happy
    # eyes never do.
    cv.arc(438, 478, 36, 195, 345, 9, DARK)
    cv.arc(586, 478, 36, 195, 345, 9, DARK)
    cv.thick_line(408, 462, 396, 448, 5, DARK)
    cv.thick_line(616, 462, 628, 448, 5, DARK)
    # big open yawn: dark mouth, pink tongue, tiny tooth
    cv.ellipse(512, 600, 46, 40, MOUTH)
    cv.ellipse(512, 614, 30, 24, TONGUE)
    cv.rrect(498, 566, 526, 578, 4, (255, 255, 255))


def draw_paws(cv, yawning):
    # front paws draped over the box rim
    cv.ellipse(398, 636, 72, 44, ORANGE)
    cv.ellipse(626, 636, 72, 44, ORANGE)
    cv.ellipse(398, 648, 58, 30, CREAM)
    cv.ellipse(626, 648, 58, 30, CREAM)
    for x in (382, 398, 414):
        cv.thick_line(x, 640, x, 668, 4, ORANGE_D)
    for x in (610, 626, 642):
        cv.thick_line(x, 640, x, 668, 4, ORANGE_D)
    if yawning:
        # one paw raised, waving hello from the box
        cv.ellipse(742, 520, 52, 40, ORANGE)
        cv.ellipse(742, 528, 40, 28, CREAM)
        for x in (728, 742, 756):
            cv.thick_line(x, 512, x, 532, 4, ORANGE_D)


def draw_caption(cv, text):
    scale = 4
    w = text_w(text, scale)
    x0 = (W - w) // 2
    cv.rrect(140, 892, 884, 972, 16, (255, 250, 235))
    cv.rrect(140, 892, 884, 972, 16, (255, 250, 235))
    # thin warm border: redraw edges
    cv.rect(156, 892, 868, 896, (232, 190, 150))
    cv.rect(156, 968, 868, 972, (232, 190, 150))
    draw_text(cv, x0, 922, text, scale, (122, 74, 48))


def render():
    cv = Canvas(W, H)
    yawning = MODE == "gahar"
    draw_background(cv)
    draw_tail(cv, yawning)
    draw_box(cv)
    draw_ears(cv)
    draw_head(cv, yawning)
    if yawning:
        draw_face_gahar(cv)
    else:
        draw_face_aman(cv)
    draw_paws(cv, yawning)
    if yawning:
        draw_caption(cv, "MID-YAWN, STUCK IN MY BOX!")
    else:
        draw_caption(cv, "ASLEEP IN MY FAVOURITE BOX")
    return cv


# --------------------------------------------------------------------- png
def chunk(typ, data):
    out = struct.pack(">I", len(data)) + typ + data
    out += struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
    return out


def write_png(cv, path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw += cv.px[y * W * 3:(y + 1) * W * 3]
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, "entry.png")
    size = write_png(render(), path)
    print("mode=%s wrote %s (%d bytes, %dx%d)" % (MODE, path, size, W, H))


if __name__ == "__main__":
    main()
