#!/usr/bin/env python3
"""THE WORLD IN ONE DAY - Saturday 28 November 2026 in one image.
Stdlib-only deterministic PNG renderer. Draws on a 2048x2048 canvas and
box-downscales to 1024x1024 for smooth anti-aliased output.
Writes only to $MAKEFUN_OUTPUT_DIR/entry.png (default /output)."""
import os, sys, zlib, struct, binascii

SS = 2                      # supersample factor
FW, FH = 1024, 1024         # final size
W = FW * SS                 # canvas size
NOISE = 1                   # grain amplitude (tuned for file-size band)

CREAM = (247, 241, 227)
PAPER = (252, 249, 240)
INK = (26, 23, 18)
RED = (179, 53, 43)
DRED = (138, 34, 26)
MUT = (110, 100, 84)
LINE = (196, 186, 160)
TAN = (228, 218, 192)
SKY1 = (250, 214, 160)
SKY2 = (198, 220, 235)

CHIP = {
    "OFFICIAL": (38, 64, 120),
    "CONFIRMED": (34, 110, 60),
    "REPORTED": (178, 116, 18),
    "CLAIM": (128, 44, 110),
    "PENDING": (92, 102, 118),
    "FORECAST": (18, 118, 130),
}

buf = bytearray(bytes(CREAM) * (W * W))
CLIP = [0, 0, FW, FH]

def _cx(v): return int(round(v * SS))

def rect(x, y, w, h, c):
    x0 = max(_cx(x), _cx(CLIP[0])); y0 = max(_cy(y), _cy(CLIP[1]))
    x1 = min(_cx(x + w), _cx(CLIP[2])); y1 = min(_cy(y + h), _cy(CLIP[3]))
    if x1 <= x0 or y1 <= y0: return
    row = bytes(c) * (x1 - x0)
    n = len(row)
    for yy in range(y0, y1):
        i = (yy * W + x0) * 3
        buf[i:i + n] = row

def _cy(v): return int(round(v * SS))

def grad(x, y, w, h, c1, c2):
    y0 = _cy(y); y1 = _cy(y + h)
    x0 = max(_cx(x), _cx(CLIP[0])); x1 = min(_cx(x + w), _cx(CLIP[2]))
    if x1 <= x0: return
    for yy in range(y0, y1):
        if yy < _cy(CLIP[1]) or yy >= _cy(CLIP[3]): continue
        t = (yy - y0) / max(1, (y1 - y0 - 1))
        c = tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))
        row = bytes(c) * (x1 - x0)
        i = (yy * W + x0) * 3
        buf[i:i + len(row)] = row

def circle(cx, cy, r, c):
    x0 = max(_cx(cx - r), _cx(CLIP[0])); x1 = min(_cx(cx + r), _cx(CLIP[2]))
    y0 = max(_cy(cy - r), _cy(CLIP[1])); y1 = min(_cy(cy + r), _cy(CLIP[3]))
    ccx, ccy, rr = cx * SS, cy * SS, r * SS
    bts = bytes(c)
    for yy in range(y0, y1):
        dy = yy - ccy
        rem = rr * rr - dy * dy
        if rem < 0: continue
        dx = int(rem ** 0.5)
        xa = max(int(ccx - dx), x0); xb = min(int(ccx + dx), x1)
        if xb <= xa: continue
        row = bts * (xb - xa)
        i = (yy * W + xa) * 3
        buf[i:i + len(row)] = row

def poly(pts, c):
    P = [(px * SS, py * SS) for px, py in pts]
    ys = [p[1] for p in P]
    y0 = max(int(min(ys)), _cy(CLIP[1])); y1 = min(int(max(ys)) + 1, _cy(CLIP[3]))
    bts = bytes(c)
    n = len(P)
    for yy in range(y0, y1):
        yc = yy + 0.5
        xs = []
        for i in range(n):
            xa, ya = P[i]; xb, yb = P[(i + 1) % n]
            if (ya <= yc < yb) or (yb <= yc < ya):
                xs.append(xa + (yc - ya) * (xb - xa) / (yb - ya))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            xa = max(int(xs[i]), _cx(CLIP[0])); xb = min(int(xs[i + 1]), _cx(CLIP[2]))
            if xb <= xa: continue
            row = bts * (xb - xa)
            j = (yy * W + xa) * 3
            buf[j:j + len(row)] = row

def line(x1, y1, x2, y2, c, th=1.2):
    steps = int(max(abs(x2 - x1), abs(y2 - y1)) * SS) + 1
    for i in range(steps + 1):
        t = i / steps
        rect(x1 + (x2 - x1) * t - th / 2, y1 + (y2 - y1) * t - th / 2, th, th, c)

# ---------------- font (5x7) ----------------
F = {
"A":"01110 10001 10001 11111 10001 10001 10001","B":"11110 10001 10001 11110 10001 10001 11110",
"C":"01110 10001 10000 10000 10000 10001 01110","D":"11100 10010 10001 10001 10001 10010 11100",
"E":"11111 10000 10000 11110 10000 10000 11111","F":"11111 10000 10000 11110 10000 10000 10000",
"G":"01110 10001 10000 10111 10001 10001 01111","H":"10001 10001 10001 11111 10001 10001 10001",
"I":"01110 00100 00100 00100 00100 00100 01110","J":"00111 00010 00010 00010 00010 10010 01100",
"K":"10001 10010 10100 11000 10100 10010 10001","L":"10000 10000 10000 10000 10000 10000 11111",
"M":"10001 11011 10101 10101 10001 10001 10001","N":"10001 10001 11001 10101 10011 10001 10001",
"O":"01110 10001 10001 10001 10001 10001 01110","P":"11110 10001 10001 11110 10000 10000 10000",
"Q":"01110 10001 10001 10001 10101 10010 01101","R":"11110 10001 10001 11110 10100 10010 10001",
"S":"01111 10000 10000 01110 00001 00001 11110","T":"11111 00100 00100 00100 00100 00100 00100",
"U":"10001 10001 10001 10001 10001 10001 01110","V":"10001 10001 10001 10001 10001 01010 00100",
"W":"10001 10001 10001 10101 10101 10101 01010","X":"10001 01010 00100 00100 00100 01010 10001",
"Y":"10001 01010 00100 00100 00100 00100 00100","Z":"11111 00001 00010 00100 01000 10000 11111",
"0":"01110 10001 10011 10101 11001 10001 01110","1":"00100 01100 00100 00100 00100 00100 01110",
"2":"01110 10001 00001 00010 00100 01000 11111","3":"11111 00010 00100 00010 00001 10001 01110",
"4":"00010 00110 01010 10010 11111 00010 00010","5":"11111 10000 11110 00001 00001 10001 01110",
"6":"00110 01000 10000 11110 10001 10001 01110","7":"11111 00001 00010 00100 01000 01000 01000",
"8":"01110 10001 10001 01110 10001 10001 01110","9":"01110 10001 10001 01111 00001 00010 01100",
" ":"00000 00000 00000 00000 00000 00000 00000",".":"00000 00000 00000 00000 00000 01100 01100",
",":"00000 00000 00000 00000 01100 00100 01000","'":"00100 00100 01000 00000 00000 00000 00000",
":":"00000 01100 01100 00000 01100 01100 00000",";":"00000 01100 01100 00000 01100 00100 01000",
"!":"00100 00100 00100 00100 00100 00000 00100","?":"01110 10001 00001 00110 00100 00000 00100",
"-":"00000 00000 00000 01110 00000 00000 00000","$":"00100 01111 10100 01110 00101 11110 00100",
"%":"11001 11010 00010 00100 01000 01011 10011","&":"01100 10010 10100 01000 10101 10010 01101",
"/":"00001 00010 00010 00100 01000 01000 10000","(":"00010 00100 01000 01000 01000 00100 00010",
")":"01000 00100 00010 00010 00010 00100 01000","+":"00000 00100 00100 01110 00100 00100 00000",
"~":"00000 00000 01001 10110 00000 00000 00000","*":"00000 00100 10101 01110 10101 00100 00000",
"\u00b7":"00000 00000 00000 01100 01100 00000 00000",
}
GLYPH = {k: v.split() for k, v in F.items()}

