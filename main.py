#!/usr/bin/env python3
"""THE WORLD IN ONE DAY - Saturday 28 November 2026 in one image.

Stdlib-only, deterministic. Renders at 2048x2048 and box-downscales to a
smooth 1024x1024 PNG written to $MAKEFUN_OUTPUT_DIR/entry.png.
V2: cleaner, lighter, flatter finish; bigger headlines; more air between tiers.
"""
import os, sys, zlib, struct
from math import sqrt, sin, cos, pi

S = 2                      # supersample factor
W = H = 1024               # final size
CW = CH = W * S            # canvas size

# ---------------------------------------------------------------- palette
CREAM   = (250, 246, 233)
PAPER   = (253, 251, 243)
INK     = (26, 25, 22)
GREY    = (96, 92, 84)
LGREY   = (178, 172, 158)
RED     = (178, 44, 34)
DRED    = (140, 32, 24)
BLUE    = (38, 74, 110)
LBLUE   = (216, 232, 238)
LAND    = (205, 222, 188)
OCEAN   = (232, 240, 241)
WHITE   = (255, 255, 255)
GOLD    = (196, 148, 52)

LBL_COL = {
    'OFFICIAL':  (32, 80, 158),
    'CONFIRMED': (46, 125, 50),
    'REPORTED':  (168, 116, 36),
    'CLAIM':     (122, 79, 158),
    'PENDING':   (96, 125, 139),
    'FORECAST':  (0, 131, 143),
}

# ---------------------------------------------------------------- canvas
class CV:
    def __init__(self, bg):
        self.buf = bytearray(bytes(bg) * (CW * CH))
    def _put(self, X, Y, col):
        if 0 <= X < CW and 0 <= Y < CH:
            i = (Y * CW + X) * 3
            self.buf[i] = col[0]; self.buf[i+1] = col[1]; self.buf[i+2] = col[2]
    def rect(self, x, y, w, h, col):
        X0, Y0 = int(x*S), int(y*S)
        X1, Y1 = int((x+w)*S), int((y+h)*S)
        X0 = max(0, X0); Y0 = max(0, Y0); X1 = min(CW, X1); Y1 = min(CH, Y1)
        if X1 <= X0 or Y1 <= Y0: return
        row = bytes(col) * (X1 - X0)
        for Y in range(Y0, Y1):
            i = (Y * CW + X0) * 3
            self.buf[i:i+len(row)] = row
    def circle(self, cx, cy, r, col):
        CX, CY, R = cx*S, cy*S, r*S
        Y0, Y1 = int(CY-R), int(CY+R)+1
        for Y in range(max(0, Y0), min(CH, Y1)):
            dy = (Y + 0.5 - CY) / R
            if abs(dy) >= 1: continue
            dx = R * sqrt(1 - dy*dy)
            X0, X1 = int(CX-dx), int(CX+dx)+1
            X0 = max(0, X0); X1 = min(CW, X1)
            if X1 <= X0: continue
            row = bytes(col) * (X1 - X0)
            i = (Y * CW + X0) * 3
            self.buf[i:i+len(row)] = row
    def poly(self, pts, col):
        P = [(x*S, y*S) for x, y in pts]
        ys = [p[1] for p in P]
        Y0, Y1 = int(min(ys)), int(max(ys))+1
        n = len(P)
        for Y in range(max(0, Y0), min(CH, Y1)):
            yy = Y + 0.5
            xs = []
            for i in range(n):
                x1, y1 = P[i]; x2, y2 = P[(i+1) % n]
                if (y1 <= yy < y2) or (y2 <= yy < y1):
                    xs.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for k in range(0, len(xs)-1, 2):
                X0, X1 = int(xs[k]), int(xs[k+1])+1
                X0 = max(0, X0); X1 = min(CW, X1)
                if X1 <= X0: continue
                row = bytes(col) * (X1 - X0)
                i = (Y * CW + X0) * 3
                self.buf[i:i+len(row)] = row
    def line(self, x1, y1, x2, y2, wdt, col):
        # thick line drawn as stamped circles along the segment
        dx, dy = x2-x1, y2-y1
        dist = sqrt(dx*dx + dy*dy)
        if dist == 0:
            self.circle(x1, y1, wdt/2, col); return
        steps = max(2, int(dist / (wdt*0.35)))
        for i in range(steps+1):
            t = i / steps
            self.circle(x1 + dx*t, y1 + dy*t, wdt/2, col)
    def frame(self, x, y, w, h, col, t=1.2):
        self.rect(x, y, w, t, col); self.rect(x, y+h-t, w, t, col)
        self.rect(x, y, t, h, col); self.rect(x+w-t, y, t, h, col)

cv = CV(CREAM)

def vgrad(x, y, w, h, c1, c2):
    """Vertical gradient fill (final-scale coords)."""
    Y0, Y1 = int(y*S), int((y+h)*S)
    X0, X1 = int(x*S), int((x+w)*S)
    X0 = max(0, X0); X1 = min(CW, X1)
    span = max(1, Y1 - Y0)
    for Y in range(max(0, Y0), min(CH, Y1)):
        t = (Y - Y0) / span
        col = bytes((int(c1[i] + (c2[i]-c1[i])*t) for i in range(3)))
        row = col * (X1 - X0)
        i = (Y * CW + X0) * 3
        cv.buf[i:i+len(row)] = row

# ---------------------------------------------------------------- font
# Stroke font on a 0..10 x 0..14 grid (cap top y=2, baseline y=12).
# Strokes are encoded as char pairs; values 0-9 then a=10..e=14.
# A stroke starting with 'C' is a filled circle: C cx cy r.
_V = {c: i for i, c in enumerate('0123456789abcde')}
GLYPHS = {
'A': "0c52ac;3878", 'B': "121c;126284866717;1777999b7c1c",
'C': "9472422315192b4c7c9a", 'D': "121c;1262949a6c1c",
'E': "92121c9c;1777", 'F': "92121c;1777",
'G': "9472422315192b4c7c9a;9c9868", 'H': "121c;929c;1797",
'I': "525c;2282;2c8c", 'J': "929a8c5c2b29",
'K': "121c;9217;269c", 'L': "121c9c",
'M': "1c1257929c", 'N': "1c129c92",
'O': "5182a5a98c5d2c09052951", 'P': "1c127294967717",
'Q': "5182a5a98c5d2c09052951;6aad", 'R': "1c127294967717;579c",
'S': "93724223253778899b6c3c1b", 'T': "1292;525c",
'U': "121a3c7c9a92", 'V': "125c92", 'W': "123c557c92",
'X': "129c;921c", 'Y': "125792;575c", 'Z': "12921c9c",
'a': "886636181a3c6c8a;868c", 'b': "121c;183666888a6c3c1a",
'c': "876636181a3c6c8b", 'd': "828c;886636181a3c6c8a",
'e': "1989876636181a3c6c8b", 'f': "7352434c;2666",
'é': "1989876636181a3c6c8b;4472", 'ñ': "1c16;183666888c;1432547694",
'g': "886636181a3c6c8a;868d7e4e2d", 'h': "121c;193666888c",
'i': "565c;C531", 'j': "565d4e2e;C531",
'k': "121c;861a;398c", 'l': "525c",
'm': "1c16;1836575c;5876979c", 'n': "1c16;183666888c",
'o': "5687998b5c2b192756", 'p': "1e16;183666888a6c3c1a",
'q': "8e86;886636181a3c6c8a", 'r': "2c26;284676",
's': "87663627298a8b6c3c1b", 't': "535b6c8c;2686",
'u': "161a3c6c898c;868c", 'v': "165c96", 'w': "163c587c96",
'x': "169c;961c", 'y': "165b;965b5d4e2d", 'z': "16961c9c",
'0': "5283968b5c2b162352", '1': "34626c;3c9c",
'2': "24427294961c9c", '3': "234272948657;57889a7c4c2b",
'4': "7c721999", '5': "82222666989a7c3c1b",
'6': "836232151a3c6c9a98763618", '7': "12924c",
'8': "5736243272847657;57889a7c3c1a2857",
'9': "2b4c7c999472421416387896",
'.': "C5c1", ',': "5c4e", ':': "C561;C5b1", ';': "C561;5b4d",
"'": "5255", '-': "2888", '–': "1898", '—': "08a8",
'·': "C581", '•': "C582",
'$': "93724223253778899b6c3c1b;515d", '%': "1b93;C342;C792",
'°': "C542", '+': "545a;2787", '/': "2c82",
'(': "7245497c", ')': "3265693c", '!': "5259;C5c1",
'?': "2442729487585a;C5c1", '"': "3235;7275",
'#': "423c;726c;1595;1999", '~': "1836587a98",
'&': "836243359b7c4c2a284686",
'É': "92121c9c;1777;4160", 'á': "886636181a3c6c8a;868c;4472",
'í': "565c;C531;4462", '…': "C3c1;C6c1;C9c1",
}
WIDTH = {'i':6,'j':6,'l':6,'I':7,' ':5,'.':5,',':5,':':5,';':5,"'":4,
         '!':5,'·':5,'•':5,'m':11,'w':11,'M':11,'W':11,'…':13,'f':7,
         't':7,'r':7,'%':12,'&':10,'#':10}
