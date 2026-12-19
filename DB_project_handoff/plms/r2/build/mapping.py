"""PLMS relational mapping diagram (Elmasri Fig 5.7 style): each relation is a row of attribute boxes with
its name above, primary key underlined, and an arrow from every foreign key to the primary key it references.
One A3 landscape page per group (relations of the group + grey stubs for referenced relations of other groups).
Usage: python3 -I mapping.py <model.json> <out.pdf>
"""
import sys, json
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.lib.pagesizes import A3, landscape
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.lib.colors import HexColor, black, white

M = json.load(open(sys.argv[1]))
OUT = sys.argv[2]
ENT = {e["name"]: e for e in M["entities"]}
GROUPS = M["groups"]
GCOLOR = {g: c for g, c in zip(GROUPS, ["#F8D7D7", "#DCEBFA", "#DFF0DD", "#FCE9D2", "#EBE1F2", "#FFF3CC",
                                         "#DCE8E8", "#F7DCEC", "#EAF2CC", "#D6E9F8", "#E6E6E6"])}
F, FB = "Helvetica", "Helvetica-Bold"
FS = 7.0          # attribute text
NS = 8.0          # relation name
CH = 15           # cell height
NAMEH = 11        # space for the name above a row
TRK = 4.8         # spacing of routing tracks in a gap
LANE = 9.0        # spacing of vertical lanes at the sides (wide enough for a label)
LS = 4.6          # lane label font size
# arrows cycle through these colours so that crossing lines can be followed (V-68)
ECOL = ["#1F3A93", "#B03A2E", "#1E8449", "#7D3C98", "#B9770E", "#117A65", "#2E4053", "#A93226", "#2471A3", "#6E2C00"]
PW, PH = landscape(A3)


def tw(t, f=F, s=FS):
    return stringWidth(t, f, s)


def cells_of(n, stub=False):
    attrs = [a for a in ENT[n]["attributes"] if a["pk"]] if stub else ENT[n]["attributes"]
    out = []
    for a in attrs:
        out.append(dict(name=a["name"], pk=a["pk"], fk=a["fk"], w=max(tw(a["name"]) + 10, 34)))
    return out


