"""Draw a cat caught on a keyboard, denying everything, as a PNG.

Pure standard library: a tiny scanline rasteriser plus a PNG encoder,
so the picture renders identically anywhere Python 3 runs.
"""

import math
import os
import struct
import zlib

W = H = 1024

# palette
INK = (38, 32, 54)
BG_TOP = (24, 52, 84)
BG_BOT = (12, 24, 48)
SCREEN = (196, 240, 244)
SCREEN_DARK = (20, 92, 110)
GLOW = (120, 220, 230)
FRAME = (30, 34, 58)
DESK = (52, 44, 78)
KEYBOARD = (44, 48, 84)
KEY = (226, 232, 248)
KEY_EDGE = (150, 160, 200)
ORANGE = (245, 150, 52)
ORANGE_DARK = (205, 102, 28)
CREAM = (255, 238, 214)
PINK = (250, 150, 170)
RED = (226, 48, 64)
WHITE = (255, 255, 255)

FONT = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "C": [".####", "#....", "#....", "#....", "#....", "#....", ".####"],
    "D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "F": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
    "G": [".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"],
    "J": ["..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "Q": [".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "V": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    "X": ["#...#", ".#.#.", "..#..", "..#..", "..#..", ".#.#.", "#...#"],
    "Y": ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    "Z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
    "!": ["..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."],
    ";": [".....", "..#..", "..#..", ".....", "..#..", "..#..", ".#..."],
    ",": [".....", ".....", ".....", ".....", "..#..", "..#..", ".#..."],
    ".": [".....", ".....", ".....", ".....", ".....", ".....", "..#.."],
    " ": ["....."] * 7,
}


