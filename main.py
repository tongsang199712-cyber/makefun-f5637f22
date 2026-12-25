"""The Cat Clearly Did Not Knock Over That Mug.

One square 1024x1024 picture, drawn with nothing but the Python
standard library: a ginger cat sitting very composed beside a
tipped-over coffee mug, wearing its most innocent face, halo tilted
over its ears, one paw still raised and dripping coffee.  Coffee paw
prints lead away from the spill.  The cat was clearly framed.

The scene is painted into a 2048x2048 RGB buffer (ellipses, polygons,
thick lines and curves on a tiny canvas class), box-downsampled to
1024x1024 for smooth edges, and written as a PNG to /output/entry.png,
falling back to ./entry.png when /output is not writable.
"""

import math
import os
import struct
import zlib

SCALE = 2                      # supersampling factor
SIZE = 1024
WIDTH = HEIGHT = SIZE * SCALE


def mix(first, second, amount):
    """Linear blend between two RGB colours."""
    return tuple(int(first[i] + (second[i] - first[i]) * amount)
                 for i in range(3))


class Canvas:
    """A minimal RGB painter: spans, ellipses, polygons, thick lines."""

    def __init__(self):
        self.pixels = bytearray(WIDTH * HEIGHT * 3)

    def put(self, x, y, colour):
        if 0 <= x < WIDTH and 0 <= y < HEIGHT:
            offset = (y * WIDTH + x) * 3
            self.pixels[offset:offset + 3] = bytes(colour)

    def blend(self, x, y, colour, alpha):
        if 0 <= x < WIDTH and 0 <= y < HEIGHT:
            offset = (y * WIDTH + x) * 3
            for channel in range(3):
                old = self.pixels[offset + channel]
                self.pixels[offset + channel] = int(
                    old * (1 - alpha) + colour[channel] * alpha)

    def span(self, y, x1, x2, colour, alpha):
        """Fill one horizontal run, clipped to the canvas."""
        if not (0 <= y < HEIGHT):
            return
        x1 = max(0, x1)
        x2 = min(WIDTH - 1, x2)
        if x2 < x1:
            return
        if alpha >= 1.0:
            start = (y * WIDTH + x1) * 3
            end = (y * WIDTH + x2 + 1) * 3
            self.pixels[start:end] = bytes(colour) * (x2 - x1 + 1)
        else:
            for x in range(x1, x2 + 1):
                self.blend(x, y, colour, alpha)

    def ellipse(self, cx, cy, rx, ry, colour, alpha=1.0, rotation=0.0):
        cx, cy = cx * SCALE, cy * SCALE
        rx, ry = rx * SCALE, ry * SCALE
        if rotation == 0.0:
            # Fast path: one horizontal span per row.
            for y in range(int(cy - ry), int(cy + ry) + 1):
                t = (y - cy) / ry
                if t * t >= 1.0:
                    continue
                half = rx * math.sqrt(1.0 - t * t)
                self.span(y, int(cx - half), int(cx + half), colour, alpha)
            return
        radius = max(rx, ry)
        cos_r, sin_r = math.cos(rotation), math.sin(rotation)
        for y in range(int(cy - radius), int(cy + radius) + 1):
            for x in range(int(cx - radius), int(cx + radius) + 1):
                dx, dy = x - cx, y - cy
                u = (dx * cos_r + dy * sin_r) / rx
                v = (-dx * sin_r + dy * cos_r) / ry
                if u * u + v * v <= 1.0:
                    if alpha >= 1.0:
                        self.put(x, y, colour)
                    else:
                        self.blend(x, y, colour, alpha)

    def circle(self, cx, cy, radius, colour, alpha=1.0):
        self.ellipse(cx, cy, radius, radius, colour, alpha)

    def polygon(self, points, colour, alpha=1.0):
        """Scanline fill: intersect each row with the edges, pair nodes."""
        points = [(x * SCALE, y * SCALE) for x, y in points]
        rows = [point[1] for point in points]
        for y in range(int(min(rows)), int(max(rows)) + 1):
            nodes = []
            for i in range(len(points)):
                x1, y1 = points[i]
                x2, y2 = points[(i + 1) % len(points)]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    nodes.append(x1 + (y - y1) / (y2 - y1) * (x2 - x1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(y, int(nodes[i]), int(nodes[i + 1]), colour, alpha)

    def thick_line(self, x1, y1, x2, y2, width, colour, alpha=1.0):
        steps = int(max(abs(x2 - x1), abs(y2 - y1)) * 2) + 1
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                        width / 2, colour, alpha)

    def curve(self, points, width, colour, alpha=1.0):
        for i in range(len(points) - 1):
            self.thick_line(points[i][0], points[i][1],
                            points[i + 1][0], points[i + 1][1],
                            width, colour, alpha)


def background(canvas):
    top, bottom = (250, 238, 214), (243, 214, 170)
    for y in range(HEIGHT):
        colour = mix(top, bottom, y / HEIGHT)
        canvas.pixels[y * WIDTH * 3:(y + 1) * WIDTH * 3] = \
            bytes(colour) * WIDTH
    # Floor, skirting board and boards running away from the viewer.
    canvas.polygon([(0, 700), (1024, 700), (1024, 1024), (0, 1024)],
                   (222, 178, 128))
    canvas.polygon([(0, 688), (1024, 688), (1024, 706), (0, 706)],
                   (196, 148, 98))
    for x in range(0, 1025, 128):
        canvas.thick_line(x, 706, x - 90, 1024, 4, (205, 160, 108))
    # Window light falling in from the top right.
    canvas.ellipse(880, 150, 300, 210, (255, 250, 226), 0.55)
    canvas.ellipse(880, 150, 190, 130, (255, 252, 238), 0.5)
    # The rug the crime scene sits on.
    canvas.ellipse(512, 905, 470, 105, (176, 84, 72))
    canvas.ellipse(512, 905, 420, 88, (196, 104, 88))
    canvas.ellipse(512, 905, 350, 68, (176, 84, 72))


def shadows(canvas):
    canvas.ellipse(360, 928, 240, 42, (120, 78, 48), 0.35)
    canvas.ellipse(730, 918, 190, 34, (120, 78, 48), 0.3)


def spill_and_mug(canvas):
    coffee = (92, 52, 30)
    coffee_dark = (66, 36, 20)
    # The spill: a glossy puddle running away from the mug mouth.
    canvas.ellipse(735, 892, 215, 52, coffee)
    canvas.ellipse(640, 872, 150, 40, coffee)
    canvas.ellipse(830, 905, 130, 36, coffee_dark)
    canvas.ellipse(700, 880, 120, 26, (122, 74, 42))       # sheen
    for x, y, radius in [(520, 905, 14), (905, 868, 11), (950, 915, 16),
                         (575, 935, 9), (870, 945, 8), (480, 875, 7)]:
        canvas.ellipse(x, y, radius, radius * 0.45, coffee)  # splashes
    # Paw prints in coffee, leading away from the scene of the crime.
    for x, y, alpha in [(585, 845, 0.85), (545, 815, 0.6),
                        (512, 788, 0.4)]:
        canvas.ellipse(x, y, 15, 11, coffee_dark, alpha)
        for dx, dy in [(-16, -12), (-5, -17), (6, -17), (16, -11)]:
            canvas.ellipse(x + dx, y + dy, 5.5, 7, coffee_dark, alpha)

    # The mug on its side, mouth facing the spill, handle up-left.
    mug = (52, 116, 164)
    mug_dark = (36, 84, 124)
    mug_light = (96, 160, 205)
    canvas.ellipse(618, 742, 62, 58, mug_dark)              # handle
    canvas.ellipse(622, 742, 40, 36, (243, 222, 186))       # handle hole
    canvas.polygon([(640, 712), (800, 736), (800, 872), (640, 852)], mug)
    canvas.ellipse(640, 782, 34, 70, mug_dark)              # base
    canvas.ellipse(800, 804, 36, 68, mug_light)             # rim
    canvas.ellipse(800, 804, 27, 56, (245, 240, 230))       # inside
    canvas.ellipse(802, 812, 21, 46, coffee_dark)           # last coffee
    canvas.polygon([(652, 726), (792, 748), (792, 782), (652, 762)],
                   mug_light)                               # highlight
    canvas.ellipse(716, 820, 30, 30, (250, 246, 236))       # paw badge
    canvas.ellipse(716, 828, 11, 9, mug)
    for dx, dy in [(-14, -8), (-5, -13), (5, -13), (14, -8)]:
        canvas.ellipse(716 + dx, 820 + dy, 4.5, 6, mug)
    canvas.thick_line(812, 862, 820, 892, 9, coffee)        # drip
    canvas.circle(821, 898, 7, coffee)


def cat(canvas):
    fur = (238, 150, 66)           # ginger
    fur_dark = (205, 112, 42)
    fur_light = (252, 196, 128)
    cream = (255, 240, 218)
    ink = (52, 36, 28)
    pink = (240, 150, 150)

    # Tail curling around the front, pale tip twitching up.
    tail = [(300, 850), (215, 875), (160, 845), (150, 775),
            (180, 720), (235, 700)]
    canvas.curve(tail, 52, fur)
    for x, y in [(185, 862), (158, 815), (158, 762), (185, 718)]:
        canvas.circle(x, y, 27, fur_dark, 0.55)             # tail stripes
    canvas.circle(235, 700, 27, cream)

    # Haunches and body, sitting very composed, cream chest bib.
    canvas.ellipse(345, 760, 185, 175, fur)
    canvas.ellipse(345, 700, 150, 185, fur)
    canvas.ellipse(345, 745, 95, 140, cream)
    for y in (600, 645, 690):                               # back stripes
        canvas.ellipse(225, y, 42, 13, fur_dark, 0.7, rotation=0.5)
        canvas.ellipse(465, y, 42, 13, fur_dark, 0.7, rotation=-0.5)

    # Front legs: left planted, right raised mid-air, dripping innocence.
    canvas.polygon([(268, 760), (318, 760), (322, 905), (272, 905)], fur)
    canvas.ellipse(297, 912, 42, 24, fur_light)
    for dx in (-18, 0, 18):
        canvas.thick_line(297 + dx, 898, 297 + dx, 918, 4, fur_dark)
    canvas.curve([(408, 745), (478, 660), (512, 585)], 56, fur)
    canvas.ellipse(518, 568, 44, 40, fur_light)             # raised paw
    canvas.ellipse(518, 578, 17, 13, pink)                  # main pad
    for dx, dy in [(-24, -14), (-8, -22), (9, -22), (24, -13)]:
        canvas.ellipse(518 + dx, 568 + dy, 8, 10, pink)     # toe pads
    canvas.thick_line(540, 600, 546, 632, 7, (92, 52, 30))  # coffee drip
    canvas.circle(547, 640, 6, (92, 52, 30))

    # Head, ears and forehead stripes.
    canvas.circle(345, 430, 168, fur)
    canvas.polygon([(215, 345), (190, 185), (330, 262)], fur)
    canvas.polygon([(475, 345), (500, 185), (360, 262)], fur)
    canvas.polygon([(228, 322), (214, 222), (302, 268)], (246, 170, 160))
    canvas.polygon([(462, 322), (476, 222), (388, 268)], (246, 170, 160))
    for dx in (-52, 0, 52):
        canvas.thick_line(345 + dx, 278, 345 + dx, 330, 15, fur_dark)
    # Cheeks and muzzle.
    canvas.ellipse(345, 512, 105, 72, cream)
    canvas.ellipse(255, 478, 55, 42, fur_light, 0.8)
    canvas.ellipse(435, 478, 55, 42, fur_light, 0.8)

    # Eyes: huge, round, looking pointedly away from the mug.
    for cx in (272, 418):
        canvas.ellipse(cx, 428, 47, 54, (255, 255, 252))    # white
        canvas.ellipse(cx - 16, 428, 30, 38, (64, 140, 92))  # iris
        canvas.ellipse(cx - 18, 428, 15, 27, ink)           # pupil
        canvas.circle(cx - 27, 412, 9, (255, 255, 255))     # sparkle
        canvas.circle(cx - 6, 446, 5, (255, 255, 255))
        canvas.thick_line(cx - 44, 392, cx + 40, 384, 9, fur_dark)
    # Nose and the tiniest innocent mouth.
    canvas.polygon([(328, 492), (362, 492), (345, 512)], (232, 116, 128))
    canvas.curve([(345, 512), (345, 526), (330, 536), (316, 530)], 6, ink)
    canvas.curve([(345, 512), (345, 526), (360, 536), (374, 530)], 6, ink)
    # Whiskers, swept wide with confidence.
    for y1, y2 in [(478, 462), (498, 498), (518, 534)]:
        canvas.thick_line(240, y1, 105, y2, 5, (255, 252, 246))
        canvas.thick_line(450, y1, 585, y2, 5, (255, 252, 246))
    # Blush: the picture of innocence.
    canvas.ellipse(232, 512, 30, 17, (248, 160, 140), 0.55)
    canvas.ellipse(458, 512, 30, 17, (248, 160, 140), 0.55)

    # A halo, because of course.
    for degrees in range(0, 360, 2):
        angle = math.radians(degrees)
        canvas.circle(345 + 105 * math.cos(angle),
                      196 + 26 * math.sin(angle), 11, (250, 205, 80), 0.9)


def downsample(canvas):
    """Box-average each SCALE x SCALE block down to one output pixel."""
    out = bytearray(SIZE * SIZE * 3)
    source = canvas.pixels
    for y in range(SIZE):
        rows = [source[((y * SCALE + dy) * WIDTH) * 3:
                       ((y * SCALE + dy) * WIDTH + WIDTH) * 3]
                for dy in range(SCALE)]
        offset = y * SIZE * 3
        for x in range(SIZE):
            red = green = blue = 0
            for row in rows:
                index = x * SCALE * 3
                for dx in range(SCALE):
                    pixel = index + dx * 3
                    red += row[pixel]
                    green += row[pixel + 1]
                    blue += row[pixel + 2]
            count = SCALE * SCALE
            out[offset] = red // count
            out[offset + 1] = green // count
            out[offset + 2] = blue // count
            offset += 3
    return bytes(out)


def render():
    canvas = Canvas()
    background(canvas)
    shadows(canvas)
    spill_and_mug(canvas)
    cat(canvas)
    return downsample(canvas)


def png_bytes(rgb):
    """Wrap raw RGB rows in a minimal truecolour PNG."""
    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)                       # filter: none
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    header = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def entry_destination():
    try:
        os.makedirs("/output", exist_ok=True)
        probe = os.path.join("/output", ".write-probe")
        with open(probe, "wb"):
            pass
        os.remove(probe)
        return "/output/entry.png"
    except OSError:
        return os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "entry.png")


def main():
    data = png_bytes(render())
    destination = entry_destination()
    with open(destination, "wb") as handle:
        handle.write(data)
    print(f"wrote {destination}: {len(data)} bytes, square 1024x1024")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
