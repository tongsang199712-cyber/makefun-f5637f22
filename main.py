"""The Cat Clearly Did Not Knock Over That Mug.

Draws one square 1024x1024 picture with nothing but the Python standard
library: a calm cat sitting beside a tipped-over coffee mug, wearing its
most innocent face, one paw still suspiciously raised.  The scene is
rendered at 2x and box-downsampled for smooth edges, then written as a
PNG to /output/entry.png (./entry.png when /output is not writable).
"""

import math
import os
import struct
import zlib

S = 2                 # supersampling factor
W = H = 1024 * S


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self):
        self.px = bytearray(W * H * 3)

    def set(self, x, y, color):
        if 0 <= x < W and 0 <= y < H:
            i = (y * W + x) * 3
            self.px[i:i + 3] = bytes(color)

    def blend(self, x, y, color, alpha):
        if 0 <= x < W and 0 <= y < H:
            i = (y * W + x) * 3
            for c in range(3):
                self.px[i + c] = int(self.px[i + c] * (1 - alpha) + color[c] * alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0, rot=0.0):
        cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
        if rot == 0.0:
            # fast path: one horizontal span per row
            for y in range(int(cy - ry), int(cy + ry) + 1):
                if not (0 <= y < H):
                    continue
                t = (y - cy) / ry
                if t * t >= 1.0:
                    continue
                half = rx * math.sqrt(1.0 - t * t)
                x1, x2 = max(0, int(cx - half)), min(W - 1, int(cx + half))
                if alpha >= 1.0:
                    i = (y * W + x1) * 3
                    self.px[i:(y * W + x2 + 1) * 3] = bytes(color) * (x2 - x1 + 1)
                else:
                    for x in range(x1, x2 + 1):
                        self.blend(x, y, color, alpha)
            return
        r = max(rx, ry)
        cosr, sinr = math.cos(rot), math.sin(rot)
        for y in range(int(cy - r), int(cy + r) + 1):
            for x in range(int(cx - r), int(cx + r) + 1):
                dx, dy = x - cx, y - cy
                u = (dx * cosr + dy * sinr) / rx
                v = (-dx * sinr + dy * cosr) / ry
                if u * u + v * v <= 1.0:
                    if alpha >= 1.0:
                        self.set(x, y, color)
                    else:
                        self.blend(x, y, color, alpha)

    def circle(self, cx, cy, r, color, alpha=1.0):
        self.ellipse(cx, cy, r, r, color, alpha)

    def polygon(self, pts, color, alpha=1.0):
        pts = [(x * S, y * S) for x, y in pts]
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    nodes.append(x1 + (y - y1) / (y2 - y1) * (x2 - x1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                x1, x2 = max(0, int(nodes[i])), min(W - 1, int(nodes[i + 1]))
                if alpha >= 1.0 and 0 <= y < H:
                    i0 = (y * W + x1) * 3
                    self.px[i0:(y * W + x2 + 1) * 3] = bytes(color) * (x2 - x1 + 1)
                else:
                    for x in range(x1, x2 + 1):
                        self.blend(x, y, color, alpha)

    def thick_line(self, x1, y1, x2, y2, width, color, alpha=1.0):
        steps = int(max(abs(x2 - x1), abs(y2 - y1)) * 2) + 1
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2, color, alpha)

    def curve(self, pts, width, color, alpha=1.0):
        for i in range(len(pts) - 1):
            self.thick_line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                            width, color, alpha)


def background(cv):
    top, bottom = (250, 238, 214), (243, 214, 170)
    for y in range(H):
        color = mix(top, bottom, y / H)
        row = bytes(color) * W
        cv.px[y * W * 3:(y + 1) * W * 3] = row
    # wall panel + skirting
    cv.polygon([(0, 700), (1024, 700), (1024, 1024), (0, 1024)], (222, 178, 128))
    cv.polygon([(0, 688), (1024, 688), (1024, 706), (0, 706)], (196, 148, 98))
    for x in range(0, 1025, 128):                     # floor boards
        cv.thick_line(x, 706, x - 90, 1024, 4, (205, 160, 108))
    # window light, top right
    cv.ellipse(880, 150, 300, 210, (255, 250, 226), 0.55)
    cv.ellipse(880, 150, 190, 130, (255, 252, 238), 0.5)
    # rug
    cv.ellipse(512, 905, 470, 105, (176, 84, 72))
    cv.ellipse(512, 905, 420, 88, (196, 104, 88))
    cv.ellipse(512, 905, 350, 68, (176, 84, 72))