def tw(s, u):
    return (len(s) * 6 - 1) * u if s else 0

def text(x, y, s, u, c, bold=False, align="l"):
    s = s.upper()
    w = tw(s, u)
    if align == "c": x -= w / 2
    elif align == "r": x -= w
    cx = x
    for ch in s:
        g = GLYPH.get(ch, GLYPH[" "])
        for r in range(7):
            row = g[r]
            for col in range(5):
                if row[col] == "1":
                    rect(cx + col * u, y + r * u, u, u, c)
                    if bold: rect(cx + col * u + u * 0.45, y + r * u, u, u, c)
        cx += 6 * u
    return w

def wrap(s, n):
    out, cur = [], ""
    for wd in s.split():
        if len(cur) + (1 if cur else 0) + len(wd) <= n: cur = (cur + " " + wd).strip()
        else: out.append(cur); cur = wd
    if cur: out.append(cur)
    return out

def para(x, y, s, u, c, maxc, lh, bold=False, maxlines=99):
    for i, ln in enumerate(wrap(s, maxc)[:maxlines]):
        text(x, y + i * lh, ln, u, c, bold)
    return y + min(len(wrap(s, maxc)), maxlines) * lh

def set_clip(x, y, w, h):
    CLIP[0], CLIP[1], CLIP[2], CLIP[3] = x, y, x + w, y + h

def no_clip():
    CLIP[0], CLIP[1], CLIP[2], CLIP[3] = 0, 0, FW, FH

def box(x, y, w, h, fill=PAPER, edge=LINE):
    rect(x, y, w, h, fill)
    rect(x, y, w, 1.2, edge); rect(x, y + h - 1.2, w, 1.2, edge)
    rect(x, y, 1.2, h, edge); rect(x + w - 1.2, y, 1.2, h, edge)

def chip(x, y, label, u=1.05):
    w = tw(label, u) + 8
    rect(x, y, w, 7 * u + 3.5, CHIP[label])
    text(x + 4, y + 1.8, label, u, (255, 255, 255), True)
    return w

def badge(x, y, n):
    circle(x, y, 9, DRED)
    s = str(n)
    text(x - tw(s, 1.5) / 2, y - 5.2, s, 1.5, (255, 255, 255), True)

# ---------------- scenes ----------------
def sc_hero(x, y, w, h):
    set_clip(x, y, w, h)
    grad(x, y, w, h, (246, 205, 150), (214, 226, 232))
    circle(x + w * 0.80, y + h * 0.30, 13, (250, 226, 150))
    poly([(x, y + h * 0.52), (x + w * 0.22, y + h * 0.30), (x + w * 0.42, y + h * 0.52)], (128, 118, 132))
    poly([(x + w * 0.30, y + h * 0.52), (x + w * 0.55, y + h * 0.26), (x + w * 0.80, y + h * 0.52)], (108, 100, 118))
    poly([(x + w * 0.62, y + h * 0.52), (x + w * 0.85, y + h * 0.34), (x + w, y + h * 0.52)], (122, 112, 126))
    rect(x, y + h * 0.52, w, h * 0.48, (196, 178, 128))
    rect(x, y + h * 0.60, w, h * 0.40, (172, 160, 110))
    # blast cloud beside school
    bx, by = x + w * 0.60, y + h * 0.50
    for dx, dy, r, c in [(0, 0, 13, (120, 110, 100)), (10, -8, 16, (140, 130, 118)), (24, -16, 19, (158, 148, 134)),
                         (36, -26, 22, (172, 162, 146)), (48, -38, 24, (186, 176, 160)), (16, 2, 11, (105, 96, 88)),
                         (30, -6, 14, (146, 136, 122))]:
        circle(bx + dx, by + dy, r, c)
    circle(bx + 2, by + 4, 8, (240, 150, 60)); circle(bx + 2, by + 4, 4.5, (250, 190, 90))
    # schoolhouse
    sx, sy = x + w * 0.16, y + h * 0.56
    rect(sx, sy, 74, 30, (238, 232, 216)); poly([(sx - 5, sy), (sx + 37, sy - 16), (sx + 79, sy)], (150, 60, 48))
    rect(sx + 30, sy + 12, 12, 18, (90, 70, 55)); rect(sx + 8, sy + 8, 11, 11, (120, 160, 190)); rect(sx + 55, sy + 8, 11, 11, (120, 160, 190))
    line(sx + 37, sy - 16, sx + 37, sy - 27, INK, 1.2); rect(sx + 37, sy - 27, 13, 8, RED)
    # depot shed
    rect(x + w * 0.47, y + h * 0.60, 40, 22, (150, 138, 120)); poly([(x + w * 0.47 - 3, y + h * 0.60), (x + w * 0.47 + 20, y + h * 0.60 - 9), (x + w * 0.47 + 43, y + h * 0.60)], (110, 100, 88))
    # road + ambulance
    rect(x, y + h * 0.86, w, h * 0.14, (120, 112, 100))
    ax, ay = x + w * 0.30, y + h * 0.74
    rect(ax, ay, 44, 15, (245, 245, 245)); rect(ax + 32, ay + 4, 12, 11, (235, 235, 235))
    rect(ax + 19, ay + 3, 4, 10, RED); rect(ax + 17, ay + 5.5, 8, 3, RED)
    circle(ax + 10, ay + 16, 4, INK); circle(ax + 36, ay + 16, 4, INK)
    # scattered schoolbags
    for dx, c in [(0, RED), (14, (40, 90, 170)), (28, (40, 140, 80)), (44, (230, 160, 40))]:
        rect(x + w * 0.08 + dx, y + h * 0.70, 8, 6, c)
    no_clip()

