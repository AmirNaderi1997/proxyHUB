"""One continuous 60-second Relaydesk flight. Run on macOS with Pillow, pytweening 1.2 and FFmpeg.
python3 design/tour.py          # repeat with --fa for Persian
python3 design/tour.py --proof  # contact sheet in the current folder
"""

import itertools
import math
import random
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFont
from pytweening import easeInOutSine, easeOutCubic

out = Path("tunnel_app/static")
persian = "--fa" in sys.argv
stem = "tour-fa" if persian else "tour"
W, H, S, FPS = 600, 744, 2, 30
white, mint, peach, lilac, navy = "#fff9e9", "#6dffe4", "#ffb672", "#cfbaff", "#191337"
gold, dark, pink = "#ffda65", "#0f1231", "#ff7583"
sin, cos, pi = math.sin, math.cos, math.pi

# Subtitle cues follow contact points in the flight. No scene changes.
cues = [
    (
        0,
        "Meet Pip, your packet.",
        "Two servers. No route yet.",
        "این پیپ است، پیک شما",
        "دو سرور داریم و هنوز مسیری نداریم",
    ),
    (
        4,
        "Start with Relaydesk",
        "On the web, Mac or Linux",
        "از رله‌دسک شروع کنید",
        "در وب، مک یا لینوکس",
    ),
    (
        8,
        "Connect both domains",
        "Iran entry and foreign exit",
        "دو دامنه را وصل کنید",
        "ورودی ایران و خروجی خارج",
    ),
    (
        13,
        "Check both SSH keys",
        "Compare the fingerprints",
        "هر دو کلید را بررسی کنید",
        "اثر انگشت‌ها را با پنل میزبان بسنجید",
    ),
    (
        17.7,
        "Build a Native route",
        "Relaydesk finds free ports",
        "تونل اصلی را بسازید",
        "هاب پورت‌های آزاد را پیدا می‌کند",
    ),
    (
        22.5,
        "Add BackPack",
        "Two routes, two subscriptions",
        "بک‌پک را اضافه کنید",
        "دو مسیر، دو اشتراک",
    ),
    (
        27.8,
        "Pick a subscription",
        "Copy its link or scan its QR",
        "یک اشتراک انتخاب کنید",
        "لینک را کپی یا کد را اسکن کنید",
    ),
    (
        33,
        "Five VLESS profiles",
        "Refresh in V2Box to load all five",
        "پنج پروفایل برای هر لینک",
        "اشتراک را در وی‌توباکس به‌روز کنید",
    ),
    (
        39.5,
        "Using WireGuard?",
        "Import a .conf file instead",
        "وایرگارد دارید؟",
        "فایل تنظیمات را وارد کنید",
    ),
    (
        44.5,
        "Or OpenVPN?",
        "Import .ovpn in OpenVPN Connect",
        "اوپن‌وی‌پی‌ان دارید؟",
        "فایل را در برنامه وارد کنید",
    ),
    (
        49.5,
        "Try your connection",
        "Connect and open a favorite site",
        "اتصال را امتحان کنید",
        "وصل شوید و سایتی آشنا را باز کنید",
    ),
    (
        55,
        "Delivered!",
        "Build yours with New tunnel",
        "پیام رسید!",
        "با «تونل جدید» مسیر خودتان را بسازید",
    ),
    (
        59.15,
        "Meet Pip, your packet.",
        "Two servers. No route yet.",
        "این پیپ است، پیک شما",
        "دو سرور داریم و هنوز مسیری نداریم",
    ),
]


def ramp(t, a, b):
    return ease((t - a) / (b - a))


def gate(t, a, b, w=0.55):
    return ramp(t, a, a + w) * (1 - ramp(t, b - w, b))


def mix(a, b, p):
    return a + (b - a) * p


def poly(points, c):
    d.polygon([pt(x, y) for x, y in points], c)


def star(x, y, r, c):
    poly(
        [
            (x + cos(i * pi / 4) * s, y + sin(i * pi / 4) * s * 1.25)
            for i, s in enumerate([r, r * 0.28] * 4)
        ],
        c,
    )


def blend(a, b, t):
    return tuple(
        round(i + (j - i) * t)
        for i, j in zip(ImageColor.getrgb(a), ImageColor.getrgb(b))
    )


def ease(t):
    t = max(0, min(1, t))
    return t * t * (3 - 2 * t)


def pt(x, y):
    return round(x * S), round(y * S)


def line(points, color, w=1):
    d.line([pt(x, y) for x, y in points], color, round(w * S), joint="curve")