def adv_units(ch):
    return WIDTH.get(ch, 10) + 1.6

def _parse(spec):
    strokes = []
    for part in spec.split(';'):
        if part.startswith('C'):
            strokes.append(('C', _V[part[1]], _V[part[2]], _V[part[3]]))
        else:
            pts = [(_V[part[i]], _V[part[i+1]]) for i in range(0, len(part), 2)]
            strokes.append(('P', pts))
    return strokes
PARSED = {ch: _parse(spec) for ch, spec in GLYPHS.items()}

XF = 0.62   # horizontal condense factor: narrow newspaper-style letterforms
_tile_cache = {}
def glyph_tile(ch, size, bold):
    key = (ch, round(size*2), bold)
    if key in _tile_cache:
        return _tile_cache[key]
    if ch not in PARSED:
        ch = '?'
    unit = size / 10.0 * S            # device px per grid unit (vertical)
    unitx = unit * XF                 # condensed horizontal unit
    r = unit * (0.95 if bold else 0.62)
    pad = int(r + 2)
    tw = int(adv_units(ch) * unitx) + 2*pad
    th = int(14 * unit) + 2*pad
    mask = bytearray(tw * th)
    def stamp(cx, cy, rr):
        Y0, Y1 = int(cy-rr), int(cy+rr)+1
        for Y in range(max(0, Y0), min(th, Y1)):
            dy = (Y + 0.5 - cy) / rr
            if abs(dy) >= 1: continue
            dx = rr * sqrt(1 - dy*dy)
            X0, X1 = int(cx-dx), int(cx+dx)+1
            for X in range(max(0, X0), min(tw, X1)):
                mask[Y*tw + X] = 255
    for st in PARSED[ch]:
        if st[0] == 'C':
            _, gx, gy, gr = st
            stamp(pad + gx*unitx, pad + (gy-2)*unit, gr*unit + r*0.6)
        else:
            pts = [(pad + gx*unitx, pad + (gy-2)*unit) for gx, gy in st[1]]
            for i in range(len(pts)-1):
                x1, y1 = pts[i]; x2, y2 = pts[i+1]
                d = sqrt((x2-x1)**2 + (y2-y1)**2)
                steps = max(1, int(d / (r*0.5)))
                for k in range(steps+1):
                    t = k / steps
                    stamp(x1 + (x2-x1)*t, y1 + (y2-y1)*t, r)
    tile = (mask, tw, th, pad)
    _tile_cache[key] = tile
    return tile

def measure(text, size, bold=False, spacing=0.0):
    unit = size / 10.0 * XF
    w = 0.0
    for ch in text:
        w += adv_units(ch) * unit + spacing
    return w - (spacing if text else 0)

def text(x, y, s, size, col, bold=False, align='l', spacing=0.0):
    """Draw text with cap-top at y. align: 'l', 'c' (x is centre), 'r'."""
    s = s.replace('’', "'").replace('‘', "'").replace('“', '"').replace('”', '"')
    w = measure(s, size, bold, spacing)
    if align == 'c': x -= w/2
    elif align == 'r': x -= w
    unit = size / 10.0 * XF
    cx = x
    buf = cv.buf
    for ch in s:
        if ch != ' ':
            mask, tw, th, pad = glyph_tile(ch, size, bold)
            DX = int(cx*S) - pad
            DY = int(y*S) - pad
            for ty in range(th):
                Y = DY + ty
                if Y < 0 or Y >= CH: continue
                base_m = ty * tw
                base_c = (Y * CW + DX) * 3
                for tx in range(tw):
                    if mask[base_m + tx]:
                        X = DX + tx
                        if 0 <= X < CW:
                            i = base_c + tx*3
                            buf[i] = col[0]; buf[i+1] = col[1]; buf[i+2] = col[2]
        cx += adv_units(ch) * unit + spacing
    return w

def wrap(s, size, bold, maxw, spacing=0.0):
    words = s.split()
    lines, cur = [], ''
    for wd in words:
        trial = (cur + ' ' + wd) if cur else wd
        if measure(trial, size, bold, spacing) <= maxw or not cur:
            cur = trial
        else:
            lines.append(cur); cur = wd
    if cur: lines.append(cur)
    return lines

def chip(x, y, label, size=7.5):
    col = LBL_COL[label]
    w = measure(label, size, True) + 9
    cv.rect(x, y, w, size + 6.5, col)
    text(x + 4.5, y + 3.2, label, size, WHITE, bold=True)
    return w

def pin_badge(cx, cy, n, r=8.5):
    cv.circle(cx, cy, r, RED)
    s = str(n)
    text(cx, cy - 5.2, s, 10.5 if n < 10 else 9.0, WHITE, bold=True, align='c')

# ---------------------------------------------------------------- scenes
def scene_frame(x, y, w, h, sky):
    top = tuple(min(255, c+13) for c in sky)
    bot = tuple(max(0, c-15) for c in sky)
    vgrad(x, y, w, h, top, bot)