def sc_balloon(x, y, w, h):
    set_clip(x, y, w, h)
    grad(x, y, w, h, (170, 205, 235), (225, 238, 248))
    for i, bh in enumerate([16, 24, 13, 20]):
        rect(x + 6 + i * 22, y + h - bh, 16, bh, (120, 130, 145))
    circle(x + w * 0.52, y + h * 0.36, 17, (225, 90, 70))
    circle(x + w * 0.52, y + h * 0.36, 17, (225, 90, 70))
    poly([(x + w * 0.52 - 17, y + h * 0.36), (x + w * 0.52, y + h * 0.36 + 15), (x + w * 0.52 + 17, y + h * 0.36)], (200, 70, 55))
    rect(x + w * 0.52 - 12, y + h * 0.36 - 17, 24, 34, (240, 170, 60))
    line(x + w * 0.52 - 8, y + h * 0.36 + 13, x + w * 0.52 - 3, y + h * 0.36 + 24, INK, 1)
    line(x + w * 0.52 + 8, y + h * 0.36 + 13, x + w * 0.52 + 3, y + h * 0.36 + 24, INK, 1)
    rect(x + w * 0.52 - 5, y + h * 0.36 + 24, 10, 6, (120, 85, 50))
    for i in range(9):
        circle(x + 12 + i * 16, y + h - 4, 2.2, (70, 70, 90))
    no_clip()

def sc_drones(x, y, w, h):
    set_clip(x, y, w, h)
    grad(x, y, w, h, (16, 22, 44), (44, 54, 84))
    poly([(x + w * 0.18, y + h), (x + w * 0.34, y + h * 0.18), (x + w * 0.44, y + h)], (90, 110, 140))
    poly([(x + w * 0.78, y + h), (x + w * 0.60, y + h * 0.30), (x + w * 0.50, y + h)], (70, 88, 118))
    for i, bh in enumerate([13, 19, 10, 16, 12]):
        rect(x + 4 + i * 29, y + h - bh, 20, bh, (8, 10, 20))
    for dx, dy in [(0.22, 0.22), (0.45, 0.14), (0.66, 0.26), (0.84, 0.16)]:
        dxp, dyp = x + w * dx, y + h * dy
        line(dxp - 6, dyp, dxp + 6, dyp, (200, 205, 215), 1.4)
        line(dxp, dyp - 4, dxp, dyp + 4, (200, 205, 215), 1.4)
        circle(dxp, dyp, 1.8, RED)
    circle(x + w * 0.88, y + h * 0.14, 4, (235, 238, 220))
    no_clip()

def sc_clinic(x, y, w, h):
    set_clip(x, y, w, h)
    grad(x, y, w, h, (214, 200, 168), (232, 220, 190))
    rect(x, y + h * 0.72, w, h * 0.28, (196, 178, 140))
    poly([(x + w * 0.30, y + h * 0.18), (x + w * 0.12, y + h * 0.74), (x + w * 0.48, y + h * 0.74)], (242, 240, 234))
    poly([(x + w * 0.30, y + h * 0.18), (x + w * 0.30, y + h * 0.74), (x + w * 0.48, y + h * 0.74)], (228, 224, 214))
    rect(x + w * 0.30 - 2, y + h * 0.38, 4, 13, RED); rect(x + w * 0.30 - 6.5, y + h * 0.38 + 4.5, 13, 4, RED)
    ax, ay = x + w * 0.60, y + h * 0.60
    rect(ax, ay, 46, 14, (245, 245, 245)); rect(ax + 34, ay + 3, 12, 11, (238, 238, 238))
    rect(ax + 8, ay + 3, 4, 10, RED); rect(ax + 6, ay + 5.5, 8, 3, RED)
    circle(ax + 9, ay + 15, 3.6, INK); circle(ax + 37, ay + 15, 3.6, INK)
    no_clip()

def sc_myanmar(x, y, w, h):
    set_clip(x, y, w, h)
    grad(x, y, w, h, (186, 214, 190), (226, 234, 205))
    poly([(x, y + h * 0.62), (x + w * 0.35, y + h * 0.30), (x + w * 0.65, y + h * 0.62)], (110, 146, 96))
    poly([(x + w * 0.45, y + h * 0.62), (x + w * 0.75, y + h * 0.36), (x + w, y + h * 0.62)], (96, 132, 84))
    rect(x, y + h * 0.62, w, h * 0.38, (140, 164, 108))
    for hx in [0.16, 0.30]:
        rect(x + w * hx, y + h * 0.60, 17, 10, (168, 138, 100))
        poly([(x + w * hx - 2, y + h * 0.60), (x + w * hx + 8.5, y + h * 0.60 - 7), (x + w * hx + 19, y + h * 0.60)], (120, 92, 60))
    for dx, dy, r in [(0, 0, 7), (8, -7, 9), (17, -13, 11)]:
        circle(x + w * 0.74 + dx, y + h * 0.52 + dy, r, (130, 126, 118))
    poly([(x + w * 0.08, y + h * 0.16), (x + w * 0.20, y + h * 0.20), (x + w * 0.08, y + h * 0.24)], (70, 74, 80))
    no_clip()

def sc_missiles(x, y, w, h):
    set_clip(x, y, w, h)
    grad(x, y, w, h, (70, 60, 96), (214, 140, 96))
    for i, bh in enumerate([15, 22, 12, 19, 14, 21]):
        rect(x + 3 + i * 25, y + h - bh, 18, bh, (40, 36, 52))
        rect(x + 7 + i * 25, y + h - bh + 4, 3, 3, (250, 210, 110))
    for t in range(21):
        tt = t / 20
        rect(x + w * (0.06 + 0.5 * tt), y + h * (0.62 - 0.44 * tt + 0.18 * tt * tt), 2.2, 2.2, (250, 230, 200))
        rect(x + w * (0.94 - 0.42 * tt), y + h * (0.66 - 0.40 * tt + 0.14 * tt * tt), 2.2, 2.2, (255, 190, 130))
    sx, sy = x + w * 0.56, y + h * 0.24
    for a in range(8):
        import math
        line(sx, sy, sx + 8 * math.cos(a * 0.785), sy + 8 * math.sin(a * 0.785), (255, 220, 130), 1.3)
    circle(sx, sy, 2.6, (255, 240, 190))
    no_clip()

