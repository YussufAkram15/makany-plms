"""Group map: an alternative page 1 for the PLMS ERD (R2).

Reads model.json and er_conceptual.json only (no hard-coded counts) and draws
one box per group with its entity types, and one line per pair of groups that
share at least one relationship. Writes ../Makany_ERD_group_map_A3.pdf.
Run:  .venv/bin/python r2/build/group_map.py
"""
import json, os, random, itertools, collections, math
from reportlab.lib.pagesizes import A3, landscape
from reportlab.pdfgen import canvas
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.lib.colors import HexColor, black, white

HERE = os.path.dirname(os.path.abspath(__file__))
R2 = os.path.dirname(HERE)
OUT = os.path.join(R2, "Makany_ERD_group_map_A3.pdf")

m = json.load(open(os.path.join(R2, "model.json")))
er = json.load(open(os.path.join(R2, "data", "er_conceptual.json")))
grp = {e["name"]: e["group"] for e in m["entities"]}
groups = sorted(set(grp[n] for n in er["entities"]))
code = {g: g[0] for g in groups}
members = {g: [n for n in er["entities"] if grp[n] == g] for g in groups}

# ---- relationships: inside one group, or across groups --------------------
deg = collections.Counter()
inside = collections.Counter()
pairs = collections.defaultdict(list)
cross_rels = 0
for r in er["relationships"]:
    ends = [e[0] for e in r["ends"]]
    for e in ends:
        deg[e] += 1
    gs = sorted({grp[e] for e in ends})
    if len(gs) == 1:
        inside[gs[0]] += 1
    else:
        cross_rels += 1
        for a, b in itertools.combinations(gs, 2):
            pairs[(a, b)].append(r["name"])
n_inside = sum(inside.values())
assert n_inside + cross_rels == len(er["relationships"])
hubs = {}
for g in groups:
    ranked = sorted(members[g], key=lambda n: (-deg[n], n))
    hubs[g] = set(ranked[:3])

# ---- placement on a rectangular ring (12 slots, 11 used) ------------------
# Straight lines between boxes run through the empty middle, never behind a box.
RX0, RX1 = 24, 810            # ring area (the right part holds the table)
TOP, BOT = 842 - 92, 30
BW = 166
cols = 4
gapx = (RX1 - RX0 - cols * BW) / (cols - 1)
BH_MAX = 150
mid_gap = TOP - BOT - 2 * BH_MAX
slot_xy = []
xs = [RX0 + c * (BW + gapx) for c in range(cols)]
y_top = TOP - BH_MAX
y_bot = BOT
span = y_top - y_bot - BH_MAX         # free vertical room between the two rows' lower/upper edges
y_r1 = y_top - span / 3
y_r2 = y_top - span * 2 / 3
slot_xy += [(xs[c], y_top) for c in range(cols)]
slot_xy += [(xs[3], y_r1), (xs[3], y_r2)]
slot_xy += [(xs[c], y_bot) for c in (3, 2, 1, 0)]
slot_xy += [(xs[0], y_r2), (xs[0], y_r1)]
assert len(slot_xy) == 12


def centre(i):
    x, y = slot_xy[i]
    return (x + BW / 2, y + BH_MAX / 2)


def crossings(assign):
    segs = []
    for (a, b), nm in pairs.items():
        segs.append((centre(assign[a]), centre(assign[b]), len(nm), (a, b)))
    tot = 0.0
    for i in range(len(segs)):
        for j in range(i + 1, len(segs)):
            p1, p2, w1, k1 = segs[i]
            p3, p4, w2, k2 = segs[j]
            if set(k1) & set(k2):
                continue
            if seg_cross(p1, p2, p3, p4):
                tot += 1
    for p1, p2, w1, k in segs:
        for g_, sl in assign.items():
            if g_ in k:
                continue
            bx, by = slot_xy[sl]
            if seg_hits_rect(p1, p2, bx - 4, by + 8, bx + BW + 4, by + BH_MAX - 8):
                tot += 4
    length = sum(math.dist(s[0], s[1]) * 0.002 for s in segs)
    return tot + length