class Canvas:
    def __init__(self):
        self.px = bytearray(W * H * 3)

    def span(self, y, x0, x1, color):
        if y < 0 or y >= H:
            return
        x0 = max(0, int(x0))
        x1 = min(W - 1, int(x1))
        if x1 < x0:
            return
        row = y * W * 3
        self.px[row + x0 * 3 : row + (x1 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def rect(self, x0, y0, x1, y1, color):
        for y in range(int(y0), int(y1) + 1):
            self.span(y, x0, x1, color)

    def ellipse(self, cx, cy, rx, ry, color):
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.span(y, cx - dx, cx + dx, color)

    def polygon(self, pts, color):
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            for i in range(len(pts)):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % len(pts)]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(y, xs[i], xs[i + 1], color)

    def thick_line(self, x0, y0, x1, y1, width, color):
        steps = max(2, int(math.hypot(x1 - x0, y1 - y0) / 3))
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                         width / 2, width / 2, color)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color):
        steps = 60
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev:
                self.thick_line(prev[0], prev[1], p[0], p[1], width, color)
            prev = p

    def rounded_rect(self, x0, y0, x1, y1, r, color):
        self.rect(x0 + r, y0, x1 - r, y1, color)
        self.rect(x0, y0 + r, x1, y1 - r, color)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.ellipse(cx, cy, r, r, color)

    def text(self, x, y, s, scale, color):
        cx = x
        for ch in s.upper():
            glyph = FONT.get(ch, FONT[" "])
            for gy, row in enumerate(glyph):
                for gx, bit in enumerate(row):
                    if bit == "#":
                        self.rect(cx + gx * scale, y + gy * scale,
                                  cx + (gx + 1) * scale - 1,
                                  y + (gy + 1) * scale - 1, color)
            cx += 6 * scale
        return cx

    def save_png(self, path):
        raw = b"".join(
            b"\x00" + bytes(self.px[y * W * 3:(y + 1) * W * 3])
            for y in range(H)
        )

        def chunk(tag, data):
            body = tag + data
            return (struct.pack(">I", len(data)) + body
                    + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

        png = (b"\x89PNG\r\n\x1a\n"
               + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
               + chunk(b"IDAT", zlib.compress(raw, 9))
               + chunk(b"IEND", b""))
        with open(path, "wb") as fh:
            fh.write(png)


def draw():
    c = Canvas()

    # background gradient + screen glow
    for y in range(H):
        t = y / H
        c.span(y, 0, W - 1, tuple(
            int(BG_TOP[i] + (BG_BOT[i] - BG_TOP[i]) * t) for i in range(3)))
    c.ellipse(512, 320, 520, 330, (36, 84, 118))
    c.ellipse(512, 320, 450, 280, (44, 104, 138))

    # monitor with gibberish
    c.rounded_rect(66, 48, 958, 566, 36, FRAME)
    c.rounded_rect(96, 78, 928, 536, 24, SCREEN)
    lines = [
        "ASDFGHJKL;ASDFGHJKL;",
        "QWERTYUIOPQWERTYUIOP",
        "ZXCVBNM,,ZXCVBNM,,",
        "ASDF ASDF ASDF ASDF",
    ]
    for i, line in enumerate(lines):
        c.text(126, 112 + i * 62, line, 6, SCREEN_DARK)
    # the twist: it already sent (top-right, clear of the cat's head)
    c.rounded_rect(752, 98, 922, 182, 14, WHITE)
    for wdt in (10, 4):
        col = RED if wdt == 10 else WHITE
        c.rounded_rect(752 + (10 - wdt), 98 + (10 - wdt),
                       922 - (10 - wdt), 182 - (10 - wdt), 12, col)
    c.text(764, 116, "SENT!", 5, RED)
    c.rect(462, 566, 562, 622, FRAME)          # monitor neck
    c.rounded_rect(392, 612, 632, 644, 14, FRAME)

    # desk + keyboard slab
    c.rect(0, 660, W - 1, H - 1, DESK)
    c.polygon([(36, 1023), (988, 1023), (902, 690), (122, 690)], KEYBOARD)
    c.polygon([(36, 1023), (988, 1023), (980, 990), (44, 990)], (34, 38, 68))

    # key rows in perspective
    rows = [(712, 52, 150, 874), (778, 58, 118, 906),
            (852, 64, 84, 940), (934, 72, 48, 976)]
    for ri, (y, kh, x0, x1) in enumerate(rows):
        n = 11
        kw = (x1 - x0) / n
        for i in range(n):
            kx = x0 + i * kw
            c.rounded_rect(kx + 4, y, kx + kw - 6, y + kh, 10, KEY_EDGE)
            c.rounded_rect(kx + 4, y, kx + kw - 6, y + kh - 8, 10, KEY)
    # space bar
    c.rounded_rect(330, 934, 694, 1006, 12, KEY_EDGE)
    c.rounded_rect(330, 934, 694, 998, 12, KEY)

    # tail curling up on the right
    c.arc(812, 820, 130, 170, -1.9, 1.15, 64, INK)
    c.arc(812, 820, 130, 170, -1.9, 1.15, 50, ORANGE)
    for a in (-1.5, -0.9, -0.3, 0.3):
        x = 812 + 130 * math.cos(a)
        y = 820 + 170 * math.sin(a)
        c.thick_line(x - 18, y - 6, x + 18, y + 6, 15, ORANGE_DARK)

    # body sitting on the keys
    c.ellipse(512, 782, 246, 226, INK)
    c.ellipse(512, 782, 232, 212, ORANGE)
    c.ellipse(512, 830, 140, 150, CREAM)
    for sx in (330, 694):
        for i in range(3):
            c.thick_line(sx, 716 + i * 52, sx + (34 if sx < 512 else -34),
                         736 + i * 52, 17, ORANGE_DARK)

    # raised paw: "not me"
    c.thick_line(340, 700, 238, 560, 96, INK)
    c.thick_line(340, 700, 238, 560, 80, ORANGE)
    c.ellipse(226, 528, 74, 84, INK)
    c.ellipse(226, 528, 62, 72, ORANGE)
    c.ellipse(226, 552, 30, 24, PINK)
    for dx, dy in ((-38, 492), (0, 478), (38, 492)):
        c.ellipse(226 + dx, dy, 15, 19, PINK)

    # ears
    for sign in (-1, 1):
        base = 512 + sign * 150
        tip = 512 + sign * 218
        c.polygon([(base - sign * 92, 330), (tip, 128), (base + sign * 96, 300)], INK)
        c.polygon([(base - sign * 74, 322), (tip, 152), (base + sign * 78, 296)], ORANGE)
        c.polygon([(base - sign * 34, 308), (512 + sign * 196, 196),
                   (base + sign * 40, 292)], PINK)

    # head
    c.ellipse(512, 452, 252, 222, INK)
    c.ellipse(512, 452, 238, 208, ORANGE)
    for dx in (-84, 0, 84):                     # forehead stripes
        c.thick_line(512 + dx, 262, 512 + dx, 318, 19, ORANGE_DARK)
    c.ellipse(512, 548, 150, 96, CREAM)         # muzzle
    c.ellipse(352, 540, 42, 26, (252, 186, 160))  # cheeks
    c.ellipse(672, 540, 42, 26, (252, 186, 160))

    # huge innocent eyes, pupils slid sideways and up
    for ex in (416, 608):
        c.ellipse(ex, 448, 66, 78, INK)
        c.ellipse(ex, 448, 57, 69, WHITE)
        c.ellipse(ex - 24, 424, 27, 34, INK)
        c.ellipse(ex - 34, 410, 10, 13, WHITE)
        c.ellipse(ex - 12, 444, 6, 8, WHITE)
    # raised brows
    c.arc(416, 372, 62, 30, math.pi * 1.12, math.pi * 1.88, 13, INK)
    c.arc(608, 372, 62, 30, math.pi * 1.12, math.pi * 1.88, 13, INK)

    # nose + tiny "o" mouth
    c.polygon([(486, 528), (538, 528), (512, 558)], PINK)
    c.ellipse(512, 592, 21, 27, INK)
    c.ellipse(512, 596, 12, 17, (120, 52, 62))

    # whiskers
    for sign in (-1, 1):
        for i, dy in enumerate((-16, 8, 32)):
            c.thick_line(512 + sign * 120, 545 + dy,
                         512 + sign * 300, 528 + dy * 2, 7, WHITE)

    # paw planted on a big ENTER key
    c.rounded_rect(700, 852, 940, 1006, 14, KEY_EDGE)
    c.rounded_rect(700, 852, 940, 996, 14, (255, 214, 120))
    c.text(724, 952, "ENTER", 6, INK)
    c.thick_line(664, 724, 796, 862, 104, INK)
    c.thick_line(664, 724, 796, 862, 88, ORANGE)
    c.ellipse(812, 880, 86, 62, INK)
    c.ellipse(812, 880, 74, 51, ORANGE)
    for dx in (-44, 0, 44):                     # toe beans
        c.ellipse(812 + dx, 862, 17, 14, PINK)
    c.ellipse(812, 898, 30, 19, PINK)
    # impact starburst where paw meets key
    for a in (0.4, 1.1, 1.9, 2.7, 3.6, 4.4, 5.3):
        c.thick_line(812 + 96 * math.cos(a), 880 + 74 * math.sin(a),
                     812 + 132 * math.cos(a), 880 + 104 * math.sin(a), 11, (255, 214, 80))

    return c


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    draw().save_png(os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()