def sc_lax(x, y, w, h):
    set_clip(x, y, w, h)
    grad(x, y, w, h, (168, 198, 224), (220, 232, 242))
    rect(x, y + h * 0.70, w, h * 0.30, (96, 100, 108))
    for i in range(6):
        rect(x + 8 + i * 26, y + h * 0.83, 13, 2.4, (240, 240, 240))
    poly([(x + w * 0.30, y + h * 0.52), (x + w * 0.62, y + h * 0.40), (x + w * 0.66, y + h * 0.46), (x + w * 0.40, y + h * 0.58)], (235, 238, 242))
    poly([(x + w * 0.52, y + h * 0.44), (x + w * 0.60, y + h * 0.28), (x + w * 0.64, y + h * 0.30), (x + w * 0.58, y + h * 0.46)], (200, 60, 50))
    rect(x + w * 0.06, y + h * 0.10, 34, 26, (196, 224, 238))
    rect(x + w * 0.06, y + h * 0.10, 34, 2, (240, 248, 252)); rect(x + w * 0.06, y + h * 0.10, 2, 26, (240, 248, 252))
    line(x + w * 0.06 + 4, y + h * 0.12, x + w * 0.06 + 16, y + h * 0.24, (250, 252, 255), 1.1)
    line(x + w * 0.06 + 16, y + h * 0.24, x + w * 0.06 + 10, y + h * 0.33, (250, 252, 255), 1.1)
    line(x + w * 0.06 + 16, y + h * 0.24, x + w * 0.06 + 28, y + h * 0.30, (250, 252, 255), 1.1)
    no_clip()

def sc_tirana(x, y, w, h):
    set_clip(x, y, w, h)
    grad(x, y, w, h, (196, 208, 224), (228, 232, 234))
    rect(x + w * 0.60, y + h * 0.52, 44, 17, (70, 110, 160))
    rect(x + w * 0.60 + 32, y + h * 0.52 + 4, 12, 13, (60, 96, 140))
    circle(x + w * 0.60 + 10, y + h * 0.52 + 18, 4, INK); circle(x + w * 0.60 + 34, y + h * 0.52 + 18, 4, INK)
    rect(x + w * 0.60 + 4, y + h * 0.52 - 8, 10, 8, (90, 130, 180))
    for t in range(13):
        tt = t / 12
        rect(x + w * (0.64 - 0.30 * tt), y + h * (0.44 - 0.10 * tt + 0.30 * tt * tt), 2.4, 2.4, (170, 205, 240))
    for r_ in range(2):
        for i in range(6):
            circle(x + 10 + i * 13, y + h * (0.66 + 0.18 * r_), 3.4, (80, 70, 66))
            rect(x + 8 + i * 13, y + h * (0.66 + 0.18 * r_) + 3, 5, 7, (110, 96, 88))
    line(x + w * 0.10, y + h * 0.10, x + w * 0.10, y + h * 0.44, INK, 1.1)
    poly([(x + w * 0.10, y + h * 0.10), (x + w * 0.10 + 17, y + h * 0.15), (x + w * 0.10, y + h * 0.21)], (215, 40, 40))
    circle(x + w * 0.10 + 6, y + h * 0.155, 2.6, INK)
    no_clip()

def sc_rig(x, y, w, h):
    set_clip(x, y, w, h)
    grad(x, y, w * 1.0, h * 0.62, (172, 206, 228), (216, 234, 244))
    rect(x, y + h * 0.62, w, h * 0.38, (52, 110, 150))
    for i in range(5):
        rect(x + 6 + i * 30, y + h * 0.70, 16, 2, (90, 150, 180))
    px, py = x + w * 0.36, y + h * 0.30
    rect(px - 26, py + 16, 58, 6, (90, 96, 104))
    line(px - 18, py + 16, px - 8, py + 30, (70, 76, 84), 2); line(px + 24, py + 16, px + 14, py + 30, (70, 76, 84), 2)
    poly([(px, py - 16), (px + 7, py + 16), (px - 7, py + 16)], (80, 86, 94))
    line(px + 30, py + 18, px + 30, py + 2, (70, 76, 84), 1.6); line(px + 30, py + 2, px + 42, py + 2, (70, 76, 84), 1.6)
    # scales of justice
    sx, sy = x + w * 0.80, y + h * 0.20
    line(sx, sy, sx, sy + 22, (60, 60, 66), 1.8); line(sx - 12, sy + 3, sx + 12, sy + 3, (60, 60, 66), 1.6)
    poly([(sx - 17, sy + 12), (sx - 7, sy + 12), (sx - 12, sy + 6)], (60, 60, 66))
    poly([(sx + 7, sy + 12), (sx + 17, sy + 12), (sx + 12, sy + 6)], (60, 60, 66))
    rect(sx - 6, sy + 22, 12, 3, (60, 60, 66))
    no_clip()

def sc_vial(x, y, w, h):
    import math
    set_clip(x, y, w, h)
    grad(x, y, w, h, (206, 226, 200), (232, 240, 218))
    africa = [(0.44, 0.06), (0.58, 0.04), (0.70, 0.12), (0.78, 0.26), (0.74, 0.42), (0.80, 0.55), (0.72, 0.66), (0.66, 0.86), (0.58, 0.95), (0.50, 0.80), (0.42, 0.62), (0.46, 0.44), (0.38, 0.28), (0.38, 0.14)]
    poly([(x + w * a, y + h * b) for a, b in africa], (168, 188, 148))
    vx, vy = x + w * 0.16, y + h * 0.16
    rect(vx, vy, 20, 30, (238, 244, 246)); rect(vx, vy + 10, 20, 20, (120, 190, 210))
    rect(vx + 2, vy - 6, 16, 6, (90, 96, 104)); rect(vx + 4, vy + 14, 12, 9, (245, 245, 245))
    rect(vx + 8.5, vy + 16, 3, 5, RED); rect(vx + 7.5, vy + 17.5, 5, 2, RED)
    line(x + w * 0.62, y + h * 0.70, x + w * 0.80, y + h * 0.52, (150, 156, 162), 2.4)
    line(x + w * 0.80, y + h * 0.52, x + w * 0.86, y + h * 0.46, (90, 96, 102), 1.6)
    rect(x + w * 0.58, y + h * 0.68, 10, 5, (200, 90, 80))
    no_clip()

