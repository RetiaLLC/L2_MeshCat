#!/usr/bin/env python3
"""Draw a simulated picture of the launcher's boot screen on the Wio Tracker L2.

This is not a capture from a device. It repeats, on a computer, the drawing steps
of initDisplay() and drawBootAppShortcuts() in bmorcelli/Launcher 3.1.0
(src/display.cpp) for a 320x240 touch screen, with the launcher's default colours.

usage: draw_boot_screen.py GLCDFONT_C OUT_PNG [last-app-name]

GLCDFONT_C is glcdfont.c from the Adafruit GFX library, the classic 5x7 font the
launcher's text uses. Needs Pillow.
"""
import random
import re
import sys
from PIL import Image, ImageDraw, ImageFont

font_c, out_png = sys.argv[1], sys.argv[2]
last_app = sys.argv[3] if len(sys.argv) > 3 else "Meshtastic"
src = open(font_c).read()
FONT = [int(v, 16) for v in re.findall(r"0x[0-9A-Fa-f]{2}", src[src.index("{", src.index("font[]")):])][:1280]

W, H = 320, 240                    # panel, landscape
LW, LH, FP, FM, FG = 6, 8, 1, 2, 3  # cell size and the small/medium/big text sizes
TFT_W, TFT_H = W, H - (FM * LH + 4)  # touch builds keep a strip at the bottom


def rgb565(v):
    return ((v >> 11) * 255 // 31, ((v >> 5) & 63) * 255 // 63, (v & 31) * 255 // 31)


FGC, BGC, ALC = rgb565(0x07E0), rgb565(0x0000), rgb565(0xF800)
ODD, EVEN = rgb565(12485), rgb565(13029)
APPS = ["Meshtastic", "MeshCore", "Ratspeak"]

img = Image.new("RGB", (W, H), BGC)
d = ImageDraw.Draw(img)


def text(s, x, y, size, color, bg=None):
    for ch in s:
        if bg is not None:
            d.rectangle([x, y, x + LW * size - 1, y + LH * size - 1], fill=bg)
        for col in range(5):
            bits = FONT[ord(ch) * 5 + col]
            for row in range(8):
                if bits >> row & 1:
                    d.rectangle([x + col * size, y + row * size,
                                 x + (col + 1) * size - 1, y + (row + 1) * size - 1], fill=color)
        x += LW * size


def centre(s, cx, y, size, color, bg=None):
    text(s, cx - len(s) * LW * size // 2, y, size, color, bg)


def round_rect(x, y, w, h, r, color):
    d.rounded_rectangle([x, y, x + w - 1, y + h - 1], radius=r, outline=color)


# drawBootAppShortcuts(): one card per installed app, first five letters of its name.
box_h = LH * FM + 8
cols = min((TFT_W - 8) // (box_h * 2), len(APPS))
box_w = (TFT_W - 8) // cols


def cards():
    for i, name in enumerate(APPS):
        x, y = 4 + (i % cols) * box_w, 4 + (i // cols) * (box_h + 2)
        round_rect(x, y, box_w - 2, box_h, 3, FGC)
        centre(name[:5].upper(), x + (box_w - 2) // 2, y + box_h // 2 - LH * FM // 2, FM, FGC, BGC)
        text(str(i + 1), x + 2, y + 1, FP, ALC, BGC)
    rows = (len(APPS) + cols - 1) // cols
    return 4 + rows * (box_h + 2)


# initDisplay(): each pass redraws the frame and cards, changes about one cell in
# forty of the digit field, then draws the title and the last app's name on top.
rng = random.Random(2)
for frame in range(45):
    round_rect(3, 3, TFT_W - 6, TFT_H - 6, 5, FGC)
    top = cards() + 2
    y = top
    while y < TFT_H - (LH + 4):
        x = 10
        while x < TFT_W - (LW * FP + 4):
            cor = rng.randrange(0, 11)
            if rng.randrange(0, 40) == 0:
                if cor == 10:
                    text(" ", x, y, FP, BGC, BGC)
                else:
                    text(str(cor), x, y, FP, ODD if cor & 1 else EVEN, BGC)
            x += LW * FP
        y += LH * FP
    title = "Launcher"
    tx, ty = (TFT_W - len(title) * LW * FG) // 2, TFT_H // 2 - 10
    for dx in range(-3, 4):
        for dy in range(-3, 4):
            if dx or dy:
                text(title, tx + dx, ty + dy, FG, BGC)
    text(title, tx, ty, FG, FGC)
    centre(" " + last_app + " ", TFT_W // 2, int(TFT_H - (1.5 * (FM * LH) + 10)), FM, FGC, BGC)

# Enlarge, and label the picture outside the screen area so it cannot pass for a photo.
scale, strip = 2, 26
out = Image.new("RGB", (W * scale, H * scale + strip), (32, 32, 32))
out.paste(img.resize((W * scale, H * scale), Image.NEAREST), (0, 0))
note = "Simulated from the launcher's screen code. Not a photo of the device."
ImageDraw.Draw(out).text((8, H * scale + 5), note, fill=(200, 200, 200), font=ImageFont.load_default(13))
out.save(out_png)
print(out_png, out.size)