def sc_lead(x, y, w, h):
    scene_frame(x, y, w, h, (219, 233, 240))
    # distant mountains
    cv.poly([(x, y+h*0.62), (x+w*0.16, y+h*0.30), (x+w*0.30, y+h*0.55),
             (x+w*0.44, y+h*0.26), (x+w*0.58, y+h*0.58), (x+w*0.70, y+h*0.40),
             (x+w, y+h*0.60), (x+w, y+h), (x, y+h)], (168, 186, 196))
    cv.poly([(x, y+h*0.78), (x+w, y+h*0.72), (x+w, y+h), (x, y+h)], (196, 198, 160))
    # depot (right)
    dx, dy = x+w*0.60, y+h*0.52
    cv.rect(dx, dy, w*0.20, h*0.30, (128, 130, 128))
    cv.poly([(dx-3, dy), (dx+w*0.10, dy-h*0.12), (dx+w*0.20+3, dy)], (96, 96, 96))
    cv.rect(dx+w*0.07, dy+h*0.10, w*0.06, h*0.20, (84, 84, 84))
    # blast cloud above depot
    bx, by = dx + w*0.10, dy - h*0.16
    for ox, oy, rr in [(-16, 4, 11), (-6, -4, 14), (6, -6, 15), (16, 2, 12),
                       (0, 4, 13), (-11, -9, 9), (11, -11, 9)]:
        cv.circle(bx+ox, by+oy, rr, (148, 148, 146))
    for ox, oy, rr in [(-4, 0, 7), (5, -2, 6), (0, 5, 5)]:
        cv.circle(bx+ox, by+oy, rr, (232, 138, 60))
    cv.circle(bx, by, 3.4, (250, 196, 90))
    # schoolhouse (left)
    sx, sy = x+w*0.08, y+h*0.50
    cv.rect(sx, sy, w*0.26, h*0.32, (246, 238, 214))
    cv.poly([(sx-4, sy), (sx+w*0.13, sy-h*0.17), (sx+w*0.26+4, sy)], (172, 74, 52))
    cv.rect(sx+w*0.105, sy+h*0.13, w*0.05, h*0.19, (110, 74, 48))
    cv.rect(sx+w*0.03, sy+h*0.08, w*0.045, h*0.09, (120, 160, 190))
    cv.rect(sx+w*0.185, sy+h*0.08, w*0.045, h*0.09, (120, 160, 190))
    # flag pole + flag
    fx = sx + w*0.13
    cv.line(fx, sy-h*0.15, fx, sy-h*0.40, 1.6, INK)
    cv.poly([(fx, sy-h*0.40), (fx+w*0.055, sy-h*0.365), (fx, sy-h*0.33)], RED)
    # ambulance (bottom right)
    ax, ay = x+w*0.66, y+h*0.70
    cv.rect(ax, ay, w*0.24, h*0.17, WHITE)
    cv.poly([(ax+w*0.24, ay+h*0.05), (ax+w*0.30, ay+h*0.11), (ax+w*0.30, ay+h*0.17),
             (ax+w*0.24, ay+h*0.17)], WHITE)
    cv.rect(ax+w*0.245, ay+h*0.065, w*0.04, h*0.05, (120, 160, 190))
    cv.rect(ax+w*0.10, ay+h*0.045, w*0.018, h*0.075, RED)
    cv.rect(ax+w*0.071, ay+h*0.066, w*0.075, h*0.018, RED)
    cv.circle(ax+w*0.06, ay+h*0.185, 4.2, INK)
    cv.circle(ax+w*0.24, ay+h*0.185, 4.2, INK)
    # scattered schoolbags
    for bx2, by2, c in [(x+w*0.06, y+h*0.86, RED), (x+w*0.16, y+h*0.90, BLUE),
                        (x+w*0.42, y+h*0.88, GOLD)]:
        cv.rect(bx2, by2, 11, 8, c)
        cv.rect(bx2+3, by2-2.5, 5, 3, c)

def sc_balloon(x, y, w, h):
    scene_frame(x, y, w, h, (206, 226, 238))
    for bx, bw, bh, c in [(0.02, 0.16, 0.52, (148, 164, 178)), (0.20, 0.13, 0.40, (168, 182, 194)),
                          (0.70, 0.15, 0.58, (148, 164, 178)), (0.87, 0.12, 0.44, (168, 182, 194))]:
        cv.rect(x+w*bx, y+h*(1-bh), w*bw, h*bh, c)
    # giant balloon: vertical colour bands clipped to the circle
    cx, cy = x+w*0.50, y+h*0.40
    r = h*0.30
    cv.circle(cx, cy, r, (244, 240, 228))
    def band(f0, f1, col):
        pts = []
        for i in range(9):
            xx = cx + (f0 + (f1-f0)*i/8) * r
            yy = cy - sqrt(max(0.0, r*r - (xx-cx)*(xx-cx)))
            pts.append((xx, yy))
        for i in range(8, -1, -1):
            xx = cx + (f0 + (f1-f0)*i/8) * r
            yy = cy + sqrt(max(0.0, r*r - (xx-cx)*(xx-cx)))
            pts.append((xx, yy))
        cv.poly(pts, col)
    band(-1.0, -0.52, (196, 60, 50))
    band(-0.16, 0.16, (52, 96, 160))
    band(0.52, 1.0, (196, 60, 50))
    # basket + ropes
    cv.line(cx-h*0.16, cy+h*0.24, cx-4, cy+h*0.40, 1.1, INK)
    cv.line(cx+h*0.16, cy+h*0.24, cx+4, cy+h*0.40, 1.1, INK)
    cv.rect(cx-6, cy+h*0.40, 12, 7, (140, 100, 60))
    # crowd dots
    for i in range(14):
        cv.circle(x + 8 + i*(w-16)/13, y+h-4.5, 2.2, INK)

def sc_drones(x, y, w, h):
    scene_frame(x, y, w, h, (30, 38, 58))
    # searchlight beams
    cv.poly([(x+w*0.16, y+h), (x+w*0.52, y+h*0.10), (x+w*0.60, y+h*0.14), (x+w*0.30, y+h)], (214, 206, 150))
    cv.poly([(x+w*0.86, y+h), (x+w*0.42, y+h*0.16), (x+w*0.48, y+h*0.22), (x+w*0.98, y+h)], (196, 190, 138))
    # city silhouette
    for bx, bw, bh in [(0.0, 0.18, 0.30), (0.16, 0.14, 0.42), (0.32, 0.16, 0.26),
                       (0.55, 0.15, 0.38), (0.72, 0.13, 0.28), (0.86, 0.14, 0.34)]:
        cv.rect(x+w*bx, y+h*(1-bh), w*bw, h*bh, (12, 15, 24))
    for i in range(10):
        cv.rect(x + 6 + i*(w-14)/9, y+h*0.80, 2.2, 2.2, (250, 214, 120))
    # drones
    for dx, dy, s in [(0.30, 0.26, 1.0), (0.55, 0.18, 0.8), (0.74, 0.32, 0.9), (0.44, 0.38, 0.65)]:
        cx, cy = x+w*dx, y+h*dy
        cv.line(cx-6*s, cy-3*s, cx+6*s, cy+3*s, 1.6, (230, 230, 225))
        cv.line(cx-6*s, cy+3*s, cx+6*s, cy-3*s, 1.6, (230, 230, 225))
        cv.circle(cx, cy, 1.8*s, (240, 90, 70))

def sc_clinic(x, y, w, h):
    scene_frame(x, y, w, h, (226, 232, 226))
    cv.rect(x, y+h*0.78, w, h*0.22, (188, 196, 176))
    # tent
    tx, ty = x+w*0.10, y+h*0.22
    cv.poly([(tx, ty+h*0.56), (tx+w*0.30, ty), (tx+w*0.60, ty+h*0.56)], (233, 226, 198))
    cv.line(tx, ty+h*0.56, tx+w*0.30, ty, 1.3, (150, 144, 124))
    cv.line(tx+w*0.30, ty, tx+w*0.60, ty+h*0.56, 1.3, (150, 144, 124))
    cv.poly([(tx+w*0.24, ty+h*0.56), (tx+w*0.30, ty+h*0.26), (tx+w*0.36, ty+h*0.56)], (120, 120, 116))
    cv.rect(tx+w*0.285, ty+h*0.10, w*0.03, h*0.13, RED)
    cv.rect(tx+w*0.262, ty+h*0.135, w*0.075, h*0.045, RED)
    # ambulance
    ax, ay = x+w*0.62, y+h*0.52
    cv.rect(ax, ay, w*0.30, h*0.24, WHITE)
    cv.rect(ax+w*0.115, ay+h*0.05, w*0.028, h*0.13, RED)
    cv.rect(ax+w*0.093, ay+h*0.083, w*0.072, h*0.028, RED)
    cv.circle(ax+w*0.07, ay+h*0.27, 3.4, INK)
    cv.circle(ax+w*0.24, ay+h*0.27, 3.4, INK)