def sc_heli(x, y, w, h):
    set_clip(x, y, w, h)
    grad(x, y, w, h, (178, 214, 196), (224, 236, 210))
    poly([(x, y + h), (x, y + h * 0.52), (x + w * 0.34, y + h * 0.30), (x + w * 0.55, y + h * 0.58), (x + w * 0.72, y + h * 0.44), (x + w, y + h * 0.66), (x + w, y + h)], (96, 138, 88))
    poly([(x, y + h), (x + w * 0.30, y + h * 0.62), (x + w * 0.60, y + h), ], (80, 122, 74))
    hx, hy = x + w * 0.52, y + h * 0.30
    circle(hx, hy, 9, (84, 96, 104)); rect(hx - 9, hy - 4, 18, 9, (84, 96, 104))
    circle(hx + 3, hy, 4.4, (170, 205, 225))
    line(hx + 8, hy - 2, hx + 26, hy - 6, (84, 96, 104), 2.4); rect(hx + 25, hy - 10, 2.4, 9, (84, 96, 104))
    line(hx - 15, hy - 11, hx + 15, hy - 11, INK, 1.6)
    line(hx - 5, hy + 8, hx - 8, hy + 13, (84, 96, 104), 1.6); line(hx + 6, hy + 8, hx + 9, hy + 13, (84, 96, 104), 1.6)
    line(hx - 10, hy + 13, hx + 11, hy + 13, (84, 96, 104), 1.6)
    circle(hx + 1, hy + 20, 2.4, RED)
    no_clip()

def sc_flood(x, y, w, h):
    set_clip(x, y, w, h)
    grad(x, y, w, h, (186, 200, 210), (214, 220, 218))
    rect(x, y + h * 0.46, w, h * 0.54, (146, 116, 84))
    for i in range(4):
        rect(x + 8 + i * 36, y + h * 0.56, 20, 2, (170, 142, 108))
    for hx, c in [(0.10, (206, 190, 160)), (0.42, (196, 176, 148)), (0.72, (210, 196, 168))]:
        rect(x + w * hx, y + h * 0.26, 30, 15, c)
        poly([(x + w * hx - 3, y + h * 0.26), (x + w * hx + 15, y + h * 0.26 - 9), (x + w * hx + 33, y + h * 0.26)], (150, 70, 55))
    bx, by = x + w * 0.55, y + h * 0.62
    poly([(bx, by), (bx + 30, by), (bx + 24, by + 7), (bx + 6, by + 7)], (120, 88, 58))
    rect(bx + 13, by - 8, 3, 8, (90, 70, 50)); circle(bx + 15, by - 10, 2.6, (70, 60, 55))
    no_clip()

def sc_skater(x, y, w, h):
    import math
    set_clip(x, y, w, h)
    grad(x, y, w, h, (40, 52, 92), (90, 110, 160))
    rect(x, y + h * 0.74, w, h * 0.26, (208, 226, 240))
    for i in range(4):
        circle(x + w * (0.14 + 0.24 * i), y + h * 0.12, 3, (255, 244, 190))
        poly([(x + w * (0.14 + 0.24 * i) - 6, y + h * 0.74), (x + w * (0.14 + 0.24 * i), y + h * 0.12), (x + w * (0.14 + 0.24 * i) + 6, y + h * 0.74)], (120, 140, 180))
    cx, cy = x + w * 0.50, y + h * 0.44
    circle(cx, cy - 13, 3.6, (240, 214, 180))
    line(cx, cy - 9, cx - 3, cy + 3, (200, 50, 60), 2.6)
    line(cx - 3, cy + 3, cx - 13, cy + 12, (60, 60, 90), 2.2)
    line(cx - 3, cy + 3, cx + 9, cy + 10, (60, 60, 90), 2.2)
    line(cx - 13, cy + 12, cx - 16, cy + 15, (230, 236, 242), 1.4)
    line(cx + 9, cy + 10, cx + 14, cy + 9, (230, 236, 242), 1.4)
    line(cx, cy - 8, cx - 11, cy - 2, (200, 50, 60), 2.2)
    line(cx, cy - 8, cx + 10, cy - 13, (200, 50, 60), 2.2)
    no_clip()

SCENES = {3: sc_balloon, 4: sc_drones, 5: sc_clinic, 6: sc_myanmar, 7: sc_missiles,
          8: sc_lax, 9: sc_tirana, 10: sc_rig, 11: sc_vial, 12: sc_heli, 13: sc_flood, 14: sc_skater}

CARDS = [
    (3, "CONFIRMED", "MACY'S PARADE LATE", "POSTPONED BY STORMS; 100 BALLOONS, 1,000 CLOWNS.", "THE HEAR · EURONEWS"),
    (4, "CONFIRMED", "162 DRONES OVERNIGHT", "141 DOWNED OR JAMMED; 9+ KILLED IN THREE CITIES.", "KYIV INDEPENDENT"),
    (5, "REPORTED", "MSF MOURNS CLINIC GUARDS", "TWO WATCHMEN DEAD AT GAZA CLINIC; WHO CONDEMNS.", "MSF · BBC NEWS"),
    (6, "REPORTED", "AIRSTRIKES KILL DOZENS", "SOME 20 DEAD AT A WEDDING VENUE; A MARKET ALSO HIT.", "THE GUARDIAN"),
    (7, "CLAIM", "MISSILES OVER RIYADH", "RIYADH SAYS MISSILES DOWNED; HOUTHIS CLAIM AIRPORT HITS.", "STRAITS TIMES"),
    (8, "CONFIRMED", "QUAKE SHAKES LOS ANGELES", "MAGNITUDE 5.0; GLASS AT LAX BROKEN; JET ABORTS.", "THE GUARDIAN"),
    (9, "CONFIRMED", "PROTESTS ROCK TIRANA", "CROWD WANTS PM RAMA OUT; WATER CANNON; 30 HURT.", "CBC NEWS"),
    (10, "CONFIRMED", "OIL PROJECT BACKED", "ITLOS VOTES 18-3 AGAINST FREEZING FALKLANDS SEA LION OIL.", "ITLOS · BBC"),
    (11, "CONFIRMED", "FIRST MRNA EBOLA TRIAL", "UGANDA TESTS MRNA EBOLA SHOT; NONE APPROVED YET.", "AFRICANEWS"),
    (12, "CONFIRMED", "HELICOPTER CRASH IN PERU", "RESCUE COPTER DOWN IN VRAEM; 8 DEAD, PILOT SURVIVES.", "BBC NEWS"),
    (13, "CONFIRMED", "FLOODS HIT PERU, ECUADOR", "RIVERS OVERFLOW; 47,000 AFFECTED IN ECUADOR.", "THE GUARDIAN"),
    (14, "CONFIRMED", "MALININ'S RECORD SKATE", "WORLD RECORD 114.81 SHORT PROGRAM; WINS NHK TROPHY.", "JAPAN TIMES"),
]