def group_page(g):
    own = [e["name"] for e in M["entities"] if e["group"] == g]
    ext = []
    for n in own:
        for a in ENT[n]["attributes"]:
            if a["fk"] and a["fk"] not in own and a["fk"] not in ext:
                ext.append(a["fk"])
    rows = [(n, False) for n in own] + [(n, True) for n in ext]
    R = []
    for n, stub in rows:
        cs = cells_of(n, stub)
        R.append(dict(name=n, stub=stub, cells=cs, w=sum(c["w"] for c in cs)))
    idx = {r["name"]: i for i, r in enumerate(R)}
    # FK edges
    edges = []
    for i, r in enumerate(R):
        if r["stub"]:
            continue
        x = 0
        for c in r["cells"]:
            c["x"] = x; x += c["w"]
        for c in r["cells"]:
            if c["fk"]:
                edges.append(dict(src=i, cell=c, dst=idx[c["fk"]]))
    for r in R:
        if r["stub"]:
            x = 0
            for c in r["cells"]:
                c["x"] = x; x += c["w"]
    maxw = max(r["w"] for r in R)
    # side for each inter-row edge: left or right lane, by where the two boxes sit
    for e in edges:
        sx = e["cell"]["x"] + e["cell"]["w"] / 2
        tgt = next(c for c in R[e["dst"]]["cells"] if c["pk"])
        e["tgt"] = tgt
        tx = tgt["x"] + tgt["w"] / 2
        e["sx"], e["tx"] = sx, tx
        e["side"] = "L" if (sx + tx) / 2 < maxw * 0.55 else "R"
    # balance the two side bundles: move the edges that are cheapest to reroute until the sides differ by at most one
    def cost(e, side):
        return (e["sx"] + e["tx"]) if side == "L" else (2 * maxw - e["sx"] - e["tx"])
    cand = [e for e in edges if e["src"] != e["dst"]]
    while True:
        nl = sum(1 for e in cand if e["side"] == "L"); nr = len(cand) - nl
        if abs(nl - nr) <= 1:
            break
        heavy, light = ("L", "R") if nl > nr else ("R", "L")
        mv = min((e for e in cand if e["side"] == heavy), key=lambda e: cost(e, light) - cost(e, heavy))
        mv["side"] = light
    # gap tracks: gap k is the space below row k (k = -1 above row 0).
    # Names sit above own rows, so a line never enters or leaves a row through the space under its name.
    gaps = {}
    def take(k):
        gaps[k] = gaps.get(k, 0) + 1
        return gaps[k] - 1
    def namew(r):
        return 0 if r["stub"] else tw(r["name"], FB, NS) + 6
    for e in edges:
        s_, d = e["src"], e["dst"]
        if s_ == d:
            e["self"] = True; e["dg"] = s_; e["dt"] = take(s_); continue
        under_s = e["sx"] < namew(R[s_])
        under_d = e["tx"] < namew(R[d])
        if d < s_:
            e["dside"] = "B" if under_s else "T"
            e["aside"] = "T" if (R[d]["stub"] or not under_d) and False else "B"
        else:
            e["dside"] = "B"
            e["aside"] = "T" if (R[d]["stub"] or not under_d) else "B"
        dg = s_ if e["dside"] == "B" else s_ - 1
        ag = d if e["aside"] == "B" else d - 1
        e["dg"], e["ag"] = dg, ag
        if dg == ag:
            e["adj"] = True; e["dt"] = take(dg)
        else:
            e["dt"] = take(dg); e["at"] = take(ag)
    lanes = {"L": 0, "R": 0}
    # longest spans get the outermost lanes
    inter = [e for e in edges if e["src"] != e["dst"] and not e.get("adj")]
    inter.sort(key=lambda e: -abs(e["src"] - e["dst"]))
    for e in inter:
        e["lane"] = lanes[e["side"]]; lanes[e["side"]] += 1
    left_m = 14 + lanes["L"] * LANE
    right_m = 14 + lanes["R"] * LANE
    # vertical positions
    y = 0
    top_gap = 6 + gaps.get(-1, 0) * TRK
    y += top_gap
    for k, r in enumerate(R):
        r["y"] = y + (2 if r["stub"] else NAMEH)
        y = r["y"] + CH
        g_h = max(10, 6 + gaps.get(k, 0) * TRK)
        r["gap_top"] = y
        y += g_h
    H = y
    W = left_m + maxw + right_m
    def gap_y(k, t):
        base = (R[k]["y"] + CH) if k >= 0 else 0
        return base + 4 + t * TRK
    for r in R:
        r["x0"] = left_m
    lines = []
    for e in edges:
        s_, d = e["src"], e["dst"]
        sx = R[s_]["x0"] + e["sx"]; tx = R[d]["x0"] + e["tx"]
        if e.get("self"):
            gy = gap_y(s_, e["dt"]); yb = R[s_]["y"] + CH
            pts = [(sx, yb), (sx, gy), (tx, gy), (tx, yb)]
        else:
            ys = R[s_]["y"] + (CH if e["dside"] == "B" else 0)
            yt = R[d]["y"] + (CH if e["aside"] == "B" else 0)
            if e.get("adj"):
                gy = gap_y(e["dg"], e["dt"])
                pts = [(sx, ys), (sx, gy), (tx, gy), (tx, yt)]
            else:
                lx = (left_m - 8 - e["lane"] * LANE) if e["side"] == "L" else (left_m + maxw + 8 + e["lane"] * LANE)
                y1 = gap_y(e["dg"], e["dt"]); y2 = gap_y(e["ag"], e["at"])
                pts = [(sx, ys), (sx, y1), (lx, y1), (lx, y2), (tx, y2), (tx, yt)]
        lines.append(dict(pts=pts, label=R[s_]["name"] + "." + e["cell"]["name"], lane=not e.get("self") and not e.get("adj")))
    for k, ln in enumerate(lines):
        ln["color"] = ECOL[k % len(ECOL)]
    return dict(R=R, lines=lines, W=W, H=H, g=g)