def sc_myanmar(x, y, w, h):
    scene_frame(x, y, w, h, (232, 224, 198))
    cv.rect(x, y+h*0.76, w, h*0.24, (176, 186, 148))
    # hall with bunting
    hx, hy = x+w*0.08, y+h*0.38
    cv.rect(hx, hy, w*0.44, h*0.38, (246, 240, 220))
    cv.poly([(hx-3, hy), (hx+w*0.22, hy-h*0.16), (hx+w*0.44+3, hy)], (150, 96, 60))
    for i in range(5):
        cv.circle(hx + 6 + i*w*0.085, hy + 4 + (i % 2)*2, 2.4,
                  [RED, GOLD, BLUE, (46, 125, 50), RED][i])
    # jet
    jx, jy = x+w*0.72, y+h*0.20
    cv.poly([(jx-14, jy+3), (jx+12, jy-3), (jx+16, jy), (jx+12, jy+4), (jx-8, jy+5)], (90, 96, 104))
    cv.poly([(jx-12, jy+2), (jx-16, jy-6), (jx-9, jy+1)], (90, 96, 104))
    # smoke
    for ox, oy, rr in [(0, 0, 6), (8, -5, 8), (17, -8, 6)]:
        cv.circle(x+w*0.66+ox, y+h*0.52+oy, rr, (150, 148, 142))

def sc_missiles(x, y, w, h):
    scene_frame(x, y, w, h, (34, 42, 66))
    for bx, bw, bh in [(0.0, 0.2, 0.30), (0.22, 0.16, 0.44), (0.42, 0.18, 0.34),
                       (0.64, 0.15, 0.48), (0.82, 0.18, 0.30)]:
        cv.rect(x+w*bx, y+h*(1-bh), w*bw, h*bh, (14, 18, 30))
    for i in range(8):
        cv.rect(x + 8 + i*(w-16)/7, y+h*0.86, 2, 2, (250, 214, 120))
    # missile arcs
    cv.line(x+w*0.06, y+h*0.10, x+w*0.40, y+h*0.42, 1.6, (240, 160, 90))
    cv.line(x+w*0.98, y+h*0.08, x+w*0.62, y+h*0.40, 1.6, (240, 160, 90))
    cv.line(x+w*0.50, y+h*0.96, x+w*0.44, y+h*0.48, 1.6, (220, 230, 240))
    # burst
    bx, by = x+w*0.44, y+h*0.44
    for a in range(8):
        ang = a * pi / 4
        cv.line(bx, by, bx + 7*cos(ang), by + 7*sin(ang), 1.5, (250, 214, 120))
    cv.circle(bx, by, 2.6, (250, 226, 150))

def sc_quake(x, y, w, h):
    scene_frame(x, y, w, h, (208, 226, 236))
    cv.rect(x, y+h*0.72, w, h*0.28, (150, 154, 158))
    # runway crack
    pts = [(x+w*0.05, y+h*0.86), (x+w*0.30, y+h*0.82), (x+w*0.48, y+h*0.88),
           (x+w*0.70, y+h*0.83), (x+w*0.95, y+h*0.87)]
    for i in range(len(pts)-1):
        cv.line(pts[i][0], pts[i][1], pts[i+1][0], pts[i+1][1], 2.0, (52, 52, 54))
    # jet
    jx, jy = x+w*0.52, y+h*0.30
    cv.poly([(jx-26, jy), (jx+22, jy-4), (jx+30, jy+1), (jx+22, jy+5), (jx-18, jy+4)], (238, 240, 242))
    cv.poly([(jx-20, jy-1), (jx-30, jy-11), (jx-22, jy-11), (jx-12, jy-2)], (52, 96, 160))
    cv.poly([(jx+2, jy+3), (jx-6, jy+13), (jx+2, jy+13), (jx+10, jy+4)], (52, 96, 160))
    for i in range(5):
        cv.circle(jx-14+i*9, jy+1, 1.7, (90, 130, 170))
    # glass shards
    for sx, sy in [(0.10, 0.18), (0.86, 0.55), (0.16, 0.55)]:
        cv.poly([(x+w*sx, y+h*sy), (x+w*sx+6, y+h*sy+2), (x+w*sx+2, y+h*sy+7)], (170, 205, 225))

def sc_tirana(x, y, w, h):
    scene_frame(x, y, w, h, (222, 230, 234))
    cv.rect(x, y+h*0.80, w, h*0.20, (170, 172, 168))
    # water cannon truck
    tx, ty = x+w*0.60, y+h*0.44
    cv.rect(tx, ty, w*0.32, h*0.30, (70, 110, 150))
    cv.rect(tx+w*0.05, ty-h*0.10, w*0.10, h*0.10, (70, 110, 150))
    cv.circle(tx+w*0.07, ty+h*0.33, 4, INK)
    cv.circle(tx+w*0.26, ty+h*0.33, 4, INK)
    # water arc
    for t in [i/12 for i in range(13)]:
        wx = tx - 4 - t*w*0.34
        wy = ty - h*0.08 + (t*t)*h*0.34 - t*h*0.10
        cv.circle(wx, wy, 1.8, (120, 180, 225))
    # crowd + flag
    for i in range(9):
        cv.circle(x + 8 + i*(w*0.42)/8, y+h*0.72 + (i % 3)*3, 3.2, INK)
    cv.line(x+w*0.14, y+h*0.30, x+w*0.14, y+h*0.66, 1.6, INK)
    cv.poly([(x+w*0.14, y+h*0.30), (x+w*0.14+w*0.11, y+h*0.36), (x+w*0.14, y+h*0.42)], RED)

def sc_rig(x, y, w, h):
    scene_frame(x, y, w, h, (198, 224, 232))
    cv.rect(x, y+h*0.66, w, h*0.34, (84, 140, 178))
    for i in range(6):
        cv.line(x+4+i*w*0.18, y+h*0.78, x+16+i*w*0.18, y+h*0.78, 1.4, (150, 190, 215))
    # platform + derrick
    px, py = x+w*0.16, y+h*0.60
    cv.rect(px, py, w*0.42, h*0.07, (70, 74, 80))
    cv.line(px+w*0.08, py+h*0.07, px+w*0.08, y+h*0.86, 2.2, (70, 74, 80))
    cv.line(px+w*0.36, py+h*0.07, px+w*0.36, y+h*0.86, 2.2, (70, 74, 80))
    cv.poly([(px+w*0.13, py), (px+w*0.21, py-h*0.34), (px+w*0.29, py)], (70, 74, 80))
    cv.line(px+w*0.155, py-h*0.10, px+w*0.265, py-h*0.10, 1.6, (70, 74, 80))
    cv.line(px+w*0.175, py-h*0.20, px+w*0.245, py-h*0.20, 1.6, (70, 74, 80))
    # scales
    sx, sy = x+w*0.74, y+h*0.16
    cv.line(sx, sy, sx, sy+h*0.34, 2.0, GOLD)
    cv.line(sx-w*0.10, sy+h*0.03, sx+w*0.10, sy+h*0.03, 2.0, GOLD)
    for sgn in (-1, 1):
        ex = sx + sgn*w*0.10
        cv.line(ex, sy+h*0.03, ex-w*0.045, sy+h*0.20, 1.3, GOLD)
        cv.line(ex, sy+h*0.03, ex+w*0.045, sy+h*0.20, 1.3, GOLD)
        cv.poly([(ex-w*0.05, sy+h*0.20), (ex+w*0.05, sy+h*0.20), (ex, sy+h*0.26)], GOLD)
    cv.rect(sx-w*0.05, sy+h*0.35, w*0.10, h*0.045, GOLD)