def seg_hits_rect(p, q, x0, y0, x1, y1):
    # Liang-Barsky on the open middle part of the segment
    dx, dy = q[0] - p[0], q[1] - p[1]
    t0, t1 = 0.04, 0.96
    for pp, qq in ((-dx, p[0] - x0), (dx, x1 - p[0]), (-dy, p[1] - y0), (dy, y1 - p[1])):
        if pp == 0:
            if qq < 0:
                return False
        else:
            r = qq / pp
            if pp < 0:
                t0 = max(t0, r)
            else:
                t1 = min(t1, r)
            if t0 > t1:
                return False
    return True


def seg_cross(p1, p2, p3, p4):
    def o(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    return o(p1, p2, p3) * o(p1, p2, p4) < 0 and o(p3, p4, p1) * o(p3, p4, p2) < 0


random.seed(7)
best, bestc = None, 1e9
for restart in range(40):
    sl = random.sample(range(12), len(groups))
    assign = dict(zip(groups, sl))
    cur = crossings(assign)
    T = 3.0
    for it in range(6000):
        g1 = random.choice(groups)
        free = [s for s in range(12) if s not in assign.values()]
        if free and random.random() < 0.3:
            new = random.choice(free)
            old = assign[g1]
            assign[g1] = new
            c2 = crossings(assign)
            if c2 <= cur or random.random() < math.exp((cur - c2) / T):
                cur = c2
            else:
                assign[g1] = old
        else:
            g2 = random.choice(groups)
            if g1 == g2:
                continue
            assign[g1], assign[g2] = assign[g2], assign[g1]
            c2 = crossings(assign)
            if c2 <= cur or random.random() < math.exp((cur - c2) / T):
                cur = c2
            else:
                assign[g1], assign[g2] = assign[g2], assign[g1]
        T = max(0.05, T * 0.9993)
    if cur < bestc:
        best, bestc = dict(assign), cur
assign = best
print("placement score (crossings + small length term):", round(bestc, 2))

# ---- drawing --------------------------------------------------------------
FILL = {"A": "#f6d3d3", "B": "#d6e4f7", "C": "#d3ead3", "D": "#fbe0c0", "E": "#e1d6f0",
        "F": "#fbf1c2", "G": "#d5e3e0", "H": "#f4d6ea", "I": "#e3efc4", "J": "#d0e3f5", "K": "#e2e2e2"}
FONT, FONTB = "Helvetica", "Helvetica-Bold"
PW, PH = landscape(A3)
c = canvas.Canvas(OUT, pagesize=(PW, PH))
c.setTitle("PLMS ERD, group map (alternative overview page)")


def box_geom(g):
    x, y = slot_xy[assign[g]]
    n = len(members[g])
    h = 30 + 10.2 * n + 6
    # keep the box centred in its slot so the line anchors match the placement search
    return x, y + (BH_MAX - h) / 2, BW, h


def clip(cx, cy, w, h, tx, ty):
    """Point where the line from the box centre to (tx,ty) leaves the box."""
    dx, dy = tx - cx, ty - cy
    if dx == 0 and dy == 0:
        return cx, cy
    sx = (w / 2) / abs(dx) if dx else 1e9
    sy = (h / 2) / abs(dy) if dy else 1e9
    s = min(sx, sy)
    return cx + dx * s, cy + dy * s


geom = {g: box_geom(g) for g in groups}
ctr = {g: (geom[g][0] + geom[g][2] / 2, geom[g][1] + geom[g][3] / 2) for g in groups}

c.setFont(FONTB, 15)
c.drawString(24, PH - 36, "Makany Parking Lot Management System (PLMS): ER Diagram (R2), group map")
c.setFont(FONT, 8.5)
c.drawString(24, PH - 50, f"{len(er['entities'])} entity types and {len(er['relationships'])} relationship types in {len(groups)} groups. "
             "E-JUST Database Systems, Fall 2026, CNC Sec 2.")
c.drawString(24, PH - 62, f"{n_inside} relationships stay inside one group (drawn in full on that group's page). "
             f"{cross_rels} relationships join entities of different groups; they are shown here as one line per pair of groups.")
c.drawString(24, PH - 74, "Line thickness and the number on each line = how many relationships join the two groups. "
             "Bold entity = the 3 most connected entities of its group. Full Chen notation is on pages 2-12.")

# lines first (under the boxes)
badges = []
pending = []
for (a, b), nm in sorted(pairs.items(), key=lambda kv: kv[1] and len(kv[1])):
    (ax, ay, aw, ah), (bx, by, bw, bh) = geom[a], geom[b]
    p = clip(*ctr[a], aw, ah, *ctr[b])
    q = clip(*ctr[b], bw, bh, *ctr[a])
    n = len(nm)
    c.setStrokeColor(HexColor("#5a6270"))
    c.setLineWidth(0.7 + 0.45 * n)
    c.line(*p, *q)
    for t in (0.5, 0.42, 0.58, 0.34, 0.66, 0.28, 0.72, 0.22, 0.78):
        bxy = (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
        if all(math.dist(bxy, o) > 20 for o in badges) and not any(
                g_[0] - 9 < bxy[0] < g_[0] + g_[2] + 9 and g_[1] - 9 < bxy[1] < g_[1] + g_[3] + 9 for g_ in geom.values()):
            badges.append(bxy)
            break
    else:
        badges.append(bxy)
    pending.append((bxy, n))
for pairs_badge, n in pending:
    c.setFillColor(white)
    c.setStrokeColor(HexColor("#5a6270"))
    c.setLineWidth(0.8)
    c.circle(*pairs_badge, 7.2, fill=1, stroke=1)
    c.setFillColor(black)
    c.setFont(FONTB, 7.5)
    c.drawCentredString(pairs_badge[0], pairs_badge[1] - 2.7, str(n))

# boxes
for g in groups:
    x, y, w, h = geom[g]
    k = code[g]
    c.setFillColor(HexColor(FILL[k]))
    c.setStrokeColor(HexColor("#3a3f48"))
    c.setLineWidth(1.1)
    c.roundRect(x, y, w, h, 5, fill=1, stroke=1)
    c.setFillColor(black)
    fs = 8.6
    while stringWidth(g, FONTB, fs) > w - 12:
        fs -= 0.2
    c.setFont(FONTB, fs)
    c.drawString(x + 6, y + h - 13, g)
    c.setFont(FONT, 6.6)
    c.setFillColor(HexColor("#3a3f48"))
    c.drawString(x + 6, y + h - 23, f"{len(members[g])} entity types, {inside[g]} relationships inside")
    c.setFillColor(black)
    yy = y + h - 35
    for n in members[g]:
        c.setFont(FONTB if n in hubs[g] else FONT, 7.2)
        c.drawString(x + 10, yy, n)
        yy -= 10.2

# table of cross-group relationships
tx, ty = 840, PH - 104
c.setFont(FONTB, 9)
c.drawString(tx, ty, f"Relationships that cross groups ({cross_rels}, in {len(pairs)} group pairs)")
c.setFont(FONT, 6.4)
c.setFillColor(HexColor("#3a3f48"))
c.drawString(tx, ty - 10, "Pair  |  count  |  relationship names")
c.setFillColor(black)
yy = ty - 22
for (a, b), nm in sorted(pairs.items()):
    names = ", ".join(nm)
    lines, cur = [], ""
    for w_ in names.split(", "):
        t_ = (cur + ", " + w_) if cur else w_
        if stringWidth(t_, FONT, 6.4) > 262:
            lines.append(cur + ","); cur = w_
        else:
            cur = t_
    lines.append(cur)
    c.setFont(FONTB, 6.6)
    c.drawString(tx, yy, f"{code[a]}-{code[b]}")
    c.drawString(tx + 28, yy, str(len(nm)))
    c.setFont(FONT, 6.4)
    for i, ln in enumerate(lines):
        c.drawString(tx + 46, yy - 7.5 * i, ln)
    yy -= 7.5 * len(lines) + 2.6
print("table bottom y =", round(yy), "(must stay above 30)")
assert yy > 30
c.setFont(FONT, 6.6)
c.drawString(24, 16, "Generated from r2/model.json and r2/data/er_conceptual.json by r2/build/group_map.py. Alternative overview page; the original page 1 is the full-notation overview.")
c.showPage()
c.save()
print("wrote", OUT)
