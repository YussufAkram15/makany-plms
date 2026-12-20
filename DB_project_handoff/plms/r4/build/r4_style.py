# -*- coding: utf-8 -*-
"""Typesetting helpers for the R4 document: relational algebra formulas drawn as images (real subscripts, one math font, coloured operators),
SQL syntax colours, and a tidy-up of the SQL Developer screenshots (blank space cut out).  Used by build_r4.py.  Only Pillow is needed."""
import hashlib, os, re
from PIL import Image, ImageDraw, ImageFont, ImageOps

DPI = 300
PX = DPI / 72.0                       # pixels per point
FD = "/usr/share/fonts/truetype/dejavu/"
F_REG, F_BOLD = FD + "DejaVuSans.ttf", FD + "DejaVuSans-Bold.ttf"
F_MATH = "/usr/share/fonts/truetype/noto/NotoSansMath-Regular.ttf"      # only for the left outer join sign, which DejaVu does not have
NAVY, INK, BAND, ACCENT, GREY = (31, 58, 95), (30, 30, 30), (243, 246, 250), (31, 58, 95), (110, 118, 128)
OPS = set("σπρℱ⋈⟕∪∩÷×←")                # drawn larger, in navy
_fonts = {}


def font(path, pt):
    k = (path, round(pt * PX))
    if k not in _fonts:
        _fonts[k] = ImageFont.truetype(path, round(pt * PX))
    return _fonts[k]


def face(ch, pt, bold=False):
    if ch == "⟕":
        if os.path.exists(F_MATH):
            return font(F_MATH, pt)
        return font(F_REG, pt)
    return font(F_BOLD if bold else F_REG, pt)


def parse(text):
    """Split a formula into items (kind, text): 't' main text, 's' subscript, 'l' left subscript (the grouping columns before the script F)."""
    items, pos = [], 0
    for m in re.finditer(r"_\{([^{}]*)\}", text):
        if m.start() > pos:
            items.append(["t", text[pos:m.start()]])
        items.append(["s", m.group(1)])
        pos = m.end()
    if pos < len(text):
        items.append(["t", text[pos:]])
    for i, it in enumerate(items):                       # a subscript that stands right before the script F is the left one
        if it[0] == "s" and i + 1 < len(items) and items[i + 1][0] == "t" and items[i + 1][1].startswith("ℱ"):
            it[0] = "l"
    return items


def words(items):
    """Group the items into words that may be wrapped between: a break is allowed at a space in main text only."""
    out, cur = [], []
    for kind, txt in items:
        if kind != "t":                                   # a long subscript may break at its spaces: the rest goes on as continuation words (kind S)
            parts = txt.split(" ")
            cur.append((kind, parts[0]))
            for part in parts[1:]:
                out.append(cur)
                cur = [("S", part)]
            continue
        parts = re.split(r"( )", txt.replace("*", "∗"))
        for p in parts:
            if p == " ":
                if cur:
                    out.append(cur)
                cur = []
            elif p:
                cur.append(("t", p))
    if cur:
        out.append(cur)
    return out


def width_item(kind, txt, pt):
    sz = pt * (0.72 if kind in "slS" else 1.0)
    w = 0
    for ch in txt:
        w += face(ch, sz * (1.12 if ch in OPS and kind == "t" else 1.0)).getlength(ch)
    return w


def width_word(wd, pt):
    return sum(width_item(k, t, pt) for k, t in wd) + 2 * sum(1 for k, _ in wd if k in "slS")


def draw_word(d, x, base, wd, pt):
    for kind, txt in wd:
        sub = kind in "slS"
        sz = pt * (0.72 if sub else 1.0)
        y = base + (0.26 * pt * PX if sub else 0)
        if sub:
            x += 1
        for ch in txt:
            big = ch in OPS and kind == "t"
            f = face(ch, sz * (1.12 if big else 1.0))
            d.text((x, y), ch, font=f, fill=NAVY if big else (GREY if sub else INK), anchor="ls")
            x += f.getlength(ch)
        if sub:
            x += 1
    return x