def spill_and_mug(cv):
    coffee = (92, 52, 30)
    coffee_dark = (66, 36, 20)
    # the spill: a glossy puddle running away from the mug mouth
    cv.ellipse(735, 892, 215, 52, coffee)
    cv.ellipse(640, 872, 150, 40, coffee)
    cv.ellipse(830, 905, 130, 36, coffee_dark)
    cv.ellipse(700, 880, 120, 26, (122, 74, 42))          # sheen
    for (x, y, r) in [(520, 905, 14), (905, 868, 11), (950, 915, 16),
                      (575, 935, 9), (870, 945, 8), (480, 875, 7)]:
        cv.ellipse(x, y, r, r * 0.45, coffee)              # splashes
    # paw prints in coffee, leading away from the scene of the crime
    for (x, y, a) in [(585, 845, 0.85), (545, 815, 0.6), (512, 788, 0.4)]:
        cv.ellipse(x, y, 15, 11, coffee_dark, a)
        for dx, dy in [(-16, -12), (-5, -17), (6, -17), (16, -11)]:
            cv.ellipse(x + dx, y + dy, 5.5, 7, coffee_dark, a)

    # mug on its side, mouth facing the spill (right), handle up-left
    mug = (52, 116, 164)
    mug_dark = (36, 84, 124)
    mug_light = (96, 160, 205)
    # handle (behind body)
    cv.ellipse(618, 742, 62, 58, mug_dark)
    cv.ellipse(622, 742, 40, 36, (243, 222, 186))
    # body: a lying cylinder
    cv.polygon([(640, 712), (800, 736), (800, 872), (640, 852)], mug)
    cv.ellipse(640, 782, 34, 70, mug_dark)                 # base
    cv.ellipse(800, 804, 36, 68, mug_light)                # rim
    cv.ellipse(800, 804, 27, 56, (245, 240, 230))          # inside
    cv.ellipse(802, 812, 21, 46, coffee_dark)              # last coffee
    cv.polygon([(652, 726), (792, 748), (792, 782), (652, 762)], mug_light)  # highlight band
    cv.ellipse(716, 820, 30, 30, (250, 246, 236))          # printed paw badge
    cv.ellipse(716, 828, 11, 9, mug)
    for dx, dy in [(-14, -8), (-5, -13), (5, -13), (14, -8)]:
        cv.ellipse(716 + dx, 820 + dy, 4.5, 6, mug)
    # drip from the rim
    cv.thick_line(812, 862, 820, 892, 9, coffee)
    cv.circle(821, 898, 7, coffee)