def sc_vial(x, y, w, h):
    scene_frame(x, y, w, h, (216, 234, 214))
    # vial
    vx, vy = x+w*0.30, y+h*0.20
    cv.rect(vx, vy, w*0.20, h*0.10, (110, 116, 120))
    cv.rect(vx-w*0.03, vy+h*0.10, w*0.26, h*0.52, (238, 244, 246))
    cv.rect(vx-w*0.03, vy+h*0.34, w*0.26, h*0.28, (120, 190, 150))
    cv.rect(vx+w*0.015, vy+h*0.16, w*0.10, h*0.13, WHITE)
    cv.rect(vx+w*0.058, vy+h*0.185, w*0.018, h*0.075, RED)
    cv.rect(vx+w*0.032, vy+h*0.207, w*0.068, h*0.018, RED)
    # syringe
    cv.line(x+w*0.62, y+h*0.62, x+w*0.80, y+h*0.30, 3.2, (200, 208, 212))
    cv.line(x+w*0.80, y+h*0.30, x+w*0.86, y+h*0.22, 1.4, INK)
    cv.rect(x+w*0.585, y+h*0.60, w*0.07, h*0.05, (110, 116, 120))

def sc_heli(x, y, w, h):
    vgrad(x, y, w, h, (216, 233, 241), (196, 218, 226))
    # green ridges
    cv.poly([(x, y+h*0.55), (x+w*0.3, y+h*0.34), (x+w*0.55, y+h*0.58),
             (x+w*0.8, y+h*0.38), (x+w, y+h*0.55), (x+w, y+h), (x, y+h)], (110, 160, 96))
    cv.poly([(x, y+h*0.72), (x+w*0.4, y+h*0.55), (x+w*0.7, y+h*0.74),
             (x+w, y+h*0.62), (x+w, y+h), (x, y+h)], (84, 138, 78))
    # helicopter
    hx, hy = x+w*0.48, y+h*0.30
    cv.circle(hx, hy, h*0.13, (196, 90, 50))
    cv.poly([(hx-4, hy-h*0.02), (hx+w*0.30, hy-h*0.10), (hx+w*0.32, hy-h*0.02), (hx, hy+h*0.05)], (196, 90, 50))
    cv.poly([(hx+w*0.30, hy-h*0.10), (hx+w*0.35, hy-h*0.20), (hx+w*0.33, hy-h*0.06)], (150, 66, 38))
    cv.circle(hx-w*0.02, hy, h*0.075, (170, 210, 228))
    cv.line(hx-w*0.16, hy-h*0.155, hx+w*0.16, hy-h*0.155, 2.4, INK)
    cv.line(hx, hy-h*0.13, hx, hy-h*0.155, 2.4, INK)
    cv.line(hx-w*0.08, hy+h*0.15, hx+w*0.10, hy+h*0.15, 2.0, INK)

def sc_flood(x, y, w, h):
    scene_frame(x, y, w, h, (214, 226, 230))
    cv.rect(x, y+h*0.52, w, h*0.48, (146, 116, 84))
    for i in range(5):
        cv.line(x+6+i*w*0.2, y+h*0.66, x+22+i*w*0.2, y+h*0.66, 1.5, (178, 152, 116))
    # houses half-submerged
    for hx, hw, c in [(0.06, 0.24, (240, 234, 214)), (0.62, 0.26, (238, 226, 200))]:
        cv.rect(x+w*hx, y+h*0.30, w*hw, h*0.30, c)
        cv.poly([(x+w*hx-3, y+h*0.30), (x+w*(hx+hw/2), y+h*0.13), (x+w*(hx+hw)+3, y+h*0.30)], (150, 84, 56))
    # boat
    bx, by = x+w*0.40, y+h*0.60
    cv.poly([(bx, by), (bx+w*0.20, by), (bx+w*0.16, by+h*0.10), (bx+w*0.04, by+h*0.10)], (120, 74, 44))
    cv.circle(bx+w*0.10, by-h*0.05, 3.2, INK)

def sc_skater(x, y, w, h):
    scene_frame(x, y, w, h, (38, 48, 74))
    for i in range(5):
        cv.circle(x + w*(0.12 + i*0.19), y+h*0.12, 2.6, (250, 226, 150))
    cv.rect(x, y+h*0.72, w, h*0.28, (196, 222, 234))
    cv.line(x+4, y+h*0.80, x+w-4, y+h*0.78, 1.3, (160, 196, 214))
    # skater mid-jump (bold simple figure)
    cx, cy = x+w*0.50, y+h*0.44
    cv.circle(cx, cy-h*0.16, 3.6, (240, 214, 180))
    cv.line(cx, cy-h*0.12, cx-w*0.03, cy+h*0.04, 3.4, (196, 60, 50))
    cv.line(cx-w*0.01, cy-h*0.08, cx-w*0.17, cy-h*0.17, 3.0, (196, 60, 50))
    cv.line(cx-w*0.01, cy-h*0.08, cx+w*0.16, cy-h*0.02, 3.0, (196, 60, 50))
    cv.line(cx-w*0.03, cy+h*0.04, cx-w*0.15, cy+h*0.16, 3.0, INK)
    cv.line(cx-w*0.03, cy+h*0.04, cx+w*0.14, cy+h*0.13, 3.0, INK)
    cv.line(cx-w*0.15, cy+h*0.16, cx-w*0.20, cy+h*0.15, 2.2, (220, 226, 230))
    cv.line(cx+w*0.14, cy+h*0.13, cx+w*0.19, cy+h*0.14, 2.2, (220, 226, 230))

SCENES = [sc_balloon, sc_drones, sc_clinic, sc_myanmar, sc_missiles, sc_quake,
          sc_tirana, sc_rig, sc_vial, sc_heli, sc_flood, sc_skater]

# ---------------------------------------------------------------- map
NAM = [(-168,65),(-135,69),(-115,70),(-95,68),(-82,66),(-78,62),(-65,60),(-56,50),
       (-64,44),(-70,41),(-75,35),(-80,31),(-81,25),(-84,28),(-89,29),(-94,29),
       (-97,26),(-97,20),(-94,18),(-90,21),(-87,21),(-86,13),(-83,9),(-79,9),
       (-82,8),(-88,13),(-95,16),(-102,18),(-105,22),(-110,24),(-114,29),
       (-117,33),(-122,37),(-124,44),(-124,48),(-130,55),(-145,60),(-158,58)]
GRL = [(-45,60),(-30,68),(-22,70),(-25,76),(-40,80),(-55,76),(-53,68)]
SAM = [(-79,9),(-75,11),(-70,12),(-62,10),(-55,6),(-50,0),(-44,-3),(-38,-5),
       (-40,-10),(-39,-13),(-40,-20),(-45,-23),(-50,-28),(-55,-33),(-58,-38),
       (-62,-41),(-65,-45),(-67,-50),(-68,-54),(-71,-54),(-73,-50),(-73,-44),
       (-73,-37),(-71,-30),(-70,-20),(-75,-15),(-79,-8),(-80,-4),(-80,1),(-77,4)]
AFR = [(-6,35),(0,36),(10,37),(20,32),(30,31),(35,28),(38,22),(40,15),(43,12),
       (48,11),(51,12),(46,5),(42,-2),(40,-8),(40,-15),(38,-20),(35,-24),
       (32,-29),(28,-33),(20,-35),(17,-32),(15,-27),(13,-18),(12,-10),(9,-2),
       (9,4),(4,6),(-2,5),(-8,4),(-13,8),(-16,12),(-17,15),(-16,20),(-15,25),
       (-13,28),(-9,31)]
