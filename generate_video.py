#!/usr/bin/env python3
"""Astral Age Sprint — procedural 80s New Age space-magic fantasy pilot.

Renders a 60s vertical (720x1280, 24fps) MP4 with H.264 video and an
original synthesized synth-pad soundtrack. Every visual and every sound is
generated procedurally here by this program: no borrowed footage, art or
music. The hooded traveller appears in the opening shot and returns in the
closing shot.

Usage: python3 generate_video.py  -> writes video.mp4 next to this file.
"""
import math, os, random, subprocess, sys, wave
from functools import lru_cache
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 720, 1280
FPS = 24
DUR = 60
NFRAMES = FPS * DUR
HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- palettes
INK      = (10, 6, 32)      # deep indigo night
VIOLET   = (88, 40, 160)
MAGENTA  = (255, 64, 180)
PINK     = (255, 120, 210)
CYAN     = (80, 220, 255)
TEAL     = (40, 180, 200)
GOLD     = (255, 200, 90)
CREAM    = (255, 240, 210)
CHROME_A = (235, 240, 255)
CHROME_B = (120, 130, 170)

def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))

def add_glow(base, layer, blur=18):
    """Composite a transparent RGBA layer with a soft bloom onto base."""
    glow = layer.filter(ImageFilter.GaussianBlur(blur))
    base.alpha_composite(glow)
    base.alpha_composite(layer)
    return base

# ---------------------------------------------------------------- nebula sky
@lru_cache(maxsize=16)
def nebula_bg(seed, blobs, base_top, base_bot):
    """Airbrushed nebula sky: low-res gaussian blobs, upscaled + blurred."""
    rng = np.random.default_rng(seed)
    sw, sh = 144, 256
    yy, xx = np.mgrid[0:sh, 0:sw].astype(np.float32)
    top = np.array(base_top, dtype=np.float32)
    bot = np.array(base_bot, dtype=np.float32)
    t = (yy / sh)[:, :, None]
    img = top[None, None, :] * (1 - t) + bot[None, None, :] * t
    palette = [MAGENTA, CYAN, VIOLET, GOLD, PINK, TEAL]
    for _ in range(blobs):
        cx, cy = rng.uniform(0, sw), rng.uniform(0, sh)
        sx, sy = rng.uniform(18, 60), rng.uniform(12, 42)
        col = np.array(palette[rng.integers(len(palette))], dtype=np.float32)
        amp = rng.uniform(0.2, 0.55)
        g = np.exp(-(((xx - cx) / sx) ** 2 + ((yy - cy) / sy) ** 2))
        img += g[:, :, None] * col[None, None, :] * amp
    # soft rolloff so overlapping blobs never blow out to white
    img = 205.0 * np.tanh(np.clip(img, 0, 255) / 205.0)
    img = np.clip(img, 0, 255).astype(np.uint8)
    im = Image.fromarray(img, "RGB").resize((W, H), Image.BICUBIC)
    im = im.filter(ImageFilter.GaussianBlur(2))
    return im.convert("RGBA")

def star_layer(seed, n=260, ymax=1280):
    """Transparent layer of twinkling stars (drawn per-frame with alpha)."""
    rng = random.Random(seed)
    stars = []
    for _ in range(n):
        x = rng.uniform(0, W)
        y = rng.uniform(0, ymax)
        r = rng.choice([1, 1, 1, 2, 2, 3])
        ph = rng.uniform(0, 6.28)
        sp = rng.uniform(0.4, 1.6)
        col = rng.choice([CREAM, CYAN, PINK, (255, 255, 255)])
        stars.append((x, y, r, ph, sp, col))
    return stars