BRIEFS = [
    ("CLAIM", "RUSSIA CLAIMS 1,246 UKRAINIAN DRONES DOWNED — RUSSIAN DEFENCE MIN."),
    ("CONFIRMED", "KYIV INFRASTRUCTURE HIT; POWER, WATER CUT WARNINGS — THE HEAR"),
    ("CONFIRMED", "UKRAINE MARKS HOLODOMOR REMEMBRANCE IN KYIV — THE HEAR"),
    ("CONFIRMED", "BLACK FRIDAY ONLINE SALES HIT RECORD $13.1BN — REUTERS"),
    ("REPORTED", "PENTAGON DENIES REPORTED HACK OF AIR FORCE CLOUD — REUTERS"),
    ("CONFIRMED", "OPENAI COUNTERSUES APPLE OVER TRADE SECRETS — BBC NEWS"),
    ("PENDING", "SPAIN IN REFLECTION DAY BEFORE SUNDAY'S ELECTION — EL PAIS"),
    ("CONFIRMED", "GERMANY'S BSW REFUSES DISTANCE FROM AFD — THE HEAR"),
    ("CONFIRMED", "S&P KEEPS FRANCE AT A+ BUT OUTLOOK NEGATIVE — FRANCE 24"),
    ("CONFIRMED", "44,500 MARCH IN FRANCE AGAINST VIOLENCE TO WOMEN — THE HEAR"),
    ("CONFIRMED", "UK WELFARE DEPARTMENT CONFIRMS CYBERATTACK — THE GUARDIAN"),
    ("CONFIRMED", "KENYA CULT LEADER CONVICTED OVER 123 MORE DEATHS — BBC NEWS"),
    ("CONFIRMED", "GUINEA-BISSAU JUNTA DELAYS ELECTIONS TO 2028 — AFRICANEWS"),
    ("CONFIRMED", "EIGHT BODIES FOUND ON MIGRANT BOAT OFF CANARIES — HORIZON"),
    ("CONFIRMED", "LABOR LOSES VICTORIA AFTER 12 YEARS — THE GUARDIAN"),
    ("CONFIRMED", "STORMS FLOOD AUSTRALIA'S EAST COAST — THE GUARDIAN"),
    ("CONFIRMED", "JAPAN BIRTHS RISE FIRST TIME IN 11 YEARS — JAPAN TIMES"),
    ("CLAIM", "IRAN VOWS TO BREAK BLOCKADE; US REJECTS CLAIMS — THE HEAR"),
    ("CONFIRMED", "ERDOGAN HOSTS GREEK PRESIDENT, FIRST SINCE 2017 — THE HEAR"),
    ("CONFIRMED", "VENEZUELA TO REPEAL LAW BARRING OPPOSITION — AL JAZEERA"),
    ("FORECAST", "UN WARNS HUNGER TO DEEPEN IN 16 COUNTRIES — CBC NEWS"),
    ("CONFIRMED", "BRENTFORD THRASH MANCHESTER UNITED 4-0 — REUTERS"),
    ("CONFIRMED", "PALMEIRAS WIN FOURTH LIBERTADORES TITLE — FIFA"),
    ("CONFIRMED", "RUSSELL TAKES POLE FOR QATAR GRAND PRIX — BBC SPORT"),
    ("CONFIRMED", "ALAVES STUN REAL MADRID 2-1; BELLINGHAM OFF — GUARDIAN"),
    ("CONFIRMED", "US WOMEN WIN 8-0, REACH 2027 WORLD CUP — CBC SPORTS"),
]

LAND = [
    [(-168, 66), (-140, 70), (-125, 72), (-110, 73), (-95, 80), (-85, 70), (-80, 73), (-76, 68), (-65, 62), (-55, 52), (-60, 46), (-70, 42), (-74, 40), (-76, 35), (-81, 31), (-80, 26), (-84, 22), (-90, 20), (-97, 16), (-105, 20), (-110, 23), (-114, 28), (-120, 34), (-124, 40), (-124, 46), (-130, 55), (-150, 60), (-165, 60)],
    [(-79, 9), (-72, 12), (-64, 10), (-55, 6), (-50, 0), (-44, -3), (-35, -8), (-40, -20), (-48, -28), (-52, -33), (-58, -39), (-62, -41), (-65, -45), (-67, -50), (-68, -54), (-71, -54), (-73, -46), (-73, -37), (-71, -30), (-70, -20), (-75, -15), (-79, -8), (-81, -4), (-80, 1), (-77, 4)],
    [(-6, 35), (0, 36), (10, 37), (11, 34), (20, 32), (30, 31), (35, 28), (38, 22), (40, 15), (43, 12), (48, 11), (51, 12), (44, 5), (40, -5), (40, -15), (36, -22), (33, -26), (28, -33), (20, -35), (17, -32), (15, -27), (13, -18), (12, -10), (13, -2), (9, 4), (-3, 5), (-8, 5), (-13, 8), (-17, 12), (-17, 15), (-16, 20), (-15, 25), (-13, 28), (-10, 31)],
    [(-10, 36), (-9, 43), (-2, 44), (-1, 46), (-5, 48), (0, 49), (2, 51), (5, 53), (8, 55), (8, 57), (12, 59), (18, 56), (21, 55), (24, 58), (26, 65), (32, 70), (42, 67), (46, 64), (40, 55), (33, 52), (28, 46), (23, 40), (19, 40), (15, 38), (12, 44), (3, 43), (0, 40), (-2, 37)],
    [(-5, 50), (-3, 53), (-5, 55), (-3, 58), (-6, 58), (-8, 55), (-6, 52)],
    [(39, 32), (42, 31), (44, 29), (48, 30), (50, 29), (52, 26), (56, 26), (59, 24), (58, 20), (55, 17), (52, 15), (45, 12), (43, 12), (41, 15), (39, 21), (36, 28), (34, 31)],
    [(28, 46), (33, 52), (40, 55), (46, 64), (60, 69), (75, 72), (90, 75), (105, 77), (120, 73), (135, 72), (150, 70), (162, 69), (178, 65), (170, 60), (160, 58), (155, 52), (150, 45), (142, 42), (140, 38), (135, 35), (129, 33), (122, 31), (120, 25), (115, 23), (108, 18), (108, 12), (105, 8), (103, 5), (100, 8), (98, 15), (95, 17), (92, 15), (90, 22), (86, 20), (80, 13), (77, 8), (76, 10), (72, 20), (66, 25), (61, 25), (57, 26), (52, 26), (50, 29), (48, 30), (44, 29), (40, 36), (36, 36), (31, 41), (27, 42)],
    [(95, 5), (100, 0), (106, -5), (112, -7), (118, -8), (124, -9), (130, -10), (131, -8), (120, -6), (108, -3), (99, 1), (95, 3)],
    [(109, 1), (113, 4), (117, 6), (119, 2), (116, -2), (112, -3), (110, -1)],
    [(130, 31), (133, 34), (137, 35), (140, 36), (141, 40), (142, 44), (140, 45), (138, 38), (135, 34), (131, 32)],
    [(113, -22), (114, -28), (115, -34), (118, -35), (124, -33), (129, -32), (132, -32), (135, -35), (138, -36), (140, -38), (145, -38), (150, -37), (153, -31), (153, -27), (150, -22), (146, -19), (142, -15), (142, -11), (137, -12), (136, -15), (133, -12), (130, -13), (126, -14), (122, -17), (118, -20)],
    [(167, -45), (170, -43), (173, -41), (176, -38), (174, -37), (171, -41), (168, -46)],
]
PINS = [(1, 69.5, 34.8), (2, 121.0, 25.1), (3, -74.0, 40.7), (4, 30.5, 50.4), (5, 34.3, 31.4),
        (6, 95.9, 21.9), (7, 46.7, 24.6), (8, -118.2, 34.1), (9, 19.8, 41.3), (10, -58.5, -51.7),
        (11, 32.3, 1.4), (12, -73.9, -12.9), (13, -80.6, -5.2), (14, 139.7, 35.7)]