MAD = [(44,-16),(49,-14),(50,-18),(47,-24),(45,-25),(44,-20)]
EUR = [(-9,37),(-9,43),(-2,44),(-1,47),(-5,48),(0,50),(3,52),(6,53),(8,55),
       (8,58),(10,59),(13,55),(18,56),(20,54),(24,58),(21,60),(24,63),(21,65),
       (25,70),(32,70),(45,68),(60,69),(75,70),(90,72),(105,77),(120,73),
       (135,71),(150,70),(162,69),(178,66),(178,64),(170,60),(162,58),(157,51),
       (150,45),(142,42),(141,38),(138,34),(134,34),(130,32),(127,35),(122,32),
       (121,28),(118,25),(114,22),(109,19),(108,14),(107,9),(104,2),(101,6),
       (99,9),(97,15),(94,17),(91,22),(89,22),(87,20),(84,18),(81,15),(80,13),
       (78,9),(76,10),(73,16),(70,21),(67,24),(62,25),(58,25),(54,26),(51,28),
       (49,30),(50,26),(55,24),(58,22),(55,19),(53,16),(48,14),(44,12),(42,13),
       (39,16),(38,21),(36,28),(34,28),(36,32),(33,36),(30,36),(27,36),(23,36),
       (22,38),(20,39),(19,41),(17,41),(15,40),(16,38),(18,39),(19,42),(16,44),
       (13,45),(12,43),(10,44),(7,44),(5,43),(3,42),(0,39)]
UK  = [(-5,50),(-1,51),(-1,53),(-3,55),(-5,58),(-7,57),(-6,54),(-5,52)]
JPN = [(130,31),(132,33),(135,34),(138,35),(140,37),(141,40),(142,43),(141,45),
       (139,39),(137,35),(134,34),(131,32)]
IDN = [(95,5),(99,2),(103,-2),(106,-6),(110,-7),(114,-8),(118,-9),(122,-10),
       (126,-9),(130,-4),(134,-3),(138,-3),(141,-5),(141,-8),(137,-7),(132,-4),
       (128,-2),(124,-6),(119,-6),(115,-4),(110,-3),(105,-3),(100,1),(96,4)]
BOR = [(109,1),(111,3),(114,4),(117,6),(119,3),(118,0),(116,-3),(112,-3),(110,-1)]
PHL = [(120,18),(121,16),(122,14),(121,12),(120,13),(119,15)]
AUS = [(113,-22),(114,-28),(115,-33),(118,-35),(124,-33),(129,-32),(132,-32),
       (135,-35),(137,-35),(139,-37),(142,-38),(145,-38),(147,-38),(150,-37),
       (153,-32),(153,-27),(151,-24),(149,-20),(146,-19),(143,-15),(142,-11),
       (142,-15),(141,-18),(139,-18),(136,-15),(135,-12),(132,-11),(130,-12),
       (126,-14),(122,-17),(118,-20)]
NZL = [(167,-45),(171,-42),(173,-39),(175,-37),(174,-39),(172,-41),(169,-46)]
LANDS = [NAM, GRL, SAM, AFR, MAD, EUR, UK, JPN, IDN, BOR, PHL, AUS, NZL]
PINS = [(1, 71, 34.5), (2, 121, 25), (3, -74, 40.7), (4, 30.5, 50.4),
        (5, 34.3, 31.4), (6, 96, 21), (7, 46.7, 24.6), (8, -118, 34),
        (9, 19.8, 41.3), (10, -58, -51.7), (11, 32.5, 1.5), (12, -74, -12.5),
        (13, -80.6, -5.2), (14, 139.7, 35.7)]

def draw_map(x, y, w, h):
    vgrad(x, y, w, h, (238, 245, 246), (224, 235, 237))
    def mx(lon): return x + (lon + 170) / 360.0 * w
    def my(lat): return y + (82 - lat) / 142.0 * h
    for land in LANDS:
        cv.poly([(mx(lon), my(lat)) for lon, lat in land], LAND)
    for n, lon, lat in PINS:
        px, py = mx(lon), my(lat)
        cv.circle(px, py, 7.6, RED)
        s = str(n)
        text(px, py - 4.4, s, 9.5 if n < 10 else 8.2, WHITE, bold=True, align='c')

# ---------------------------------------------------------------- content
CARDS = [
    ("MACY'S PARADE LATE", 'CONFIRMED', 'THE HEAR · EURONEWS',
     "Postponed by storms, the 100th parade marched on Saturday: 100 balloons, 1,000 clowns."),
    ("162 DRONES OVERNIGHT", 'CONFIRMED', 'KYIV INDEPENDENT',
     "Ukraine said 141 of 162 drones were downed or jammed; at least 9 killed in three cities."),
    ("MSF MOURNS CLINIC GUARDS", 'REPORTED', 'MSF · BBC NEWS',
     "Two watchmen killed at its Gaza City clinic, struck Friday night; WHO condemns it."),
    ("AIRSTRIKES KILL DOZENS", 'REPORTED', 'THE GUARDIAN',
     "Witnesses said some 20 died at a wedding venue; a market was also hit."),
    ("MISSILES OVER RIYADH", 'CLAIM', 'STRAITS TIMES',
     "Riyadh says missiles were intercepted; Houthis claim airport hits. Both sides' claims."),
    ("QUAKE SHAKES LOS ANGELES", 'CONFIRMED', 'THE GUARDIAN',
     "Magnitude 5.0 off the coast: glass shattered at LAX and a jet aborted its landing."),
    ("PROTESTS ROCK TIRANA", 'CONFIRMED', 'CBC NEWS',
     "Thousands demand PM Rama quit on Independence Day; water cannon used, 30 hurt."),
    ("OIL PROJECT BACKED", 'CONFIRMED', 'ITLOS · BBC',
     "Sea tribunal votes 18-3 against freezing the Falklands Sea Lion oil project."),
    ("FIRST MRNA EBOLA TRIAL", 'CONFIRMED', 'AFRICANEWS',
     "Uganda begins Africa's first mRNA Ebola vaccine trial; no vaccine approved yet."),
    ("HELICOPTER CRASH IN PERU", 'CONFIRMED', 'BBC NEWS',
     "Rescue helicopter down in the VRAEM valley: 8 soldiers dead, the pilot survived."),
    ("FLOODS HIT PERU, ECUADOR", 'CONFIRMED', 'THE GUARDIAN',
     "Rivers overflow: 47,000 people affected in Ecuador, 2,000 families in Piura."),
    ("MALININ'S RECORD SKATE", 'CONFIRMED', 'JAPAN TIMES',
     "World-record 114.81 short program in Tokyo; Malinin wins the NHK Trophy."),
]
BRIEFS = [
    ("RUSSIA CLAIMS 1,246 DRONES DOWNED", 'CLAIM', 'RUSSIA DEF MIN'),
    ("KYIV INFRASTRUCTURE HIT; CUT WARNINGS", 'CONFIRMED', 'THE HEAR'),
    ("UKRAINE MARKS HOLODOMOR REMEMBRANCE", 'CONFIRMED', 'THE HEAR'),
    ("BLACK FRIDAY ONLINE SALES HIT $13.1BN", 'CONFIRMED', 'REUTERS'),
    ("PENTAGON DENIES AIR FORCE HACK REPORT", 'REPORTED', 'REUTERS'),
    ("OPENAI COUNTERSUES APPLE OVER SECRETS", 'CONFIRMED', 'BBC NEWS'),
    ("SPAIN IN REFLECTION DAY BEFORE VOTE", 'PENDING', 'EL PAIS'),
    ("44,500 MARCH IN FRANCE AGAINST VIOLENCE", 'CONFIRMED', 'THE HEAR'),
    ("UK WELFARE DEPARTMENT CONFIRMS CYBERATTACK", 'CONFIRMED', 'THE GUARDIAN'),
    ("KENYA CULT LEADER CONVICTED OVER 123 DEATHS", 'CONFIRMED', 'BBC NEWS'),
    ("GUINEA-BISSAU JUNTA DELAYS ELECTIONS TO 2028", 'CONFIRMED', 'AFRICANEWS'),
    ("EIGHT BODIES FOUND ON BOAT OFF CANARIES", 'CONFIRMED', 'HORIZON'),
    ("LABOR LOSES VICTORIA AFTER 12 YEARS", 'CONFIRMED', 'THE GUARDIAN'),
    ("STORMS FLOOD AUSTRALIA'S EAST COAST", 'CONFIRMED', 'THE GUARDIAN'),
    ("JAPAN BIRTHS RISE FIRST TIME IN 11 YEARS", 'CONFIRMED', 'JAPAN TIMES'),
    ("IRAN VOWS TO BREAK BLOCKADE", 'CLAIM', 'THE HEAR'),
    ("ERDOGAN HOSTS GREEK PRESIDENT SINCE 2017", 'CONFIRMED', 'THE HEAR'),
    ("VENEZUELA TO REPEAL LAW BARRING OPPOSITION", 'CONFIRMED', 'AL JAZEERA'),
    ("UN WARNS HUNGER TO DEEPEN IN 16 COUNTRIES", 'FORECAST', 'CBC NEWS'),
    ("BRENTFORD THRASH MANCHESTER UNITED 4-0", 'CONFIRMED', 'REUTERS'),
    ("PALMEIRAS WIN FOURTH LIBERTADORES TITLE", 'CONFIRMED', 'FIFA'),
    ("RUSSELL TAKES POLE FOR QATAR GRAND PRIX", 'CONFIRMED', 'BBC SPORT'),
    ("ALAVES STUN REAL MADRID 2-1; BELLINGHAM OFF", 'CONFIRMED', 'GUARDIAN SPORT'),
    ("US WOMEN WIN 8-0, REACH 2027 WORLD CUP", 'CONFIRMED', 'CBC SPORTS'),
    ("NETANYAHU OFFERS EISENKOT FIRST TURN", 'CONFIRMED', 'REUTERS'),
]
NUMBERS = [("10", "KILLED AT KUNAR SCHOOL"),
           ("$13.1BN", "BLACK FRIDAY ONLINE SALES"),
           ("1,246", "DRONES MOSCOW CLAIMS DOWNED"),
           ("18-3", "TRIBUNAL REFUSES OIL FREEZE"),
           ("114.81", "MALININ WORLD RECORD")]