def draw_stars(img, stars, t, base_alpha=1.0):
    d = ImageDraw.Draw(img, "RGBA")
    for x, y, r, ph, sp, col in stars:
        a = int(255 * base_alpha * (0.35 + 0.65 * abs(math.sin(t * sp + ph))))
        if a < 12:
            continue
        d.ellipse([x - r, y - r, x + r, y + r], fill=col + (a,))
        if r >= 3:
            d.line([x - r * 3, y, x + r * 3, y], fill=col + (a // 2,), width=1)
            d.line([x, y - r * 3, x, y + r * 3], fill=col + (a // 2,), width=1)

# ---------------------------------------------------------------- chrome
def chrome_poly(base, pts, light_from_top=True):
    """Fill a polygon with a vertical metallic gradient (chrome)."""
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).polygon(pts, fill=255)
    grad = np.zeros((H, W, 3), dtype=np.uint8)
    # smooth chrome: soft sinusoidal light/dark bands down the height
    yy = np.linspace(0, 1, H)
    v = 0.5 + 0.5 * np.sin(2 * np.pi * 2.5 * yy + 0.6)
    v = 0.25 + 0.75 * v  # keep it in a bright metallic range
    gray = (95 + 140 * v).astype(np.uint8)[:, None]
    grad[:, :, 0] = (gray * 0.96).astype(np.uint8)
    grad[:, :, 1] = (gray * 0.99).astype(np.uint8)
    grad[:, :, 2] = np.clip(gray * 1.08, 0, 255).astype(np.uint8)
    gimg = Image.fromarray(grad, "RGB").convert("RGBA")
    base.paste(gimg, (0, 0), mask)
    d = ImageDraw.Draw(base, "RGBA")
    d.line(pts + [pts[0]], fill=(255, 255, 255, 160), width=2)
    return base

# ---------------------------------------------------------------- sigil
def sigil_layer(cx, cy, r, color=CYAN, rot=0.0):
    """Glowing magic circle: concentric rings, triangle, ticks, dots."""
    s = int(r * 2.6)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    lw = max(2, int(r / 28))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=color + (230,), width=lw)
    d.ellipse([cx - r * 0.82, cy - r * 0.82, cx + r * 0.82, cy + r * 0.82],
              outline=color + (170,), width=lw)
    d.ellipse([cx - r * 0.3, cy - r * 0.3, cx + r * 0.3, cy + r * 0.3],
              outline=color + (200,), width=lw)
    for k in range(3):  # triangle
        a1 = rot + k * 2 * math.pi / 3
        a2 = rot + (k + 1) * 2 * math.pi / 3
        d.line([cx + r * 0.82 * math.cos(a1), cy + r * 0.82 * math.sin(a1),
                cx + r * 0.82 * math.cos(a2), cy + r * 0.82 * math.sin(a2)],
               fill=color + (220,), width=lw)
    for k in range(24):  # ticks
        a = rot * 0.5 + k * math.pi / 12
        r1, r2 = r * 0.86, r * 0.98
        d.line([cx + r1 * math.cos(a), cy + r1 * math.sin(a),
                cx + r2 * math.cos(a), cy + r2 * math.sin(a)],
               fill=color + (200,), width=lw)
    for k in range(8):  # rune dots
        a = rot + k * math.pi / 4
        rr = r * 0.55
        x, y = cx + rr * math.cos(a), cy + rr * math.sin(a)
        d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=GOLD + (230,))
    return lay

# ---------------------------------------------------------------- traveller
def draw_traveller(d, cx, feet_y, scale, cloak=(38, 20, 78), rim=CYAN,
                   glow_color=CYAN, staff=True):
    """Original hooded traveller: cloak, hood, shadowed face, glowing eyes."""
    s = scale
    shoulder_y = feet_y - 300 * s
    head_cy = shoulder_y - 62 * s
    # cloak (flared, slight billow)
    pts = [(cx - 52 * s, shoulder_y),
           (cx + 52 * s, shoulder_y),
           (cx + 118 * s, feet_y),
           (cx + 40 * s, feet_y - 6 * s),
           (cx - 40 * s, feet_y - 6 * s),
           (cx - 118 * s, feet_y)]
    d.polygon(pts, fill=cloak + (255,))
    # rim light on the cloak edge facing the light
    d.line([(cx + 52 * s, shoulder_y), (cx + 118 * s, feet_y)],
           fill=rim + (220,), width=max(2, int(4 * s)))
    d.line([(cx - 52 * s, shoulder_y), (cx - 118 * s, feet_y)],
           fill=rim + (110,), width=max(2, int(3 * s)))
    # hood
    d.ellipse([cx - 58 * s, head_cy - 58 * s, cx + 58 * s, head_cy + 52 * s],
              fill=cloak + (255,))
    d.ellipse([cx - 40 * s, head_cy - 40 * s, cx + 40 * s, head_cy + 34 * s],
              fill=(8, 4, 22, 255))  # shadowed face
    # glowing eyes
    ey = head_cy - 4 * s
    for ex in (-16 * s, 16 * s):
        d.ellipse([cx + ex - 5 * s, ey - 4 * s, cx + ex + 5 * s, ey + 4 * s],
                  fill=glow_color + (255,))
    # sigil mark on the hood
    d.ellipse([cx - 6 * s, head_cy - 52 * s, cx + 6 * s, head_cy - 40 * s],
              fill=GOLD + (230,))
    # staff with glowing orb
    if staff:
        sx = cx + 118 * s
        d.line([sx, shoulder_y + 10 * s, sx + 14 * s, feet_y - 10 * s],
               fill=(90, 70, 130, 255), width=max(3, int(6 * s)))
        ox, oy = sx + 14 * s, shoulder_y - 6 * s
        d.ellipse([ox - 16 * s, oy - 16 * s, ox + 16 * s, oy + 16 * s],
                  fill=glow_color + (255,))
        d.ellipse([ox - 8 * s, oy - 8 * s, ox + 8 * s, oy + 8 * s],
                  fill=(255, 255, 255, 255))

def draw_crystal(d, cx, base_y, h, wdt, c1, c2):
    pts = [(cx - wdt / 2, base_y), (cx - wdt * 0.28, base_y - h * 0.72),
           (cx, base_y - h), (cx + wdt * 0.28, base_y - h * 0.72),
           (cx + wdt / 2, base_y)]
    d.polygon(pts, fill=c1 + (255,))
    d.polygon([(cx - wdt * 0.28, base_y - h * 0.72), (cx, base_y - h),
               (cx + wdt * 0.28, base_y - h * 0.72), (cx, base_y - h * 0.25)],
              fill=c2 + (255,))
    d.line(pts + [pts[0]], fill=(255, 255, 255, 150), width=2)

def title_text(img, text, cy, size=64, color=GOLD):
    d = ImageDraw.Draw(img, "RGBA")
    # simple bold letterforms: draw text with a built-in font scaled via mask
    from PIL import ImageFont
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", size)
    except OSError:
        font = ImageFont.load_default()
    bbox = d.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    x = (W - tw) // 2
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.text((x, cy - th // 2), text, font=font, fill=color + (255,))
    add_glow(img, glow, blur=10)
    d.text((x, cy - th // 2), text, font=font, fill=(255, 250, 235, 255))
    # tracking line under title
    d.line([W // 2 - 130, cy + th // 2 + 18, W // 2 + 130, cy + th // 2 + 18],
           fill=color + (200,), width=2)

# ---------------------------------------------------------------- shots
# Each shot returns a frame for local time t in [0,1) and global time gt (s).
SHOTS = []

def shot0(t, gt):
    """OPENING: traveller silhouetted before a huge chrome sun over a nebula sea."""
    bg = nebula_bg(11, 34, (26, 8, 60), (90, 20, 90))
    img = bg.copy()
    d = ImageDraw.Draw(img, "RGBA")
    # horizon glow band
    hy = 880
    band = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(band)
    bd.rectangle([0, hy - 40, W, hy + 90], fill=(255, 90, 160, 90))
    add_glow(img, band, blur=30)
    # giant chrome sun / ring
    sx, sy, sr = W // 2, 700, 300
    sun = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sun)
    sd.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=(255, 170, 90, 255))
    sd.ellipse([sx - sr * 0.82, sy - sr * 0.82, sx + sr * 0.82, sy + sr * 0.82],
               fill=(255, 215, 140, 255))
    sd.ellipse([sx - sr - 26, sy - sr - 26, sx + sr + 26, sy + sr + 26],
               outline=GOLD + (220,), width=5)
    add_glow(img, sun, blur=26)
    # sigil ring around the sun
    add_glow(img, sigil_layer(sx, sy, sr + 60, color=PINK, rot=gt * 0.05), blur=14)
    # foreground ridge
    d.polygon([(0, 1080), (180, 1000), (420, 1060), (720, 990), (720, 1280), (0, 1280)],
              fill=(16, 8, 40, 255))
    draw_stars(img, STARS0, gt)
    # traveller large, backlit, centre
    draw_traveller(d, W // 2, 1230, 1.15, cloak=(30, 14, 66), rim=GOLD,
                   glow_color=CYAN)
    return img

def shot1(t, gt):
    """Chrome monolith corridor: traveller walks between tall chrome pillars."""
    bg = nebula_bg(23, 26, (14, 6, 44), (60, 16, 80))
    img = bg.copy()
    d = ImageDraw.Draw(img, "RGBA")
    # floor glow
    fl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(fl).polygon([(0, 1280), (300, 760), (420, 760), (720, 1280)],
                               fill=(120, 40, 160, 55))
    add_glow(img, fl, blur=24)
    # pillars receding to a vanishing point (tapered trapezoids)
    for i, (xb, xt, top) in enumerate([(30, 70, 300), (160, 195, 420),
                                       (525, 560, 420), (650, 690, 300)]):
        w_bot, w_top = 120, 80
        chrome_poly(img, [(xb, 1280), (xt, top), (xt + w_top, top), (xb + w_bot, 1280)])
        d.line([(xt, top), (xb, 1280)], fill=CYAN + (140,), width=3)
    # far glowing portal (circle)
    portal = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pd = ImageDraw.Draw(portal)
    pd.ellipse([290, 580, 430, 720], fill=(140, 240, 255, 220))
    pd.ellipse([312, 602, 408, 698], fill=(255, 255, 255, 230))
    add_glow(img, portal, blur=18)
    draw_stars(img, STARS1, gt)
    # traveller mid-distance, walking toward the portal
    bob = math.sin(gt * 4) * 3
    draw_traveller(d, W // 2 + 30 * math.sin(gt * 0.6), 1150 + bob, 0.72,
                   cloak=(34, 18, 72), rim=CYAN, glow_color=MAGENTA)
    return img

def shot2(t, gt):
    """Crystal grove: giant glowing crystals, traveller reaching out."""
    bg = nebula_bg(37, 30, (10, 10, 50), (40, 60, 90))
    img = bg.copy()
    d = ImageDraw.Draw(img, "RGBA")
    # ground
    d.polygon([(0, 1120), (720, 1080), (720, 1280), (0, 1280)], fill=(12, 10, 44, 255))
    # crystals with glow
    crys = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cd = ImageDraw.Draw(crys)
    draw_crystal(cd, 150, 1120, 620, 210, (90, 220, 255), (200, 245, 255))
    draw_crystal(cd, 560, 1110, 760, 260, (255, 110, 220), (255, 200, 240))
    draw_crystal(cd, 330, 1130, 380, 130, (120, 255, 210), (210, 255, 235))
    draw_crystal(cd, 660, 1120, 300, 110, (255, 200, 90), (255, 235, 180))
    add_glow(img, crys, blur=16)
    # floating sigils
    add_glow(img, sigil_layer(200, 420, 90, color=CYAN, rot=gt * 0.15), blur=10)
    add_glow(img, sigil_layer(520, 330, 70, color=PINK, rot=-gt * 0.12), blur=10)
    draw_stars(img, STARS2, gt)
    draw_traveller(d, 360, 1210, 0.85, cloak=(30, 16, 70), rim=TEAL,
                   glow_color=CYAN)
    return img

def shot3(t, gt):
    """Spell casting: traveller raises arms, great sigil mandala, star spiral."""
    bg = nebula_bg(51, 40, (30, 8, 70), (110, 20, 110))
    img = bg.copy()
    d = ImageDraw.Draw(img, "RGBA")
    # spiral of light motes, tight around the mandala
    spiral = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(spiral)
    for k in range(45):
        a = k * 0.42 + gt * 0.7
        r = 30 + k * 4.2
        x = W // 2 + r * math.cos(a)
        y = 560 + r * 0.62 * math.sin(a)
        rr = 1 + (k % 3)
        sd.ellipse([x - rr, y - rr, x + rr, y + rr], fill=GOLD + (200,))
    add_glow(img, spiral, blur=8)
    # great mandala above the traveller
    add_glow(img, sigil_layer(W // 2, 470, 240, color=CYAN, rot=gt * 0.25), blur=16)
    add_glow(img, sigil_layer(W // 2, 470, 150, color=MAGENTA, rot=-gt * 0.35), blur=12)
    # energy column
    col = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(col).polygon([(W // 2 - 40, 470), (W // 2 + 40, 470),
                                 (W // 2 + 90, 1180), (W // 2 - 90, 1180)],
                                fill=(140, 230, 255, 70))
    add_glow(img, col, blur=20)
    draw_stars(img, STARS3, gt)
    # traveller, arms implied by raised staff, centre
    draw_traveller(d, W // 2, 1230, 1.0, cloak=(40, 18, 84), rim=MAGENTA,
                   glow_color=CYAN)
    return img

def shot4(t, gt):
    """Nebula vista: traveller tiny on a chrome ridge, floating pyramid, ringed planet."""
    bg = nebula_bg(67, 46, (20, 8, 66), (120, 30, 80))
    img = bg.copy()
    d = ImageDraw.Draw(img, "RGBA")
    # ringed planet
    pl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pd = ImageDraw.Draw(pl)
    pd.ellipse([520, 180, 700, 360], fill=(255, 150, 110, 230))
    pd.ellipse([560, 220, 660, 320], fill=(255, 210, 170, 230))
    pd.ellipse([480, 250, 740, 300], outline=GOLD + (220,), width=6)
    add_glow(img, pl, blur=14)
    # floating chrome pyramid, ringed by a gold sigil behind it
    add_glow(img, sigil_layer(W // 2, 560, 170, color=GOLD, rot=gt * 0.08), blur=12)
    chrome_poly(img, [(W // 2 - 170, 640), (W // 2, 380), (W // 2 + 170, 640)])
    d.polygon([(W // 2, 380), (W // 2 + 170, 640), (W // 2 - 170, 640)],
              outline=(255, 255, 255, 120))
    # ridge
    d.polygon([(0, 1080), (240, 980), (480, 1040), (720, 960), (720, 1280), (0, 1280)],
              fill=(18, 10, 46, 255))
    draw_stars(img, STARS4, gt)
    draw_traveller(d, 200, 1120, 0.55, cloak=(32, 16, 68), rim=GOLD,
                   glow_color=CYAN, staff=False)
    return img

def shot5(t, gt):
    """Light bridge over a starfield sea, aurora ribbons overhead."""
    bg = nebula_bg(83, 36, (8, 14, 60), (50, 20, 100))
    img = bg.copy()
    d = ImageDraw.Draw(img, "RGBA")
    # aurora ribbons
    for k, (col, off, amp) in enumerate([(TEAL, 0, 60), (MAGENTA, 40, 80), (CYAN, 90, 50)]):
        rib = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        rd = ImageDraw.Draw(rib)
        pts = []
        for x in range(0, W + 40, 40):
            y = 260 + off + amp * math.sin(x / 130 + gt * 0.5 + k)
            pts.append((x, y))
        rd.line(pts, fill=col + (150,), width=14)
        add_glow(img, rib, blur=22)
    # starfield sea (lower half, dense)
    draw_stars(img, STARS5, gt)
    # glowing bridge
    br = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(br)
    bd.polygon([(140, 1280), (320, 700), (400, 700), (580, 1280)],
               fill=(120, 220, 255, 85))
    for y in range(720, 1280, 72):
        f = (y - 700) / 580
        x0 = 320 - 180 * f
        x1 = 400 + 180 * f
        bd.line([(x0, y), (x1, y)], fill=(255, 255, 255, 130), width=2)
    add_glow(img, br, blur=14)
    # traveller crossing, mid-bridge
    draw_traveller(d, 360 + 20 * math.sin(gt * 0.4), 1080, 0.8,
                   cloak=(36, 18, 76), rim=CYAN, glow_color=PINK)
    return img

def shot6(t, gt):
    """Close-up: the traveller's hooded face, glowing eyes, swirling stars."""
    bg = nebula_bg(97, 44, (34, 10, 74), (100, 24, 96))
    img = bg.copy()
    d = ImageDraw.Draw(img, "RGBA")
    # halo rings behind the head
    add_glow(img, sigil_layer(W // 2, 560, 330, color=VIOLET, rot=gt * 0.06), blur=18)
    add_glow(img, sigil_layer(W // 2, 560, 240, color=CYAN, rot=-gt * 0.1), blur=12)
    # swirling star ring
    sw = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sw)
    for k in range(60):
        a = k * math.pi / 30 + gt * 0.35
        r = 300 + 40 * math.sin(k * 0.7 + gt)
        x = W // 2 + r * math.cos(a)
        y = 560 + r * 0.8 * math.sin(a)
        sd.ellipse([x - 3, y - 3, x + 3, y + 3], fill=CREAM + (230,))
    add_glow(img, sw, blur=6)
    draw_stars(img, STARS6, gt, base_alpha=0.7)
    # big close-up traveller (no staff: it would fall off-frame at this scale)
    draw_traveller(d, W // 2, 1300, 2.1, cloak=(34, 16, 72), rim=PINK,
                   glow_color=CYAN, staff=False)
    return img

def shot7(t, gt):
    """FINALE: traveller on the peak, arms raised, great mandala — and the title."""
    bg = nebula_bg(113, 40, (28, 8, 64), (110, 26, 90))
    img = bg.copy()
    d = ImageDraw.Draw(img, "RGBA")
    # great mandala in the sky
    add_glow(img, sigil_layer(W // 2, 430, 280, color=GOLD, rot=gt * 0.12), blur=16)
    add_glow(img, sigil_layer(W // 2, 430, 180, color=CYAN, rot=-gt * 0.2), blur=12)
    # mountain peak (broad, so the traveller stands on it, not on a spike)
    d.polygon([(0, 1280), (120, 1120), (360, 940), (600, 1120), (720, 1060),
               (720, 1280), (0, 1280)], fill=(16, 8, 42, 255))
    draw_stars(img, STARS7, gt)
    # traveller on the peak, remembered from the opening
    draw_traveller(d, 360, 1010, 0.95, cloak=(30, 14, 66), rim=GOLD,
                   glow_color=CYAN)
    # title card
    title_text(img, "ASTRAL AGE", 1150, size=72, color=GOLD)
    return img

SHOTS = [shot0, shot1, shot2, shot3, shot4, shot5, shot6, shot7]
STARS0 = star_layer(101)
STARS1 = star_layer(102)
STARS2 = star_layer(103)
STARS3 = star_layer(104)
STARS4 = star_layer(105)
STARS5 = star_layer(106, n=420)
STARS6 = star_layer(107)
STARS7 = star_layer(108)

# ---------------------------------------------------------------- audio
def synth_audio(path):
    """Original ambient synth pad: slow chord pads + soft pentatonic arpeggio."""
    sr = 44100
    n = sr * DUR
    t = np.arange(n) / sr
    # chord progression (Hz): Cmaj9 - Am9 - Fmaj9 - Gadd9, 15 s each
    chords = [
        [130.81, 164.81, 196.00, 246.94, 293.66],   # Cmaj9
        [110.00, 130.81, 164.81, 196.00, 246.94],   # Am9
        [87.31, 110.00, 130.81, 164.81, 196.00],    # Fmaj9
        [98.00, 123.47, 146.83, 185.00, 220.00],    # Gadd9
    ]
    mix = np.zeros(n, dtype=np.float64)
    for ci, chord in enumerate(chords):
        start = int(ci * 15 * sr)
        end = min(n, int((ci + 1) * 15 * sr) + int(2 * sr))
        seg = np.arange(end - start) / sr
        # 4 s crossfade in/out
        env = np.ones(end - start)
        fade = int(4 * sr)
        env[:fade] = np.linspace(0, 1, fade)
        env[-fade:] = np.linspace(1, 0, fade)
        env *= 0.9 + 0.1 * np.sin(2 * np.pi * 0.07 * seg)  # slow breathing
        pad = np.zeros(end - start)
        for f in chord:
            for mult, amp in [(1, 1.0), (2, 0.35), (3, 0.14), (0.5, 0.5)]:
                det = 1.0 + 0.0015 * math.sin(f)
                pad += amp * np.sin(2 * np.pi * f * mult * det * seg)
        pad /= len(chord)
        mix[start:end] += pad * env * 0.30
    # gentle pentatonic arpeggio (A C D E G across octaves)
    penta = [220.00, 261.63, 293.66, 329.63, 392.00, 440.00, 523.25, 587.33]
    rng = random.Random(7)
    note_len = int(1.4 * sr)
    for i in range(int(DUR / 0.7)):
        f = penta[rng.randrange(len(penta))]
        s0 = int(i * 0.7 * sr)
        s1 = min(n, s0 + note_len)
        seg = np.arange(s1 - s0) / sr
        env = np.exp(-seg * 2.2) * np.minimum(1.0, seg * 40)
        tone = (np.sin(2 * np.pi * f * seg)
                + 0.3 * np.sin(2 * np.pi * f * 2 * seg))
        mix[s0:s1] += tone * env * 0.12
    # overall fade in/out
    mix *= np.minimum(1.0, t / 2.0) * np.minimum(1.0, (DUR - t) / 3.0)
    mix /= np.max(np.abs(mix)) * 1.15
    stereo = np.stack([mix, mix * 0.98], axis=1)
    pcm = (np.clip(stereo, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return path

# ---------------------------------------------------------------- render
def render():
    audio = os.path.join(HERE, "audio.wav")
    synth_audio(audio)
    print("audio written:", audio, flush=True)
    cmd = ["ffmpeg", "-y", "-v", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "pipe:0",
           "-i", audio,
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
           "-preset", "medium",
           "-c:a", "aac", "-b:a", "128k", "-shortest",
           os.path.join(HERE, "video.mp4")]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    shot_len = DUR / len(SHOTS)
    for fi in range(NFRAMES):
        gt = fi / FPS
        si = min(len(SHOTS) - 1, int(gt / shot_len))
        lt = (gt - si * shot_len) / shot_len
        # slow push-in zoom: crop slightly tighter as the shot plays
        frame = SHOTS[si](lt, gt)
        z = 1.0 + 0.05 * lt
        cw, ch = int(W / z), int(H / z)
        x0, y0 = (W - cw) // 2, (H - ch) // 2
        frame = frame.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.BICUBIC)
        proc.stdin.write(frame.convert("RGB").tobytes())
        if fi % 240 == 0:
            print(f"frame {fi}/{NFRAMES} ({gt:.1f}s)", flush=True)
    proc.stdin.close()
    proc.wait()
    if proc.returncode != 0:
        sys.exit(f"ffmpeg failed with code {proc.returncode}")
    print("video written:", os.path.join(HERE, "video.mp4"), flush=True)

if __name__ == "__main__":
    render()