def draw(c, page, title):
    R, W, H = page["R"], page["W"], page["H"]
    top = 58
    s = min((PW - 30) / W, (PH - top - 18) / H, 1.6)
    ox = (PW - W * s) / 2
    oy = PH - top
    def P(x, y):
        return ox + x * s, oy - y * s
    c.setFont(FB, 15); c.setFillColor(black)
    c.drawString(18, PH - 28, title)
    c.setFont(F, 8.5)
    c.drawString(18, PH - 42, "Relation name above each row (grey stubs: name on the right); primary key underlined; arrow from each foreign key to the primary key it references. "
                 "Grey dashed rows are relations of other groups (only their key shown).")
    # lines first
    c.setLineWidth(0.6 * s)
    for ln in page["lines"]:
        pts = ln["pts"]; col = HexColor(ln["color"])
        c.setStrokeColor(col)
        p = c.beginPath(); x, y = P(*pts[0]); p.moveTo(x, y)
        for q in pts[1:]:
            x, y = P(*q); p.lineTo(x, y)
        c.drawPath(p, stroke=1, fill=0)
        # arrow head at last point
        (x1, y1), (x2, y2) = pts[-2], pts[-1]
        X2, Y2 = P(x2, y2)
        d = 1 if y2 > y1 else -1  # pointing down in layout coords
        a = 3.2 * s
        c.setFillColor(col)
        if ln["lane"]:  # label the vertical lane segment with the FK it carries
            (lx, ya), (_, yb) = pts[2], pts[3]
            X, Y1 = P(lx, ya); _, Y2 = P(lx, yb)
            fs = LS * s; wlab = tw(ln["label"], F, LS) * s
            if abs(Y1 - Y2) > wlab + 6 * s:
                c.saveState(); c.setFont(F, fs); c.translate(X + fs * 0.35, (Y1 + Y2) / 2); c.rotate(90)
                c.setFillColor(white); c.rect(-wlab / 2 - 1, -fs * 0.25, wlab + 2, fs * 1.05, stroke=0, fill=1)
                c.setFillColor(col); c.drawCentredString(0, 0, ln["label"]); c.restoreState()
        pa = c.beginPath(); pa.moveTo(X2, Y2); pa.lineTo(X2 - a * 0.6, Y2 + d * a * 1.5); pa.lineTo(X2 + a * 0.6, Y2 + d * a * 1.5); pa.close()
        c.drawPath(pa, stroke=0, fill=1)
    for r in R:
        x0 = r["x0"]
        if r["stub"]:
            X, Y = P(x0 + r["w"] + 5, r["y"] + CH / 2 + NS * 0.35)
            c.setFillColor(HexColor("#666666")); c.setFont(FB, NS * s); c.drawString(X, Y, r["name"] + " (other group)")
        else:
            X, Y = P(x0, r["y"] - 3)
            c.setFillColor(black); c.setFont(FB, NS * s); c.drawString(X, Y, r["name"])
        for cl in r["cells"]:
            X, Y = P(x0 + cl["x"], r["y"] + CH)
            if r["stub"]:
                c.setFillColor(HexColor("#F2F2F2")); c.setDash(2 * s, 1.5 * s); c.setStrokeColor(HexColor("#888888"))
            else:
                c.setFillColor(HexColor(GCOLOR[ENT[r["name"]]["group"]])); c.setDash(); c.setStrokeColor(black)
            c.setLineWidth(0.6 * s)
            c.rect(X, Y, cl["w"] * s, CH * s, stroke=1, fill=1)
            c.setDash()
            c.setFillColor(HexColor("#555555") if r["stub"] else black)
            c.setFont(F, FS * s)
            tx = X + cl["w"] * s / 2; ty = Y + CH * s / 2 - FS * 0.34 * s
            c.drawCentredString(tx, ty, cl["name"])
            if cl["pk"]:
                w = tw(cl["name"]) * s
                c.setStrokeColor(black); c.setLineWidth(0.6 * s)
                c.line(tx - w / 2, ty - 1.3 * s, tx + w / 2, ty - 1.3 * s)
    return s


def main():
    c = rl_canvas.Canvas(OUT, pagesize=landscape(A3))
    c.setTitle("PLMS relational mapping diagram (R3)")
    # cover / index page
    c.setFont(FB, 18); c.drawString(30, PH - 50, "Makany Parking Lot Management System (PLMS): relational schema (mapping of the ER diagram)")
    c.setFont(F, 10)
    n_rel = len(M["entities"]); n_att = sum(len(e["attributes"]) for e in M["entities"])
    n_fk = sum(1 for e in M["entities"] for a in e["attributes"] if a["fk"])
    c.drawString(30, PH - 70, f"{n_rel} relations, {n_att} attributes, {n_fk} foreign keys. Drawn in the style of Elmasri and Navathe Figure 5.7, one page per group.")
    c.drawString(30, PH - 84, "Legend: each relation is a row of boxes with its name above. Underlined = primary key (several underlined boxes = composite key). "
                 "An arrow runs from each foreign key to the key it references.")
    c.drawString(30, PH - 98, "Arrows are coloured in turn, and each arrow that runs along a side lane is labelled there with its foreign key (RELATION.column), so every arrow can be traced.")
    y = PH - 112
    col_x = [30, 430, 830]
    k = 0
    for gi, g in enumerate(GROUPS):
        names = [e["name"] for e in M["entities"] if e["group"] == g]
        x = col_x[gi % 3]
        yy = y - (gi // 3) * 175
        c.setFont(FB, 10.5); c.drawString(x, yy, f"Page {gi + 2}: {g}")
        c.setFont(F, 8.5)
        for j, n in enumerate(names):
            pk = ", ".join(a["name"] for a in ENT[n]["attributes"] if a["pk"])
            c.drawString(x + 8, yy - 14 - j * 11, f"{n} (PK {pk})")
    c.showPage()
    n_lines = 0
    for g in GROUPS:
        page = group_page(g); n_lines += len(page["lines"])
        draw(c, page, f"PLMS relational schema (R3): group {g}")
        c.showPage()
        print(g, "rows", len(page["R"]), "W", int(page["W"]), "H", int(page["H"]), "fks", len(page["lines"]))
    assert n_lines == n_fk, (n_lines, n_fk)
    c.save()
    print("relations", n_rel, "arrows", n_lines)


main()