def cat(cv):
    fur = (238, 150, 66)          # ginger
    fur_dark = (205, 112, 42)
    fur_light = (252, 196, 128)
    cream = (255, 240, 218)
    ink = (52, 36, 28)

    # tail curling around the front, tip twitching up
    tail = [(300, 850), (215, 875), (160, 845), (150, 775), (180, 720), (235, 700)]
    cv.curve(tail, 52, fur)
    cv.curve(tail, 52, fur_dark, 0.0)
    for (x, y) in [(185, 862), (158, 815), (158, 762), (185, 718)]:
        cv.circle(x, y, 27, fur_dark, 0.55)                # tail stripes
    cv.circle(235, 700, 27, cream)                         # pale tip

    # haunches + body (sitting, very composed)
    cv.ellipse(345, 760, 185, 175, fur)
    cv.ellipse(345, 700, 150, 185, fur)
    cv.ellipse(345, 745, 95, 140, cream)                   # chest bib
    for i, y in enumerate([600, 645, 690]):                # back stripes
        cv.ellipse(225, y, 42, 13, fur_dark, 0.7, rot=0.5)
        cv.ellipse(465, y, 42, 13, fur_dark, 0.7, rot=-0.5)

    # front legs: left planted, right raised mid-air, dripping innocence
    cv.polygon([(268, 760), (318, 760), (322, 905), (272, 905)], fur)
    cv.ellipse(297, 912, 42, 24, fur_light)
    for dx in (-18, 0, 18):
        cv.thick_line(297 + dx, 898, 297 + dx, 918, 4, fur_dark)
    raised = [(408, 745), (478, 660), (512, 585)]
    cv.curve(raised, 56, fur)
    cv.ellipse(518, 568, 44, 40, fur_light)                # raised paw pad
    cv.ellipse(518, 578, 17, 13, (240, 150, 150))
    for dx, dy in [(-24, -14), (-8, -22), (9, -22), (24, -13)]:
        cv.ellipse(518 + dx, 568 + dy, 8, 10, (240, 150, 150))
    cv.thick_line(540, 600, 546, 632, 7, (92, 52, 30))     # coffee drip off paw
    cv.circle(547, 640, 6, (92, 52, 30))

    # head
    cv.circle(345, 430, 168, fur)
    # ears
    cv.polygon([(215, 345), (190, 185), (330, 262)], fur)
    cv.polygon([(475, 345), (500, 185), (360, 262)], fur)
    cv.polygon([(228, 322), (214, 222), (302, 268)], (246, 170, 160))
    cv.polygon([(462, 322), (476, 222), (388, 268)], (246, 170, 160))
    # forehead stripes
    for dx in (-52, 0, 52):
        cv.thick_line(345 + dx, 278, 345 + dx, 330, 15, fur_dark)
    # cheeks / muzzle
    cv.ellipse(345, 512, 105, 72, cream)
    cv.ellipse(255, 478, 55, 42, fur_light, 0.8)
    cv.ellipse(435, 478, 55, 42, fur_light, 0.8)

    # eyes: huge, round, looking pointedly away from the mug (to the left)
    for cx in (272, 418):
        cv.ellipse(cx, 428, 47, 54, (255, 255, 252))
        cv.ellipse(cx - 16, 428, 30, 38, (64, 140, 92))    # iris, glancing left
        cv.ellipse(cx - 18, 428, 15, 27, ink)              # pupil
        cv.circle(cx - 27, 412, 9, (255, 255, 255))         # sparkle
        cv.circle(cx - 6, 446, 5, (255, 255, 255))
        cv.thick_line(cx - 44, 392, cx + 40, 384, 9, fur_dark)   # raised brow line
    # nose + tiny innocent mouth
    cv.polygon([(328, 492), (362, 492), (345, 512)], (232, 116, 128))
    cv.curve([(345, 512), (345, 526), (330, 536), (316, 530)], 6, ink)
    cv.curve([(345, 512), (345, 526), (360, 536), (374, 530)], 6, ink)
    # whiskers
    for (y1, y2) in [(478, 462), (498, 498), (518, 534)]:
        cv.thick_line(240, y1, 105, y2, 5, (255, 252, 246))
        cv.thick_line(450, y1, 585, y2, 5, (255, 252, 246))
    # blush: the picture of innocence
    cv.ellipse(232, 512, 30, 17, (248, 160, 140), 0.55)
    cv.ellipse(458, 512, 30, 17, (248, 160, 140), 0.55)

    # a halo, because of course
    for t in range(0, 360, 2):
        a = math.radians(t)
        x = 345 + 105 * math.cos(a)
        y = 196 + 26 * math.sin(a)
        cv.circle(x, y, 11, (250, 205, 80), 0.9)


def shadow(cv):
    cv.ellipse(360, 928, 240, 42, (120, 78, 48), 0.35)
    cv.ellipse(730, 918, 190, 34, (120, 78, 48), 0.3)


def render():
    cv = Canvas()
    background(cv)
    shadow(cv)
    spill_and_mug(cv)
    cat(cv)
    # box downsample S x S
    out = bytearray(1024 * 1024 * 3)
    src = cv.px
    for y in range(1024):
        rows = [src[((y * S + dy) * W) * 3:((y * S + dy) * W + W) * 3] for dy in range(S)]
        o = y * 1024 * 3
        for x in range(1024):
            r = g = b = 0
            for row in rows:
                i = x * S * 3
                for dx in range(S):
                    j = i + dx * 3
                    r += row[j]; g += row[j + 1]; b += row[j + 2]
            n = S * S
            out[o] = r // n; out[o + 1] = g // n; out[o + 2] = b // n
            o += 3
    return bytes(out)


def png_bytes(rgb):
    raw = bytearray()
    stride = 1024 * 3
    for y in range(1024):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(kind, data):
        c = struct.pack(">I", len(data)) + kind + data
        return c + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    data = png_bytes(render())
    # Prefer /output (the grader's folder); fall back beside the script.
    try:
        os.makedirs("/output", exist_ok=True)
        path = "/output/entry.png"
        with open(path, "wb") as fh:
            fh.write(data)
    except OSError:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "entry.png")
        with open(path, "wb") as fh:
            fh.write(data)
    print(f"wrote {path} ({len(data)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