MX = 22            # page margin
PW = W - 2*MX      # page width

def build():
    vgrad(0, 0, W, H, (252, 248, 238), (245, 239, 223))
    # ---------------- masthead
    text(W/2, 6, "THE WORLD IN ONE DAY", 52, INK, bold=True, align='c', spacing=1)
    cv.rect(MX, 64, PW, 2.6, RED)
    text(MX, 70, "SATURDAY 28 NOVEMBER 2026", 13.5, RED, bold=True)
    text(W-MX, 72, "40 STORIES · 8 REGIONS · ONE PAGE", 10.5, GREY, align='r')
    # region chips line (runs, centred)
    runs = [("EUROPE ", False, INK), ("12", True, RED), ("  ·  ASIA ", False, INK),
            ("6", True, RED), ("  ·  NORTH AMERICA ", False, INK), ("6", True, RED),
            ("  ·  SOUTH AMERICA ", False, INK), ("5", True, RED),
            ("  ·  MIDDLE EAST ", False, INK), ("5", True, RED),
            ("  ·  AFRICA ", False, INK), ("3", True, RED),
            ("  ·  OCEANIA ", False, INK), ("2", True, RED),
            ("  ·  WORLD ", False, INK), ("1", True, RED)]
    total = sum(measure(t, 10.5, b) for t, b, c in runs)
    cx = (W - total) / 2
    for t, b, c in runs:
        cx += text(cx, 90, t, 10.5, c, bold=b)
    # ---------------- timeline
    text(MX, 110, "THE DAY IN UTC", 10, INK, bold=True)
    tl_x0, tl_x1, tl_y = 150, W-MX, 128
    cv.line(tl_x0, tl_y, tl_x1, tl_y, 1.6, LGREY)
    # (time, frac, label, time_x_override, label_x_override)
    events = [("00:00", 0.0, "TAIWAN POLLS OPEN", None, None),
              ("05:30", 5.5/24, "KUNAR BLAST", None, None),
              ("08:00", 8.0/24, "TAIWAN POLLS CLOSE", None, None),
              ("~09:00", 9.0/24, "FIRST WINNERS DECLARED", 458, 502)]
    for tm, frac, label, txo, lxo in events:
        ex = tl_x0 + frac * (tl_x1 - tl_x0)
        cv.circle(ex, tl_y, 3.4, RED)
        if txo:
            text(txo, 106, tm, 9.5, DRED, bold=True)
        else:
            text(ex, 106, tm, 9.5, DRED, bold=True, align='c')
        if lxo:
            text(lxo, 136, label, 8.5, GREY)
        else:
            text(ex, 136, label, 8.5, GREY, align='c')
    # ---------------- top band
    band_y, band_h = 158, 254
    # lead card
    lx, lw = MX, 430
    cv.rect(lx, band_y, lw, band_h, PAPER)
    cv.frame(lx, band_y, lw, band_h, INK, 1.4)
    sc_lead(lx+8, band_y+8, lw-16, 88)
    pin_badge(lx+19, band_y+19, 1)
    chip(lx+lw-8-measure('CONFIRMED', 7.5, True)-9, band_y+12, 'CONFIRMED')
    hy = band_y + 104
    for ln in wrap("BLAST BESIDE SCHOOL IN KUNAR KILLS 10, WOUNDS 110", 20, True, lw-20):
        text(lx+10, hy, ln, 20, INK, bold=True)
        hy += 24
    dy = hy + 4
    for ln in wrap("An explosion at a depot storing mining explosives beside "
                   "Shagai Middle School in Asadabad, at 05:30 UTC. Most of "
                   "the dead and wounded were students.", 10, False, lw-20):
        text(lx+10, dy, ln, 10, INK)
        dy += 12.5
    ty = dy + 5
    for ln in wrap("TOLL: 10 DEAD, ~110 WOUNDED — INTERIOR MINISTRY VIA AP; "
                   "EARLY REPORTS SAID 7 DEAD AND 90+ WOUNDED.", 9, True, lw-20):
        text(lx+10, ty, ln, 9, DRED, bold=True)
        ty += 11.5
    text(lx+lw-10, band_y+band_h-13, "SOURCES: AP · AL JAZEERA", 7.5, GREY, align='r')
    # taiwan card
    tx, tw = 464, 230
    cv.rect(tx, band_y, tw, band_h, PAPER)
    cv.frame(tx, band_y, tw, band_h, INK, 1.4)
    pin_badge(tx+11, band_y+15, 2, r=8)
    text(tx+24, band_y+8, "TAIWAN VOTES", 14, INK, bold=True)
    chip(tx+tw-8-measure('CONFIRMED', 7.5, True)-9, band_y+10, 'CONFIRMED')
    # 22 chief-post squares: 9 red (DPP), 13 slate
    sq, gap = 21, 4.6
    gx, gy = tx+12, band_y+30
    for i in range(22):
        col_i, row_i = i % 6, i // 6
        c = RED if i < 9 else (122, 134, 153)
        cv.rect(gx + col_i*(sq+gap), gy + row_i*(sq+gap), sq, sq, c)
    text(tx+12, gy+4*(sq+gap)+4, "DPP (RED) WINS 9 OF 22 POSTS", 9.5, INK, bold=True)
    caps = ["DPP'S BEST LOCAL SHOWING IN A DECADE.",
            "KMT HOLDS TAIPEI: MAYOR CHIANG WAN-AN RE-ELECTED OVER THE DPP.",
            "REFERENDUM PASSES: 'NUCLEAR-FREE HOMELAND' DROPPED."]
    cy = gy + 4*(sq+gap) + 19
    for cap in caps:
        for ln in wrap(cap, 9, False, tw-24):
            text(tx+12, cy, ln, 9, INK)
            cy += 11.5
        cy += 3
    text(tx+tw-10, band_y+band_h-13, "REUTERS · AP", 7.5, GREY, align='r')
    # map card
    mxp, mwp = 706, W-MX-706
    cv.rect(mxp, band_y, mwp, band_h, PAPER)
    cv.frame(mxp, band_y, mwp, band_h, INK, 1.4)
    text(mxp+10, band_y+8, "WHERE IT HAPPENED", 13, INK, bold=True)
    draw_map(mxp+8, band_y+30, mwp-16, 188)
    text(mxp+mwp/2, band_y+band_h-16, "14 NUMBERED STORIES PINNED TO THE MAP",
         8.5, GREY, align='c')
    # ---------------- day in numbers
    ny = 420
    cv.line(MX, ny-4, W-MX, ny-4, 1.2, LGREY)
    cell = PW / 5
    for i, (num, lab) in enumerate(NUMBERS):
        cx = MX + cell*i + cell/2
        text(cx, ny+2, num, 21, RED, bold=True, align='c')
        text(cx, ny+30, lab, 7.5, GREY, align='c')
        if i:
            cv.line(MX + cell*i, ny+2, MX + cell*i, ny+38, 1.0, LGREY)
    cv.line(MX, ny+44, W-MX, ny+44, 1.2, LGREY)
    # ---------------- pictured cards
    gy0 = 468
    cw4 = (PW - 3*10) / 4
    ch4 = 106
    for idx, (head, label, src, detail) in enumerate(CARDS):
        col_i, row_i = idx % 4, idx // 4
        x = MX + col_i*(cw4+10)
        y = gy0 + row_i*(ch4+5)
        cv.rect(x, y, cw4, ch4, PAPER)
        cv.frame(x, y, cw4, ch4, LGREY, 1.0)
        SCENES[idx](x+1, y+1, cw4-2, 35)
        pin_badge(x+10.5, y+10.5, idx+3, r=7.6)
        chip(x+cw4-3-measure(label, 6.8, True)-8, y+3, label, size=6.8)
        hlines = wrap(head, 12, True, cw4-12)
        hy2 = y + 40
        for ln in hlines[:2]:
            text(x+6, hy2, ln, 12, INK, bold=True)
            hy2 += 14.5
        dy2 = hy2 + 1
        maxdet = 2 if len(hlines) > 1 else 3
        for ln in wrap(detail, 9, False, cw4-12)[:maxdet]:
            if dy2 > y + ch4 - 24: break
            text(x+6, dy2, ln, 9, INK)
            dy2 += 11.5
        text(x+6, y+ch4-11, src, 7.5, GREY)
    # ---------------- briefs
    by = 806
    text(MX, by, "ALSO ON SATURDAY", 14, DRED, bold=True)
    text(W-MX, by+3, "EVERY LINE DATED 28 NOV", 8.5, GREY, align='r')
    cv.line(MX, by+19, W-MX, by+19, 1.2, LGREY)
    cols_x = [MX, 352, 682]
    col_w = 320
    per = [9, 8, 8]
    bi = 0
    for ci in range(3):
        yy = by + 28
        for _ in range(per[ci]):
            head, label, src = BRIEFS[bi]; bi += 1
            cv.rect(cols_x[ci], yy+2.5, 6.5, 6.5, LBL_COL[label])
            hx = cols_x[ci] + 11
            avail = col_w - 11
            sw = measure(src, 7.2, False)
            hsz = 9.0
            while hsz > 7.4 and measure(head, hsz, True) + 6 + sw > avail:
                hsz -= 0.5
            hw = measure(head, hsz, True)
            text(hx, yy, head, hsz, INK, bold=True)
            if hw + 6 + sw <= avail:
                text(hx + hw + 6, yy+1, src, 7.2, GREY)
            yy += 13
    # ---------------- bottom band
    bot = 956
    cv.line(MX, bot-4, W-MX, bot-4, 1.2, LGREY)
    text(MX, bot, "DATE CHECK — LEFT OUT, WITH THEIR REAL DATES", 9.5, DRED, bold=True)
    dc = ("US STRIKE ON THE PACIFIC ARCHER, GULF OF OMAN — THU 26 NOV · HOUTHI HIT "
          "ON JAZAN REFINERY — 26 NOV · MSF GAZA CLINIC STRUCK FRI NIGHT 27 NOV "
          "(SATURDAY FALLOUT: CARD 5) · NIZHYN STRIKE — FRI 27 NOV · EU BUDGET "
          "SUMMIT FAILURE — FRI 27 NOV · ESA HERA/DART IMAGES — 25 NOV · ECUADOR "
          "FLOOD TOLL OF 34 COUNTS DEATHS SINCE AUGUST.")
    dy3 = bot + 14
    for ln in wrap(dc, 8.2, False, 620):
        text(MX, dy3, ln, 8.2, INK)
        dy3 += 10.8
    # legend, two columns
    leg_x = 662
    text(leg_x, bot, "HOW SURE ARE WE?", 9.5, INK, bold=True)
    items = [('OFFICIAL', "AUTHORITY'S WORD"), ('CONFIRMED', "2+ OUTLETS AGREE"),
             ('REPORTED', "ONE OUTLET"), ('CLAIM', "ONE SIDE ONLY"),
             ('PENDING', "STILL TO COME"), ('FORECAST', "WARNING ONLY")]
    for i, (lab, dfn) in enumerate(items):
        col_i, row_i = i % 2, i // 2
        xx = leg_x + col_i*172
        yy = bot + 15 + row_i*15
        cv.rect(xx, yy+1.5, 7, 7, LBL_COL[lab])
        text(xx+11, yy, lab, 8.5, INK, bold=True)
        lw2 = measure(lab, 8.5, True)
        text(xx+13+lw2, yy+0.5, "· " + dfn, 7.8, GREY)

