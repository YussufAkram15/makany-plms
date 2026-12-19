"""Draws the Makany logo (teal pin with a P, charcoal wordmark, Arabic name) into bonus/gui/assets/.  Run: .venv/bin/python bonus/build/make_logo.py"""
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "gui", "assets")
os.makedirs(OUT, exist_ok=True)
TEAL, TEAL_DARK, CHARCOAL, WHITE = (15, 163, 163), (11, 124, 124), (31, 41, 51), (255, 255, 255)
BOLD = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
SEMI = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
REG = "/usr/share/fonts/opentype/inter/Inter-Regular.otf"
AR = "/usr/share/fonts/truetype/noto/NotoSansArabicUI-Regular.ttf"
S = 4                                                       # supersampling


def pin(size):
    """The mark: a map pin (parking spot), a white disc and a charcoal P."""
    w = h = size * S
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx, cy, r = w / 2, h * 0.42, w * 0.36
    d.polygon([(cx - r * 0.80, cy + r * 0.62), (cx + r * 0.80, cy + r * 0.62), (cx, h * 0.97)], fill=TEAL)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=TEAL)
    r2 = r * 0.66
    d.ellipse([cx - r2, cy - r2, cx + r2, cy + r2], fill=WHITE)
    f = ImageFont.truetype(BOLD, int(r * 1.15))
    bb = d.textbbox((0, 0), "P", font=f)
    d.text((cx - (bb[0] + bb[2]) / 2, cy - (bb[1] + bb[3]) / 2), "P", font=f, fill=CHARCOAL)
    return im.resize((size, size), Image.LANCZOS)


def wordmark(text_color, sub_color, height=120, tagline=True, arabic=True):
    mark = pin(height)
    f1 = ImageFont.truetype(BOLD, int(height * 0.52 * S))
    f2 = ImageFont.truetype(REG, int(height * 0.16 * S))
    fa = ImageFont.truetype(AR, int(height * 0.26 * S), layout_engine=ImageFont.Layout.RAQM)
    tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    w1 = tmp.textlength("Makany", font=f1)
    w2 = tmp.textlength("SMART PARKING, EVERYWHERE", font=f2) if tagline else 0
    wa = tmp.textlength("مكاني", font=fa, features=["-kern"]) if arabic else 0
    textw = int(max(w1 + (wa + 18 * S if arabic else 0), w2) / S) + 8
    W, H = height + 6 + textw, height
    im = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x0 = (height + 6) * S
    d.text((x0, int(H * 0.06 * S)), "Makany", font=f1, fill=text_color)
    if arabic:
        d.text((x0 + w1 + 18 * S, int(H * 0.20 * S)), "مكاني", font=fa, fill=TEAL, features=["-kern"])
    if tagline:
        d.text((x0 + 2 * S, int(H * 0.72 * S)), "SMART PARKING, EVERYWHERE", font=f2, fill=sub_color)
    im = im.resize((W, H), Image.LANCZOS)
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    out.alpha_composite(mark, (0, 0))
    out.alpha_composite(im)
    return out


wordmark(CHARCOAL, (95, 108, 120)).save(os.path.join(OUT, "logo_light.png"))              # for light backgrounds
wordmark(WHITE, (170, 190, 195)).save(os.path.join(OUT, "logo_dark.png"))                 # for the charcoal header
wordmark(WHITE, (170, 190, 195), height=200).save(os.path.join(OUT, "logo_large_dark.png"))
pin(256).save(os.path.join(OUT, "mark.png"))
pin(64).save(os.path.join(OUT, "icon.png"))
print("logo files:", sorted(os.listdir(OUT)))