def formula_image(text, path, number=None, width_mm=180, pt=10.5, band=True):
    """Draw one formula (or a short symbol string) to a PNG.  band=True: a full-width tinted block with the step number; band=False: tight image."""
    ws = words(parse(text))
    space = font(F_REG, pt).getlength(" ")
    pad_x, pad_y = (16, 13) if band else (2, 2)
    badge = 0
    if number is not None:
        badge = round(pt * PX * 1.7)
    W = round(width_mm / 25.4 * DPI) if band else None
    left = pad_x + (badge + 18 if number is not None else 0)
    avail = (W - pad_x - left) if band else 10 ** 9
    lines, cur, cw = [], [], 0
    def gap_of(wd):
        return space * 0.72 if wd[0][0] == "S" else space
    for wd in ws:
        w = width_word(wd, pt)
        if cur and cw + gap_of(wd) + w > avail:
            lines.append(cur)
            cur, cw = [], 0
        cur.append(wd)
        cw += (gap_of(wd) if len(cur) > 1 else 0) + w
    if cur:
        lines.append(cur)
    ascent = round(pt * PX * 1.0)
    lh = round(pt * PX * 1.55)
    sub_room = round(pt * PX * 0.38)
    H = pad_y * 2 + lh * (len(lines) - 1) + ascent + sub_room
    if band:
        H = max(H, badge + pad_y * 2 if number is not None else 0)
    if not band:
        W = max(sum(width_word(w, pt) + (gap_of(w) if i else 0) for i, w in enumerate(lines[0])) + 2 * pad_x, 4)
    im = Image.new("RGB", (round(W), round(H)), "white")
    d = ImageDraw.Draw(im)
    if band:
        d.rounded_rectangle([0, 0, W - 1, H - 1], radius=12, fill=BAND)
        d.rounded_rectangle([0, 0, 9, H - 1], radius=4, fill=ACCENT)
    y0 = pad_y + ascent
    if number is not None:
        cy = H // 2 if len(lines) == 1 else pad_y + badge // 2
        cx = pad_x + 14 + badge // 2
        d.ellipse([cx - badge // 2, cy - badge // 2, cx + badge // 2, cy + badge // 2], fill=ACCENT)
        fb = font(F_BOLD, pt * 0.95)
        d.text((cx, cy), str(number), font=fb, fill="white", anchor="mm")
        left += 14
    for i, ln in enumerate(lines):
        x = left + (0 if i == 0 else round(pt * PX * 2.2))
        base = y0 + i * lh
        for j, wd in enumerate(ln):
            if j:
                x += gap_of(wd)
            x = draw_word(d, x, base, wd, pt)
    im.save(path, dpi=(DPI, DPI))
    return im.size


_cache_dir = None


def formula_png(cache_dir, text, number=None, band=True, pt=10.5, width_mm=180):
    os.makedirs(cache_dir, exist_ok=True)
    h = hashlib.md5(f"{text}|{number}|{band}|{pt}|{width_mm}|v4".encode()).hexdigest()[:16]
    p = os.path.join(cache_dir, f"f_{h}.png")
    if not os.path.exists(p):
        formula_image(text, p, number, width_mm, pt, band)
    return p


# ---------------------------------------------------------------- SQL colours
KEYWORDS = set("""SELECT FROM WHERE GROUP BY HAVING ORDER JOIN LEFT RIGHT INNER OUTER FULL CROSS ON AS AND OR NOT IN EXISTS IS NULL LIKE BETWEEN UNION ALL INTERSECT MINUS WITH CASE WHEN THEN
ELSE END DISTINCT DESC ASC CONNECT LEVEL OVER PARTITION FETCH FIRST ROWS ONLY""".split())
FUNCS = set("COUNT SUM AVG MAX MIN ROUND NVL TRUNC TO_CHAR TO_NUMBER TO_DATE CAST SYSDATE ABS UPPER LOWER SUBSTR LENGTH ADD_MONTHS MONTHS_BETWEEN COALESCE".split())
TOKEN = re.compile(r"(--[^\n]*)|('(?:[^']|'')*')|(\b\d+(?:\.\d+)?\b)|([A-Za-z_][A-Za-z_0-9]*)")


def sql_tokens(line):
    """Yield (text, kind) with kind in comment, string, number, keyword, func, plain."""
    pos = 0
    for m in TOKEN.finditer(line):
        if m.start() > pos:
            yield line[pos:m.start()], "plain"
        t = m.group(0)
        if m.group(1):
            k = "comment"
        elif m.group(2):
            k = "string"
        elif m.group(3):
            k = "number"
        else:
            u = t.upper()
            k = "keyword" if u in KEYWORDS else ("func" if u in FUNCS else "plain")
        yield t, k
        pos = m.end()
    if pos < len(line):
        yield line[pos:], "plain"


# ---------------------------------------------------------------- screenshots
def tidy_shot(src, dst):
    """Cut the empty part of the SQL Developer editor (below the last line of SQL) and the empty part of the result grid (below the last row).
    The layout of the retake recipe is fixed (1373 x 847): the splitter arrows of the editor stand at the left edge, the result grid starts under them."""
    im = Image.open(src).convert("RGB")
    W, H = im.size
    g = im.convert("L")

    def row_has(y, x0, x1, thr, skip=()):
        strip = g.crop((x0, y, x1, y + 1))
        px = list(strip.getdata())
        for i, v in enumerate(px):
            if v < thr and not any(a <= x0 + i <= b for a, b in skip):
                return True
        return False

    split = None
    for y in range(150, H - 20):                       # the splitter arrows (dark pixels at the very left)
        if row_has(y, 2, 22, 110):
            split = y
            break
    if split is None:
        im.save(dst)
        return dst
    last_text = 30
    for y in range(26, split - 6):
        if row_has(y, 44, 1340, 175, skip=[(596, 612)]):
            last_text = y
    keep = min(split - 6, last_text + 16)
    last_row = split + 40
    for y in range(split + 40, H):
        if row_has(y, 0, 1350, 215):
            last_row = y
    bottom = min(H, last_row + 12)
    top = im.crop((0, 0, W, keep))
    low = im.crop((0, split - 6, W, bottom))
    out = Image.new("RGB", (W, top.height + low.height), "white")
    out.paste(top, (0, 0))
    out.paste(low, (0, top.height))
    ImageOps.expand(out, border=2, fill=(200, 205, 212)).save(dst)
    return dst