build()

# ---------------------------------------------------------------- output
def downscale():
    out = bytearray(W * H * 3)
    buf = cv.buf
    for oy in range(H):
        r0 = (2*oy) * CW * 3
        r1 = (2*oy+1) * CW * 3
        orow = oy * W * 3
        for ox in range(W):
            i0 = r0 + 2*ox*3; i1 = r1 + 2*ox*3; io = orow + ox*3
            for c in range(3):
                out[io+c] = (buf[i0+c] + buf[i0+c+3] + buf[i1+c] + buf[i1+c+3]) >> 2
    return bytes(out)

def png_bytes(rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y*stride:(y+1)*stride]
    def chunk(typ, data):
        c = struct.pack('>I', len(data)) + typ + data
        return c + struct.pack('>I', zlib.crc32(typ + data) & 0xffffffff)
    ihdr = struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', ihdr) +
            chunk(b'IDAT', zlib.compress(bytes(raw), 6)) + chunk(b'IEND', b''))

def add_grain(rgb):
    """Very subtle deterministic print grain on the final image, applied in
    2x2 blocks (a whisper of newsprint texture, far lighter than V1's)."""
    state = 987654321
    stride = W * 3
    for by in range(0, H, 2):
        for bx in range(0, W, 2):
            state = (state * 1103515245 + 12345) & 0x7fffffff
            r = (state >> 9) % 16
            if r < 4: d = -1
            elif r >= 12: d = 1
            else: d = 0
            if not d:
                continue
            for yy in (by, by+1):
                base = yy * stride + bx * 3
                for xx in range(2):
                    i = base + xx * 3
                    rgb[i] = min(255, max(0, rgb[i] + d))
                    rgb[i+1] = min(255, max(0, rgb[i+1] + d))
                    rgb[i+2] = min(255, max(0, rgb[i+2] + d))

def main():
    outdir = os.environ.get('MAKEFUN_OUTPUT_DIR', '/tmp')
    rgb = bytearray(downscale())
    add_grain(rgb)
    data = png_bytes(bytes(rgb))
    path = os.path.join(outdir, 'entry.png')
    with open(path, 'wb') as f:
        f.write(data)
    print('wrote %s %d bytes' % (path, len(data)))

if __name__ == '__main__':
    main()