def oval(x, y, a, b, color, w=0):
    box = [pt(x - a, y - b), pt(x + a, y + b)]
    d.ellipse(box, fill=None if w else color, outline=color, width=round(w * S))


def rect(x, y, w, h, r, color, edge=None, stroke=2):
    d.rounded_rectangle(
        [pt(x, y), pt(x + w, y + h)],
        radius=r * S,
        fill=color,
        outline=edge,
        width=round(stroke * S),
    )


@lru_cache(None)
def font(size, style):
    if style == -2:
        f = ImageFont.truetype(out / "vazirmatn.woff2", size * S)
        f.set_variation_by_axes([760])
        return f
    file = "Menlo" if style == -1 else "Avenir Next"
    return ImageFont.truetype(
        f"/System/Library/Fonts/{file}.ttc", size * S, index=max(style, 0)
    )


def text(x, y, msg, size, color=white, style=0, anchor="mm"):
    if persian and any("\u0600" <= ch <= "\u06ff" for ch in msg):
        style = -2
        if anchor == "lm":
            x, anchor = W - x, "rm"
    d.text(pt(x, y), msg, color, font(size, style), anchor=anchor)


def backdrop():
    rng = random.Random(12)
    stops = [
        (0, "#141432"),
        (206, "#302366"),
        (369, "#8d68d6"),
        (509, "#ff9ea0"),
        (590, "#ffd69b"),
        (592, "#9673ce"),
        (671, "#3d3485"),
        (744, "#19173a"),
    ]
    for (a, c), (b, e) in itertools.pairwise(stops):
        for j in range(a, b):
            line([(0, j), (W, j)], blend(c, e, (j - a) / (b - a)), 1.5)
    for _ in range(182):
        x, y = rng.randrange(W), rng.randrange(420)
        if 70 < x < 530 and 96 < y < 201:
            continue
        r = rng.choice([0.6, 0.9, 1.3])
        oval(x, y, r, r, rng.choice(["#a6a8f4", white, "#8176c2"]))
    # Broken rings of the setting sun and streaks of stylized clouds.
    for r in [111, 123, 142]:
        oval(295, 515, r, r, "#efadd8", 1)
    oval(295, 515, 98, 98, "#ffebae")
    for j in range(7):
        y = 486 + j * 12
        h = math.sqrt(98**2 - (y - 515) ** 2)
        line([(295 - h, y), (295 + h, y)], "#ffc095", 1 + j * 0.68)
    for x, y in [(8, 305), (420, 293), (165, 459), (-55, 492), (495, 478), (315, 544)]:
        for i in range(7):
            r = rng.randrange(7, 22)
            rect(x + i * 21, y - r, 52, r + 4, r // 2, "#fdb5cf")
        rect(x - 12, y + 10, 134, 3, 1, "#ffcfce")
    # Distant mountains, pine silhouettes, reflections and foreground rocks.
    for j, c in enumerate(["#b66eb0", "#8159ad", "#514387", "#342f6a"]):
        ridge = []
        for x in range(-2, 605, 3):
            y = 554 + j * 10 - (abs(x - 300) / 300) ** 1.55 * (179 - 27 * j)
            y += sin(x / 36 + j * 7) * 17 + cos(x / 12 + j) * 5 + rng.uniform(-3, 3)
            ridge.append((x, min(588, y)))
        poly([(0, 591), *ridge, (W, 591)], c)
        if j > 1:
            for x, y in ridge[::2]:
                h = rng.randint(8, 24)
                poly([(x - 6, y + 6), (x, y - h), (x + 6, y + 6)], c)
    line([(0, 591), (600, 591)], "#fbb7c8", 2)
    for _ in range(380):
        x, y = rng.randrange(600), rng.randrange(594, 701)
        c = rng.choice(["#c587b7", "#9574be", "#6a58af"]) if y < 637 else "#554593"
        if abs(x - 294) < rng.randrange(5, 66):
            c = "#ffbe93" if y < 631 else "#be81ae"
        line([(x, y), (x + rng.randrange(2, 32), y)], c)
    for sign in [-1, 1]:

        def edge(x, sign=sign):
            return x if sign == 1 else W - x

        poly(
            [
                (edge(x), y)
                for x, y in [
                    (0, 597),
                    (49, 618),
                    (68, 638),
                    (170, 656),
                    (104, 670),
                    (192, 696),
                    (270, 703),
                    (340, 744),
                    (0, 744),
                ]
            ],
            navy,
        )
        for j in range(10):
            x = edge(14 * j)
            y = 620 + 5 * j
            h = rng.randrange(34, 80) * (1 - j * 0.07)
            for k in range(3):
                poly(
                    [
                        (x - 12, y - k * h / 4),
                        (x, y - (k + 2) * h / 4),
                        (x + 12, y - k * h / 4),
                    ],
                    navy,
                )


def wordmark():
    text(32, 54, "Relaydesk", 27, white, 0, "lm")
    # Mark the course with a looping constellation instead of slide numbers.
    for k in range(4):
        star(484 + 22 * k, 55, 4 + 2 * (k % 2), [lilac, peach, mint, white][k])


def island(x, c, name):
    # Floating strata, tiny pine trees and an enamel server tower.
    for j in range(4):
        r = 83 - j * 12
        y = 458 + 13 * j
        oval(x, y + 11, r, 22, navy)
        oval(x, y + 7, r, 20, ["#5d4cb1", "#514093", "#403474", "#302769"][j])
        line([(x - r + 15, y + 19), (x - r + 29, y + 22)], lilac, 2)
    oval(x, 455, 92, 28, navy)
    oval(x, 452, 90, 25, c)
    oval(x, 453, 83, 20, "#574898")
    for dx, h in [(-66, 39), (62, 57), (75, 30), (-55, 61)]:
        u = x + dx
        for k in range(3):
            y = 451 - h * 0.22 * k
            poly([(u - 12, y), (u, y - h * 0.62), (u + 12, y)], navy)
            poly([(u, y), (u, y - h * 0.62), (u + 10, y)], "#8869b8")
    rect(x - 48, 354, 96, 109, 15, navy)
    rect(x - 43, 345, 86, 111, 12, c)
    rect(x - 43, 354, 86, 103, 10, navy)
    for i in range(3):
        y = 360 + i * 29
        rect(x - 38, y, 76, 25, 6, "#524997")
        rect(x - 38, y, 76, 20, 5, "#30295d")
        for j in range(4):
            line([(x + 5 + 6 * j, y + 6), (x + 5 + 6 * j, y + 14)], lilac, 2)
    rect(x - 23, 332, 46, 15, 6, navy)
    line([(x, 334), (x, 307)], navy, 5)
    oval(x, 306, 10, 10, navy)
    oval(x, 306, 6, 6, c)
    rect(x - 62, 472, 124, 39, 19, navy)
    text(x, 491, name, 21, c)


def captions(t):
    # Cut the type into a separate transparent layer for a subtle vertical drift.
    global d
    for start, en, sub, fa, desc in cues:
        end = next((q[0] for q in cues if q[0] > start), 60)
        if start <= t < end:
            a = ramp(t, start, start + 0.38) if start else 1
            b = ramp(t, end - 0.38, end) if end < 60 else 0
            fg = Image.new("RGBA", (W * S, 142 * S))
            old, d = d, ImageDraw.Draw(fg)
            msg, caption = (fa, desc) if persian else (en, sub)
            for y, phrase, size, color in [
                (45, msg, 43, white),
                (98, caption, 26, mint),
            ]:
                while font(size, -2 if persian else 0).getlength(phrase) > 535 * S:
                    size -= 1
                text(300, y, phrase, size, color)
            d = old
            if a - b < 1:
                fg.putalpha(fg.getchannel("A").point(lambda x, alpha=a - b: x * alpha))
            im.paste(fg, pt(0, 77 + 10 * (1 - a - b)), fg)
            break


def arch(f, upper):
    return 102 + 396 * f, 306 + (-72 if upper else 82) * sin(pi * f)


def bridge(t, upper):
    c = mint if upper else peach
    start, finish = (18.7, 21.6) if upper else (23.3, 26.4)
    f = ramp(t, start, finish)
    # The courier lays cable in opposite directions on its return trip.
    length = f * (1 - ramp(t, 57.7, 59.72))
    # Anticipate the flight with two faint, unfinished paths.
    if t < start or t > 58:
        strength = max(1 - ramp(t, 1.8, 3.8), ramp(t, 58, 60))
        if strength > 0:
            for j in range(19):
                x, y = arch((j + 0.5) / 19, upper)
                oval(x, y, 2 * strength, 2 * strength, c)
    if length <= 0:
        return
    pts = [
        arch(k / 120 if upper else 1 - k / 120, upper)
        for k in range(1 + round(length * 120))
    ]
    if len(pts) < 2:
        return
    for w, col in [(17, navy), (11, c), (5, blend(c, navy, 0.56))]:
        line(pts, col, w)
    for k in range(6):
        u = (k / 6 + t * (0.4 if upper else 0.3)) % 1
        if u < length:
            x, y = arch(u if upper else 1 - u, upper)
            oval(x, y, 4, 4, white)
    if length == 1 and 10 < t < 28.85:
        y = 234 if upper else 388
        p = gate(t, finish, 28.85, 0.35)
        if p < 0.95:
            oval(300, y, 70 * p, 19 * p, navy)
            return
        rect(230, y - 18, 140, 38, 19, navy, c)
        text(300, y, "Native" if upper else "BackPack", 22, c)


def badge(x, y, c, scale):
    if scale < 0.05:
        return
    r = 18 * scale
    oval(x, y, r + 3, r + 3, navy)
    oval(x, y, r, r, c)
    line(
        [(x - r * 0.54, y), (x - r * 0.16, y + r * 0.37), (x + r * 0.54, y - r * 0.4)],
        navy,
        4,
    )


def dock(t):
    # One physical device, from initial launch to profile delivery.
    open_amount = gate(t, 2.3, 8.65, 0.85) + gate(t, 27.1, 56.9, 0.9)
    h = round(190 * open_amount)
    y = 644 - h
    oval(300, 660, 114, 19, navy)
    oval(300, 653, 109, 16, mint)
    oval(300, 648, 109, 16, "#524399")
    if h > 2:
        rect(214, y, 172, h + 7, min(22, h // 2), navy)
        rect(219, y + 3, 162, h, min(20, h // 2), lilac)
        if h > 20:
            rect(225, y + 10, 150, h - 14, min(17, (h - 14) // 2), dark)
    if open_amount > 0.98:
        rect(276, y + 14, 48, 5, 2, "#4f4087")
        if t < 10:
            for j, (s, col) in enumerate(
                [("Web", white), ("Homebrew", peach), ("APT", mint)]
            ):
                p = ramp(t, 3.55 + j * 0.69, 3.98 + j * 0.69)
                a = y + 49 + j * 46
                if p:
                    rect(236, a - 17, 128 * p, 34, min(14, int(p * 58)), col)
                    if p > 0.98:
                        text(300, a, s, 20, navy)
        if 28 < t < 34:
            p = gate(t, 28, 34, 0.5)
            # Symbolic scanner corners and a link, no credential or functional QR.
            for u in (-1, 1):
                for v in (-1, 1):
                    line(
                        [
                            (300 + u * 24 * p, y + 90 + v * 45 * p),
                            (300 + u * 45 * p, y + 90 + v * 45 * p),
                            (300 + u * 45 * p, y + 90 + v * 24 * p),
                        ],
                        mint,
                        4,
                    )
            if p > 0.9:
                for k in [-1, 1]:
                    rect(
                        300 + k * 10 - 14,
                        y + 90 - 23 + k * 8,
                        28,
                        46,
                        13,
                        None,
                        white,
                        5,
                    )
                r = y + 90 + 37 * sin(3 * t)
                line([(251, r), (349, r)], peach, 3)
                text(300, y + 157, "VLESS", 21, white)
        if 33.65 < t < 39.85:
            for j in range(5):
                a = y + 37 + 30 * j
                p = gate(t, 33.65 + 0.65 * j, 39.65 + 0.04 * j, 0.43)
                if p:
                    rect(
                        238,
                        a - 12,
                        125 * p,
                        24,
                        min(10, int(p * 55)),
                        [mint, lilac, peach, white, pink][j],
                    )
                    if p > 0.98:
                        text(300, a, f"VLESS  {j + 1}", 17, navy)
        for t0, ext, col in [(40, ".conf", mint), (45, ".ovpn", peach)]:
            p = gate(t, t0 + 1.6, t0 + 4.45, 0.42)
            if p:
                badge(300, y + 63, col, p * 1.45)
                if p > 0.85:
                    text(300, y + 114, ext, 27, col)
                    text(300, y + 150, "وارد شد" if persian else "Imported", 18)
        if 49.8 < t < 56:
            p = gate(t, 49.8, 56, 0.6)
            for j in range(3):
                r = 46 * p
                oval(300, y + 86, r * abs(cos(t * 1.4 + j * pi / 3)), r, mint, 2)
            oval(300, y + 86, r, r, mint, 3)
            for j in [-1, 0, 1]:
                a = y + 86 + 22 * j * p
                line([(300 - r * 0.85, a), (300 + r * 0.85, a)], mint, 2)
            if t > 51:
                badge(338, y + 116, gold, ramp(t, 51, 51.4))
                text(
                    300,
                    y + 159,
                    "اتصال برقرار شد" if persian else "Connected",
                    20,
                    white,
                )
    rect(209, 639, 182, 16, 8, navy)
    rect(264, 644, 72, 5, 2, mint)


# Seconds, x, y, apparent scale, height of incoming arc.
flight = [
    (0, 300, 314, 1.22, 0),
    (1.6, 300, 322, 1.16, 0),
    (2.2, 304, 352, 1, 0),
    (3.4, 300, 391, 0.82, 0),
    (5, 309, 369, 0.84, 0),
    (6.9, 287, 389, 0.83, 18),
    (7.5, 326, 400, 0.8, 0),
    (9, 102, 249, 0.63, 39),
    (10, 102, 249, 0.63, 0),
    (11.8, 498, 249, 0.63, -90),
    (12.8, 498, 249, 0.63, 0),
    (13.55, 498, 270, 0.57, 0),
    (14.6, 492, 247, 0.68, 0),
    (16, 102, 270, 0.57, -66),
    (17, 102, 240, 0.74, 0),
    (18.25, 69, 301, 0.58, 0),
    (18.7, 102, 306, 0.52, 0),
    (21.6, 498, 306, 0.52, 0),
    (22.5, 528, 248, 0.72, 15),
    (23.3, 498, 306, 0.54, 0),
    (26.4, 102, 306, 0.54, 0),
    (27.5, 100, 252, 0.71, 14),
    (29, 300, 310, 0.76, 0),
    (30, 300, 303, 0.8, 0),
    (31.7, 304, 310, 0.65, 0),
    (33, 203, 306, 0.58, 33),
    (34.3, 400, 298, 0.56, 22),
    (35.2, 206, 310, 0.55, -30),
    (36.3, 402, 310, 0.55, 29),
    (37.4, 300, 306, 0.69, -14),
    (38.8, 299, 302, 0.72, 0),
    (40.1, 216, 301, 0.62, 25),
    (42.3, 385, 306, 0.61, 20),
    (43.6, 402, 300, 0.61, 0),
    (45.2, 386, 302, 0.61, 0),
    (47.3, 208, 302, 0.6, 24),
    (49, 298, 305, 0.67, -12),
    (50.5, 304, 302, 0.67, 0),
    (51.7, 495, 251, 0.62, 4),
    (53.6, 102, 251, 0.63, -76),
    (54.85, 103, 263, 0.61, 0),
    (55.85, 299, 342, 0.65, 2),
    (56.7, 388, 289, 0.73, 32),
    (57.65, 215, 295, 0.81, 33),
    (58.5, 300, 337, 1.05, 0),
    (59.25, 300, 301, 1.28, 0),
    (60, 300, 314, 1.22, 0),
]


def motion(t):
    t %= 60
    for a, b in itertools.pairwise(flight):
        if a[0] <= t < b[0]:
            p = ramp(t, a[0], b[0])
            x, y, z = [mix(a[k], b[k], p) for k in (1, 2, 3)]
            y -= b[4] * sin(pi * p)
            if a[0] in (18.7, 23.3):
                x, y = arch(p if a[0] == 18.7 else 1 - p, a[0] == 18.7)
            else:
                y += 4 * sin(t * pi) * (1 - gate(t, 18.3, 27, 0.4))
            y += 18 * gate(t, 28, 51.3, 0.8)
            # Come down with the mail as the camera tilts toward the device.
            y += 74 * gate(t, 30.25, 51, 1.55)
            return x, y, z


def pilot(t):
    global d
    x, y, z = motion(t)
    a, b, _ = motion(t - 0.08)
    u, v, _ = motion(t + 0.08)
    vx, vy = (u - a) / 50, (v - b) / 50
    turn = max(-1, min(1, vx))
    tilt = -14 * turn + 2 * sin(t * pi)
    # A scarf lags behind the body. Stitches trail the real flight path.
    for j in range(7, 0, -1):
        tx, ty, _ = motion(t - j * 0.078)
        r = (8 - j) * 0.76
        oval(tx, ty, r, r, gold if j % 2 else white)
    for k in range(2):
        pts = []
        for j in range(18):
            tx, ty, _ = motion(t - j * 0.018)
            pts.append(
                (
                    tx - 27 * z * turn - j * z * 2.7 * turn + k * 6,
                    ty + (33 + j * 1.6 + 6 * sin(8 * t - j * 0.38 + k)) * z,
                )
            )
        line(pts, [pink, gold][k], max(1, z * (10 - k * 5)))
    canvas = Image.new("RGBA", pt(200, 190))
    old, d = d, ImageDraw.Draw(canvas)
    # Ear fins flap out of phase. Boots and aerial follow after takeoff.
    for side in (-1, 1):
        for j in range(3):
            cx = 100 + side * (59 - j * 5)
            cy = 86 + j * 13 + sin(11 * t - j * 0.62) * 7
            oval(cx, cy, 21 - j * 3, 9, navy)
            oval(cx, cy, 18 - j * 3, 6, white)
        oval(100 + side * 22, 135 + sin(6 * t + side) * 4, 12, 10, navy)
        oval(100 + side * 22, 133 + sin(6 * t + side) * 4, 9, 7, peach)
    tip = 100 - 11 * turn + 6 * sin(4 * t)
    line([(100, 62), (tip, 29)], navy, 5)
    oval(tip, 29, 10, 10, navy)
    oval(tip, 29, 7, 7, gold)
    oval(tip - 2, 27, 3, 3, white)
    rect(47, 45, 106, 92, 39, navy)
    rect(51, 49, 98, 83, 36, "#fba243")
    rect(53, 49, 94, 72, 35, gold)
    rect(67, 54, 40, 6, 3, white)
    for side in (-1, 1):
        rect(93 + side * 50, 77, 14, 30, 7, navy)
        rect(96 + side * 50, 81, 8, 21, 4, pink)
    cx = 100 + 7 * turn
    rect(cx - 42, 66, 84, 54, 24, dark)
    rect(cx - 34, 70, 56, 5, 3, "#433978")
    blink = max(0.12, min(1, abs(sin(t * pi / 3 + 0.9)) * 9))
    for side in (-1, 1):
        ex = cx + side * 18 + turn * 6
        if 51 < t < 58.7 or 36.9 < t < 38.3:
            line([(ex - 6, 97), (ex, 90), (ex + 6, 97)], mint, 4)
        else:
            oval(ex, 92 + 3 * vy, 5, 10 * blink, mint)
            if blink > 0.7:
                oval(ex - 1, 87 + 3 * vy, 2, 2, white)
        oval(cx + side * 27, 104, 4, 2, pink)
    line([(cx - 6, 102), (cx - 2, 106), (cx + 2, 106), (cx + 6, 102)], white, 2)
    d = old
    impact = sum(
        math.exp(-(((t - k) / 0.115) ** 2)) for k in (13.55, 16, 21.6, 26.4, 50.5)
    )
    squash = 1 + impact * 0.19 - 0.08 * min(abs(vy), 1)
    sprite = canvas.resize(
        pt(200 * z * squash, 190 * z / squash), Image.Resampling.BICUBIC
    )
    sprite = sprite.rotate(tilt, resample=Image.Resampling.BICUBIC)
    im.paste(sprite, pt(x - 100 * z * squash, y - 95 * z / squash), sprite)


def cargo(t):
    # The envelope is handed off from the messenger to the phone.
    for start, label, col, side in [
        (29.75, "", white, 0),
        (40, ".conf", mint, -1),
        (45, ".ovpn", peach, 1),
    ]:
        f = gate(t, start, start + 2.35, 0.35)
        if f <= 0:
            continue
        p = easeInOutSine(max(0, min(1, (t - start - 0.65) / 1.47)))
        x = 300 + side * (1 - p) * 81
        y = 371 + 58 * gate(t, 31, 50, 0.6) + 134 * p
        if label:
            w, h = 55 * f, 39 * f
            rect(x - w, y - h, 2 * w, 2 * h, round(10 * f), white, navy, 3)
            poly(
                [
                    (x + w - 21 * f, y - h),
                    (x + w, y - h + 21 * f),
                    (x + w - 21 * f, y - h + 21 * f),
                ],
                navy,
            )
            if f > 0.85:
                text(x, y + 5, label, 23, navy)
        else:
            w, h = 44 * f, 28 * f
            rect(x - w, y - h, 2 * w, 2 * h, round(6 * f), col, navy, 3)
            line([(x - w, y - h), (x, y + 6 * f), (x + w, y - h)], navy, 3)
            oval(x, y + 4, 8 * f, 8 * f, pink)
    for j in range(5):
        end = 34.03 + 0.65 * j
        p = ramp(t, end - 1.08, end)
        if 0 < p < 1:
            x, y, _ = motion(end - 1.08)
            x = mix(x, 300, p) + (-1) ** j * 69 * sin(p * pi)
            y = mix(y, 491 + 30 * j, p)
            oval(x, y, 18, 18, navy)
            oval(x, y, 15, 15, [mint, lilac, peach, white, pink][j])
            text(x, y, str(j + 1), 19, navy)


def track(t):
    # A single virtual camera follows the two handoffs and tracks the courier
    # from one antenna to the other. The top strip stays in screen space.
    global im, d
    launch = gate(t, 2.4, 8.35, 1.15)
    inspect = gate(t, 12.25, 18.55, 1.12)
    delivery = gate(t, 28, 52.2, 1.35)
    close = gate(t, 30.25, 51, 1.55)
    scale = 1 + 0.17 * launch + 0.58 * inspect + 0.17 * delivery + 0.36 * close
    if scale > 1:
        excess = W * (1 - 1 / scale)
        x = excess * (0.5 + 0.48 * inspect * (1 - 2 * ramp(t, 14.6, 16)))
        y = (
            H
            * (1 - 1 / scale)
            * (0.62 * launch + 0.20 * inspect + 0.53 * delivery + 0.15 * close)
        )
        # Work at twice display resolution until the final antialiasing pass.
        im = im.resize(
            im.size,
            Image.Resampling.BILINEAR,
            box=(x * S, y * S, (x + W / scale) * S, (y + H / scale) * S),
        )
        im.paste(head, (0, 0), feather)
        d = ImageDraw.Draw(im)


@lru_cache(maxsize=24)
def lamp(radius, color):
    # Radial falloff, drawn additively over only the area touched by the light.
    size = radius * 2 * S
    mask = Image.radial_gradient("L").point(lambda x: round(255 * (1 - x / 255) ** 3))
    mask = mask.resize((size, size), Image.Resampling.BILINEAR)
    return Image.composite(
        Image.new("RGB", mask.size, color), Image.new("RGB", mask.size), mask
    )


def light(x, y, r, c):
    x, y = pt(x - r, y - r)
    box = x, y, x + 2 * r * S, y + 2 * r * S
    im.paste(ImageChops.add(im.crop(box), lamp(r, c)), (x, y))


def lighting(t):
    x, y, _ = motion(t)
    light(x, y, 92, "#ab5722")
    for start, u, col in [(13.55, 498, "#ff6428"), (16, 102, "#1fa794")]:
        if start < t < start + 1.25:
            rad = round(8 * gate(t, start, start + 1.25, 0.36))
            if rad:
                light(u, 306, rad * 14, col)
    for start in [31.5, 34.03, 34.68, 35.33, 35.98, 36.63, 41.8, 46.8, 51]:
        if start < t < start + 0.61:
            light(
                300,
                478,
                12 + round(8 * gate(t, start, start + 0.61, 0.3)) * 9,
                "#226b77",
            )
    # The return signal blooms into two showers of tiny, hand-timed stars.
    for j, (u, v, c) in enumerate(
        [(467, 330, peach), (129, 316, mint), (401, 296, gold)]
    ):
        p = (t - 54.9 - j * 0.86) / 1.45
        if 0 < p < 1:
            for k in range(18):
                a = k * 2 * pi / 18
                r = (69 + 29 * (k % 2)) * easeOutCubic(p)
                bx = u + r * cos(a)
                by = v + r * sin(a) + 65 * p * p
                star(bx, by, (1 - p) * (4 + k % 4), c)
                line(
                    [
                        (bx, by),
                        (bx - 10 * (1 - p) * cos(a), by - 10 * (1 - p) * sin(a)),
                    ],
                    white,
                    1,
                )
    if t < 2.8 or t > 58.45:
        # The letter the courier carries at the very start of the loop.
        p = max(1 - ramp(t, 1.8, 2.8), ramp(t, 58.45, 59.94))
        w = 47 * p
        h = w * 0.64
        v = y + 90
        rect(x - w, v - h, w * 2, h * 2, round(7 * p), white, navy, 3)
        line([(x - w, v - h), (x, v + 6 * p), (x + w, v - h)], navy, 3)
        oval(x, v, 9 * p, 9 * p, pink)


def frame(t):
    global im, d
    im = background.copy()
    # The nearer islands move faster than the distant ridge on the lateral pan.
    shift = round(34 * gate(t, 12.25, 18.55, 1.12) * (1 - 2 * ramp(t, 14.6, 16)))
    if shift:
        im = im.crop((80 - shift, 0, W * S + 80 - shift, H * S))
    else:
        im = im.crop((80, 0, W * S + 80, H * S))
    im.paste(towers, (0, 0), towers)
    d = ImageDraw.Draw(im)
    for j, (x, y) in enumerate(
        [
            (39, 219),
            (545, 257),
            (411, 285),
            (167, 240),
            (43, 334),
            (557, 356),
            (290, 250),
        ]
    ):
        star(x, y, 4 + 2 * sin(t * pi + j), white)
    for j in range(5):
        x = 300 + sin(0.5 * t * pi + j) * min(176, 106 + j * 26)
        y = 625 + j * 12
        line([(x, y), (x + 18, y)], "#ffccac", 1.5)
    for x, c in [(102, mint), (498, peach)]:
        for j in range(3):
            oval(x - 22, 370 + 29 * j, 4, 4, c if sin(5 * t + j + x) > -0.6 else lilac)
        for k in range(2):
            r = 10 + 23 * ((0.75 * t + k * 0.5) % 1)
            d.arc([pt(x - r, 306 - r), pt(x + r, 306 + r)], 210, 330, c, 2 * S)
        start = 16 if x == 102 else 13.55
        badge(x + 42, 351, c, gate(t, start, 59.7, 0.32))
    bridge(t, True)
    bridge(t, False)
    dock(t)
    lighting(t)
    cargo(t)
    pilot(t)
    for event in [9, 11.8, 13.55, 16, 21.6, 26.4, 37.4, 51, 55]:
        p = (t - event) / 0.7
        if 0 < p < 1:
            x, y, _ = motion(event)
            for k in range(7):
                a = k * 2 * pi / 7
                r = 36 + 40 * easeOutCubic(p)
                star(x + r * cos(a), y + r * sin(a), 6 * sin(pi * p), gold)
    track(t)
    wordmark()
    captions(t)
    return im.resize((W, H), Image.Resampling.LANCZOS)


def render():
    if "--proof" in sys.argv:
        proof = Image.new("RGB", (1200, 1488))
        for i, t in enumerate(
            [
                0,
                5,
                9,
                13.7,
                15.4,
                16.3,
                20,
                26.8,
                30.7,
                32,
                36.5,
                38,
                41,
                46.6,
                50.9,
                58,
            ]
        ):
            proof.paste(frame(t).resize((300, 372)), (300 * (i % 4), 372 * (i // 4)))
        proof.save(stem + "-proof.png")
        return
    with tempfile.TemporaryDirectory() as tmp:
        movie = tmp + "/tour.mkv"
        cmd = ["ffmpeg", "-v", "error", "-y"]
        proc = subprocess.Popen(
            [
                *cmd,
                "-f",
                "rawvideo",
                "-s",
                f"{W}x{H}",
                "-pix_fmt",
                "rgb24",
                "-r",
                str(FPS),
                "-i",
                "-",
                "-c:v",
                "ffv1",
                movie,
            ],
            stdin=subprocess.PIPE,
        )
        for n in range(60 * FPS):
            pic = frame(n / FPS)
            if not n:
                pic.save(out / f"{stem}.webp", quality=95)
            proc.stdin.write(pic.tobytes())
        proc.stdin.close()
        if proc.wait():
            raise SystemExit(1)
        subprocess.run(
            [
                *cmd,
                "-i",
                movie,
                "-pix_fmt",
                "yuv420p",
                "-c:v",
                "libx264",
                "-crf",
                "18",
                "-movflags",
                "+faststart",
                "-an",
                str(out / f"{stem}.mp4"),
            ],
            check=True,
        )
        # Keep the README edition light enough to load on mobile.
        # First quantize at 10 fps, then downsample the indexed frames to
        # 12 centiseconds per frame. Both rates divide the minute exactly.
        for n, (filters, colors) in enumerate(
            [
                ("fps=10,scale=460:-1:flags=lanczos", 160),
                ("fps=25/3,scale=412:-1:flags=lanczos", 128),
            ]
        ):
            source = tmp + "/small.mkv"
            palette = tmp + "/colors.png"
            dest = str(out / f"{stem}.gif") if n else tmp + "/preview.gif"
            subprocess.run(
                [*cmd, "-i", movie, "-vf", filters, "-c:v", "ffv1", source], check=True
            )
            subprocess.run(
                [*cmd, "-i", source, "-vf", f"palettegen=max_colors={colors}", palette],
                check=True,
            )
            subprocess.run(
                [
                    *cmd,
                    "-i",
                    source,
                    "-i",
                    palette,
                    "-lavfi",
                    "paletteuse=dither=none:diff_mode=rectangle",
                    "-loop",
                    "0",
                    dest,
                ],
                check=True,
            )
            movie = dest


if __name__ == "__main__":
    im = Image.new("RGB", pt(W, H))
    d = ImageDraw.Draw(im)
    backdrop()
    head = im.crop((0, 0, W * S, 212 * S))
    feather = Image.new("L", head.size, 255)
    for k in range(180 * S, 212 * S):
        ImageDraw.Draw(feather).line(
            [(0, k), (W * S, k)], round(255 * ramp(k, 212 * S, 180 * S))
        )

    background = im.resize((W * S + 160, H * S), Image.Resampling.LANCZOS)
    towers = Image.new("RGBA", im.size)
    d = ImageDraw.Draw(towers)
    island(102, mint, "ایران" if persian else "Iran")
    island(498, peach, "خارج" if persian else "Foreign")
    render()