def draw_map(x, y, w, h):
    rect(x, y, w, h, (219, 230, 226))
    def mx(lon): return x + (lon + 180) / 360 * w
    def my(lat): return y + (85 - lat) / 147 * h
    for land in LAND:
        poly([(mx(a), my(b)) for a, b in land], (203, 213, 175))
    for n, lon, lat in PINS:
        px, py = mx(lon), my(lat)
        circle(px, py, 7.6, RED)
        s = str(n)
        text(px - tw(s, 1.15) / 2, py - 4.0, s, 1.15, (255, 255, 255), True)

# ---------------- page ----------------
def page():
    # masthead
    rect(16, 10, 992, 3, RED)
    text(512, 18, "THE WORLD IN ONE DAY", 5.6, INK, True, "c")
    text(16, 63, "SATURDAY 28 NOVEMBER 2026", 2.1, INK, True)
    text(1008, 63, "40 STORIES · 8 REGIONS", 2.1, RED, True, "r")
    rect(16, 79, 992, 1.6, INK)
    # region chips
    chips = ["EUROPE 14", "ASIA 5", "N AMERICA 6", "S AMERICA 5", "MID EAST 4", "AFRICA 3", "OCEANIA 2", "WORLD 1"]
    cx = 16
    for ctext in chips:
        wch = tw(ctext, 1.6) + 14
        rect(cx, 86, wch, 15, TAN)
        text(cx + 7, 89.5, ctext, 1.6, INK, True)
        cx += wch + 7
    # timeline
    text(16, 108, "THE DAY IN UTC", 1.5, RED, True)
    ax0, ax1, ay = 180, 1000, 128
    line(ax0, ay, ax1, ay, INK, 1.4)
    for hr in range(25):
        hx = ax0 + hr / 24 * (ax1 - ax0)
        rect(hx - 0.6, ay - 2.5, 1.2, 5, MUT)
    for t, tm, name, tmode, nmode, ny in [
            (0, "00:00", "TAIWAN POLLS OPEN", "c", "c", 132),
            (5.5, "05:30", "KUNAR BLAST", "c", "c", 132),
            (8, "08:00", "TAIWAN POLLS CLOSE", "r", "r", 141.5),
            (9, "~09:00", "FIRST WINNERS DECLARED", "l", "l", 132)]:
        ex = ax0 + t / 24 * (ax1 - ax0)
        circle(ex, ay, 4, RED)
        tx = ex if tmode == "c" else (ex - 2 if tmode == "r" else ex + 2)
        text(tx, 112, tm, 1.5, RED, True, tmode)
        nx = ex if nmode == "c" else (ex - 2 if nmode == "r" else ex + 2)
        text(nx, ny, name, 1.25, INK, False, nmode)
    text(ax1, 112, "24:00", 1.5, MUT, True, "r")
    rect(16, 152, 992, 1, LINE)
    # ---- top band ----
    # lead card
    box(16, 156, 436, 222)
    sc_hero(22, 162, 424, 100)
    badge(38, 178, 1)
    rect(22, 246, 424, 15, (38, 34, 30))
    chip(26, 248.5, "CONFIRMED", 1.0)
    text(442, 250, "AP · AL JAZEERA", 1.05, (255, 255, 255), True, "r")
    para(24, 268, "BLAST BESIDE SCHOOL IN KUNAR KILLS 10, WOUNDS 110", 2.35, INK, 30, 19, True, 2)
    para(24, 308, "EXPLOSION AT A MINING-EXPLOSIVES DEPOT BESIDE SHAGAI MIDDLE SCHOOL, ASADABAD, AT 05:30 UTC. MOST KILLED AND WOUNDED WERE STUDENTS.", 1.5, INK, 47, 12.5, False, 3)
    rect(22, 348, 424, 24, (246, 226, 216))
    text(28, 352, "TOLL: 10 DEAD, ~110 WOUNDED — INTERIOR MINISTRY VIA AP.", 1.3, DRED, True)
    text(28, 363, "EARLY REPORTS SAID 7 DEAD AND 90+ WOUNDED.", 1.3, DRED, False)
    # data card: Taiwan
    box(462, 156, 252, 222)
    text(474, 166, "2 · TAIWAN VOTES", 2.0, INK, True)
    for r_ in range(2):
        for i in range(11):
            idx = r_ * 11 + i
            c = RED if idx < 9 else (168, 172, 178)
            rect(474 + i * 21.8, 190 + r_ * 22, 18, 18, c)
    para(474, 240, "DPP (RED) WINS 9 OF 22 CHIEF POSTS — ITS BEST LOCAL SHOWING IN A DECADE.", 1.35, INK, 29, 11.5, False, 3)
    text(474, 280, "KMT HOLDS TAIPEI", 1.6, INK, True)
    para(474, 294, "MAYOR CHIANG WAN-AN RE-ELECTED OVER THE DPP'S PUMA SHEN.", 1.35, INK, 29, 11.5, False, 2)
    text(474, 322, "REFERENDUM PASSES", 1.6, INK, True)
    para(474, 336, "VOTERS BACK DROPPING THE 'NUCLEAR-FREE HOMELAND' POLICY.", 1.35, INK, 29, 11.5, False, 2)
    chip(474, 362, "CONFIRMED", 0.95)
    text(708, 365, "REUTERS · AP", 1.0, MUT, True, "r")
    # map card
    box(724, 156, 284, 222)
    text(736, 166, "WHERE IT HAPPENED", 1.9, INK, True)
    draw_map(730, 186, 272, 168)
    text(736, 360, "14 NUMBERED STORIES PINNED TO THE MAP", 1.15, MUT, True)
    # numbers strip
    box(16, 386, 992, 34, TAN, LINE)
    nums = [("10", "KILLED AT KUNAR SCHOOL"), ("$13.1BN", "BLACK FRIDAY ONLINE SALES"),
            ("1,246", "DRONES MOSCOW CLAIMS DOWNED"), ("18-3", "TRIBUNAL REFUSES OIL FREEZE"),
            ("114.81", "MALININ SKATING WORLD RECORD")]
    for i, (num, cap) in enumerate(nums):
        nx = 30 + i * 197
        text(nx, 391, num, 2.7, RED, True)
        text(nx, 409.5, cap, 1.05, INK, True)
    # ---- pictured cards ----
    for idx, (n, lab, head, det, src) in enumerate(CARDS):
        col = idx % 6; row = idx // 6
        x = 16 + col * 166.8; y = 430 + row * 120
        box(x, y, 158, 112)
        SCENES[n](x + 4, y + 4, 150, 42)
        badge(x + 15, y + 15, n)
        rect(x + 4, y + 37, 150, 9, (38, 34, 30))
        cw = chip(x + 6, y + 37.8, lab, 0.78)
        text(x + 151, y + 38.8, src, 0.82, (255, 255, 255), True, "r")
        para(x + 5, y + 50, head, 1.8, INK, 13, 13.5, True, 2)
        para(x + 5, y + 81, det, 1.25, (52, 48, 42), 20, 10, False, 3)
    # ---- briefs ----
    rect(16, 676, 992, 1, LINE)
    text(16, 684, "ALSO ON SATURDAY — 26 MORE STORIES", 1.9, INK, True)
    text(1008, 686, "EVERY LINE DATED 28 NOV", 1.3, RED, True, "r")
    cols = [16, 350, 684]
    per = [BRIEFS[0:9], BRIEFS[9:18], BRIEFS[18:26]]
    for ci, col_items in enumerate(per):
        bx = cols[ci]
        for ri, (lab, txt) in enumerate(col_items):
            by = 708 + ri * 25.5
            cw = chip(bx, by, lab, 1.0)
            first_cap = int((318 - cw - 5) / 7.8)
            words = txt.split()
            l1, cur = [], ""
            for wd in words:
                if len(cur) + (1 if cur else 0) + len(wd) <= first_cap: cur = (cur + " " + wd).strip()
                else: break
            l1 = cur
            rest = txt[len(l1):].strip()
            text(bx + cw + 5, by + 1.8, l1, 1.3, INK, True)
            if rest: text(bx, by + 13.5, rest[:40], 1.3, INK, False)
    # ---- date check + legend ----
    box(16, 938, 992, 76)
    text(28, 946, "DATE CHECK — LEFT OUT, WITH THEIR REAL DATES", 1.45, RED, True)
    para(28, 961, "US STRIKE ON THE PACIFIC ARCHER, GULF OF OMAN — THU 26 NOV · HOUTHI HIT ON JAZAN REFINERY — 26 NOV · MSF GAZA CLINIC STRUCK FRI NIGHT 27 NOV (SATURDAY FALLOUT: CARD 5) · NIZHYN STRIKE — FRI 27 NOV, TOLL CONFIRMED SAT · EU BUDGET SUMMIT FAILURE — FRI 27 NOV · ESA HERA/DART IMAGES — 25 NOV · ECUADOR FLOOD TOLL OF 34 COUNTS DEATHS SINCE AUGUST.", 1.2, INK, 87, 10.5, False, 5)
    text(664, 946, "HOW SURE ARE WE?", 1.45, RED, True)
    leg = [("OFFICIAL", "AUTHORITY'S OWN WORD"), ("CONFIRMED", "2+ OUTLETS AGREE"),
           ("REPORTED", "ONE OUTLET / WITNESSES"), ("CLAIM", "ONE SIDE, UNVERIFIED"),
           ("PENDING", "STILL TO HAPPEN"), ("FORECAST", "A WARNING, NOT AN EVENT")]
    for i, (lab, dfn) in enumerate(leg):
        ly = 959 + (i % 3) * 17
        lx = 664 + (i // 3) * 172
        rect(lx, ly + 1, 8, 8, CHIP[lab])
        text(lx + 12, ly, lab, 1.18, INK, True)
        text(lx + 12, ly + 9, dfn, 0.92, MUT, False)

def main():
    page()
    # downscale 2x2 box + deterministic grain
    out = bytearray(FW * FH * 3)
    state = 123456789
    for fy in range(FH):
        r0 = (fy * 2) * W * 3; r1 = r0 + W * 3
        orow = fy * FW * 3
        for fx in range(FW):
            i0 = r0 + fx * 6; i1 = r1 + fx * 6
            state = (state * 1103515245 + 12345) & 0x7FFFFFFF
            d = state % (2 * NOISE + 1) - NOISE
            o = orow + fx * 3
            for ch in range(3):
                v = (buf[i0 + ch] + buf[i0 + 3 + ch] + buf[i1 + ch] + buf[i1 + 3 + ch]) // 4 + d
                out[o + ch] = 0 if v < 0 else (255 if v > 255 else v)
    raw = bytearray()
    for fy in range(FH):
        raw.append(0)
        raw += out[fy * FW * 3:(fy + 1) * FW * 3]
    comp = zlib.compress(bytes(raw), 9)
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", binascii.crc32(tag + data) & 0xFFFFFFFF)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", FW, FH, 8, 2, 0, 0, 0)) + chunk(b"IDAT", comp) + chunk(b"IEND", b"")
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, "entry.png")
    with open(path, "wb") as f:
        f.write(png)
    print("wrote", path, len(png), "bytes")

if __name__ == "__main__":
    main()
