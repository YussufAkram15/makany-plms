"""Build plms_erd.drawio + Makany_ERD_A3.pdf (+ per-group appendix pages)."""
import sys, json, math
sys.path.insert(0, sys.argv[2])
import erd
from erd import *
from reportlab.lib.pagesizes import A3, A4, landscape

R2 = sys.argv[1]
SEED = int(sys.argv[3]) if len(sys.argv) > 3 else 7
GW = float(sys.argv[5]) if len(sys.argv) > 5 else 2.0


def scaler(H, s, ox=0, oy=0):
    def sc(p):
        return (ox + p[0] * s, oy + (H - p[1]) * s)
    return sc


def isa_spot(xy, sizes, subtypes, sup, taken):
    x, y = xy[sup]; w, h = sizes[sup]
    sx = sum(xy[n][0] + sizes[n][0] / 2 for n in subtypes) / len(subtypes)
    sy = sum(xy[n][1] + sizes[n][1] / 2 for n in subtypes) / len(subtypes)
    cands = [(x + w / 2, y + h + 22), (x + w / 2, y - 22), (x - 26, y + h / 2), (x + w + 26, y + h / 2)]
    def free(p):
        for n, (bx, by) in taken.items():
            bw, bh = sizes[n]
            if bx - 12 < p[0] < bx + bw + 12 and by - 12 < p[1] < by + bh + 12:
                return False
        return True
    cands = [c for c in cands if free(c)] or cands
    return min(cands, key=lambda p: abs(p[0] - sx) + abs(p[1] - sy))


MAP = [
    "AABBFEEKK",
    "AABBFEEJJ",
    "AABBFHHJJ",
    "AABBFHHDD",
    "GGBBFHHDD",
    "GGBBFIIDD",
    "GGCCCIIDD",
    "GGCCCIIDD",
    "GGCCCII..",
    "GGCCCII..",
]


def regions_from_map():
    letters = {g[0]: g for g in GROUPS}
    reg = {}
    for r, line in enumerate(MAP):
        for c, ch in enumerate(line):
            if ch in letters:
                reg.setdefault(letters[ch], []).append((c, r))
    return reg


def build_page(names, stubs, rels, st, W, H, cols, rows, x0, y0, fixed_cells, span2, seed, iters, gw, title_h, regions=None):
    sizes = {n: box_size(n, st, stub=(n in stubs)) for n in names}
    edges = []
    for r in rels:
        if r["child"] in sizes and r["parent"] in sizes and r["child"] != r["parent"]:
            edges.append((r["child"], r["parent"], 2.0 if r["kind"] == "ISA" else 1.0))
    group_of = {n: (ENT[n]["group"] if n not in stubs else "stub:" + n) for n in names}
    cw = (W - 2 * x0) / cols
    chh = (H - y0 - 8) / rows
    if regions:
        pos = place_regions(names, edges, regions, group_of, span2=span2, iters=iters, seed=seed)
    else:
        pos = place(names + list(fixed_cells), edges, cols, rows, fixed=fixed_cells, span2=span2,
                    iters=iters, seed=seed, group_of={**group_of, **{f: "fixed" for f in fixed_cells}}, gw=gw)
        for f in fixed_cells:
            pos.pop(f)
    xy = to_coords(pos, sizes, cols, rows, x0, y0, cw, chh, span2)
    fixed_boxes = {f: (x0 + c * cw, y0 + r * chh, cw, chh) for f, (c, r) in fixed_cells.items()}
    frames = []
    if regions:
        xs, maxw, gap = to_coords.cols_x
        for g, cells in regions.items():
            c0, c1 = min(c for c, r in cells), max(c for c, r in cells)
            r0, r1 = min(r for c, r in cells), max(r for c, r in cells)
            fx0 = xs[c0] - gap / 2 + 2; fx1 = xs[c1] + maxw[c1] + gap / 2 - 2
            frames.append((g, fx0, y0 + r0 * chh + 2, fx1 - fx0, (r1 - r0 + 1) * chh - 4))
    # ISA circle
    isa = None
    prel = []
    subs = [r["child"] for r in rels if r["kind"] == "ISA" and r["child"] in xy and r["parent"] in xy]
    extra = dict(fixed_boxes)
    for r in rels:
        if r["child"] not in xy or r["parent"] not in xy:
            continue
        if r["kind"] == "ISA":
            continue
        prel.append(dict(r))
    if subs:
        sup = "DEVICE"
        isa = isa_spot(xy, sizes, subs, sup, xy)
        extra["__ISA__"] = (isa[0] - 6, isa[1] - 6, 12, 12)
        for s_ in subs:
            prel.append(dict(parent="__ISA__", child=s_, fk="device_id", kind="ISA", parent_min=1, child_min=0, child_max=1,
                             no_child_end=True, no_parent_end=True))
        prel.append(dict(parent=sup, child="__ISA__", fk=None, kind="ISA", parent_min=1, child_min=0, child_max=1,
                         no_child_end=True, no_parent_end=True, child_any_side=True))
    def row_y(n, col):
        if n == "__ISA__":
            return isa[1]
        if n in stubs:
            return xy[n][1] + sizes[n][1] / 2
        return row_center(n, col, xy, st)
    routes = route_all(xy, sizes, prel, W, H, row_y, extra_boxes=extra)
    bad = sum(1 for v in routes.values() if v is None)
    length = sum(sum(abs(a[0] - b[0]) + abs(a[1] - b[1]) for a, b in zip(v, v[1:])) for v in routes.values() if v)
    bends = sum(len(v) - 2 for v in routes.values() if v)
    return dict(xy=xy, sizes=sizes, routes=routes, rels=prel, isa=isa, bad=bad, length=length, bends=bends, frames=frames)


def draw_frames(c, sc, frames, s):
    for g, x, y, w, h in frames:
        X, Y = sc((x, y))
        c.setFillColor(HexColor(GCOLOR[g]), alpha=0.22); c.setStrokeColor(HexColor("#888888"))
        c.setLineWidth(0.5 * s); c.setDash(3 * s, 2 * s)
        c.rect(X, Y - h * s, w * s, h * s, stroke=1, fill=1); c.setDash()
        c.setFillAlpha(1)
        lab = g
        tw = stringWidth(lab, FONTB, 8) * s
        c.setFillColor(white); c.rect(X + 4 * s, Y - 5 * s, tw + 4 * s, 9 * s, stroke=0, fill=1)
        c.setFillColor(HexColor("#333333")); c.setFont(FONTB, 8 * s)
        c.drawString(X + 6 * s, Y - 2.8 * s, lab)


def legend_notes(x, y):
    t = ("Notation (crow's foot, attributes inside boxes)\n"
         "PK primary key | FK foreign key | PF primary key that is also a foreign key (subtype)\n"
         "U unique column | U1, U2 composite UNIQUE groups | * NOT NULL\n"
         "[1] exclusive arc: exactly one of the marked FKs is filled (CHECK)\n"
         "[1+] at least one filled | [0-1] at most one filled\n"
         "Line ends: bar+bar = exactly one, circle+bar = zero or one,\n"
         "bar+crow = one or many, circle+crow = zero or many.\n"
         "(d) circle = disjoint, partial specialization of DEVICE (single line = partial)")
    return t


def draw_legend(c, sc, x, y, st, s):
    # group colours
    c.setFont(FONTB, 8 * s); c.setFillColor(black)
    X, Y = sc((x, y)); c.drawString(X, Y, "Entity groups (SRS Section 6)")
    for i, g in enumerate(GROUPS):
        cx = x + (i % 2) * 175; cy = y + 6 + (i // 2) * 11
        X, Y = sc((cx, cy))
        c.setFillColor(HexColor(GCOLOR[g])); c.setStrokeColor(black); c.setLineWidth(0.4 * s)
        c.rect(X, Y - 8 * s, 14 * s, 8 * s, stroke=1, fill=1)
        c.setFillColor(black); c.setFont(FONT, 7 * s)
        c.drawString(X + 17 * s, Y - 6.5 * s, g)
    # symbols
    yy = y + 6 + 6 * 11 + 6
    X, Y = sc((x, yy)); c.setFont(FONTB, 8 * s); c.drawString(X, Y - 2 * s, "Symbols")
    lines = ["PK primary key   FK foreign key   PF PK that is also an FK (subtype)",
             "U unique   U1, U2 composite UNIQUE   * NOT NULL",
             "[1] exclusive arc: exactly one of the marked FKs is filled (CHECK)",
             "[1+] at least one filled   [0-1] at most one filled",
             "(d) disjoint, partial specialization of DEVICE"]
    for j, L in enumerate(lines):
        X, Y = sc((x, yy + 10 + j * 9)); c.setFont(FONT, 7 * s); c.drawString(X, Y, L)
    # line-end samples
    yy2 = yy + 10 + 5 * 9 + 6
    samples = [("one", "exactly one"), ("zero_one", "zero or one"), ("one_many", "one or many"), ("zero_many", "zero or many")]
    for j, (k, lab) in enumerate(samples):
        bx = x + (j % 2) * 175; by = yy2 + (j // 2) * 12
        c.setStrokeColor(black); c.setLineWidth(0.55 * s)
        a = sc((bx, by)); b = sc((bx + 30, by)); c.line(a[0], a[1], b[0], b[1])
        draw_end(c, (bx + 30, by), (bx, by), k, sc)
        X, Y = sc((bx + 36, by + 2.5)); c.setFillColor(black); c.setFont(FONT, 7 * s); c.drawString(X, Y, lab)


FR_ = [None]


def main():
    st = Style(7, 12, 9.5)
    W, H = 1654, 1169
    names = [e["name"] for e in M["entities"]]
    best = None
    seeds = [SEED] if len(sys.argv) > 4 else [SEED, SEED + 1, SEED + 2]
    fixed = {"__LG1__": (7, 9), "__LG2__": (8, 9), "__LG3__": (8, 8), "__LG4__": (7, 8)}
    for sd in seeds:
        res = build_page(names, set(), RELS, st, W, H, cols=9, rows=10, x0=8, y0=40, fixed_cells=fixed,
                         span2={"PAYMENT"}, seed=sd, iters=150000, gw=GW, title_h=40,
                         regions=regions_from_map())
        score = res["length"] + 40 * res["bends"] + 5000 * res["bad"]
        print("seed", sd, "len", int(res["length"]), "bends", res["bends"], "bad", res["bad"], "score", int(score))
        if best is None or score < best[0]:
            best = (score, sd, res)
    _, sd, res = best
    print("chosen seed", sd)
    json.dump({"seed": sd, "xy": res["xy"]}, open(f"{R2}/build/layout_main.json", "w"))
    pages = []
    # ---- PDF main page
    pdf = rl_canvas.Canvas(f"{R2}/Makany_ERD_A3.pdf", pagesize=landscape(A3))
    PW, PH = landscape(A3)
    s = min(PW / W, PH / H)
    erd.SCALE[0] = s
    sc = scaler(H, s, (PW - W * s) / 2, (PH - H * s) / 2)
    pdf.setTitle("PLMS ERD (R2)")
    draw_frames(pdf, sc, res["frames"], s)
    render_pdf(pdf, res["xy"], res["sizes"], res["routes"], res["rels"], st, sc, isa=res["isa"])
    for r in RELS:  # self relationships
        pass
    # title
    X, Y = sc((12, 14)); pdf.setFont(FONTB, 15 * s); pdf.setFillColor(black)
    pdf.drawString(X, Y - 8 * s, "Makany Parking Lot Management System (PLMS): Entity Relationship Diagram (R2)")
    X, Y = sc((12, 30)); pdf.setFont(FONT, 8 * s)
    pdf.drawString(X, Y, "Crow's foot notation, Oracle data types. 74 entities in 11 groups (SRS v1.0 Section 6). E-JUST Database Systems, Fall 2026, CNC Sec 2.")
    lx = 8 + 7 * (W - 16) / 9 + 6
    ly = 40 + 8 * (H - 48) / 10 + 4
    draw_legend(pdf, sc, lx, ly, st, s)
    pdf.showPage()
    # ---- appendix per group
    PW4, PH4 = landscape(A4)
    st2 = Style(9, 15, 12)
    W2, H2 = 1169 * 1.25, 827 * 1.25
    app_pages = []
    for g in GROUPS:
        members = [e["name"] for e in M["entities"] if e["group"] == g]
        ext = []
        grels = []
        for r in RELS:
            a, b = r["child"] in members, r["parent"] in members
            if a:
                grels.append(r)
                for n in (r["child"], r["parent"]):
                    if n not in members and n not in ext:
                        ext.append(n)
        names2 = members + ext
        n = len(names2)
        cols = 6 if n > 12 else (5 if n > 8 else 4)
        rows = math.ceil((n + 2) / cols) + 1
        tall = {m for m in members if box_size(m, st2)[1] > (H2 - 70) / rows - 14}
        while sum(2 if m in tall else 1 for m in names2) > cols * rows - 1:
            rows += 1
            tall = {m for m in members if box_size(m, st2)[1] > (H2 - 70) / rows - 14}
        bestg = None
        for sd2 in (1, 2, 3):
            rg = build_page(names2, set(ext), grels, st2, W2, H2, cols=cols, rows=rows, x0=10, y0=50, fixed_cells={},
                            span2=tall, seed=sd2, iters=30000, gw=0.3, title_h=50)
            sc_ = rg["length"] + 40 * rg["bends"] + 5000 * rg["bad"]
            if bestg is None or sc_ < bestg[0]:
                bestg = (sc_, rg)
        rg = bestg[1]
        print(g, "nodes", n, "grid", cols, rows, "bad", rg["bad"])
        app_pages.append((g, W2, H2, rg, set(ext)))
        s2 = min(PW / W2, PH / H2)
        erd.SCALE[0] = s2
        sc2 = scaler(H2, s2, (PW - W2 * s2) / 2, (PH - H2 * s2) / 2)
        render_pdf(pdf, rg["xy"], rg["sizes"], rg["routes"], rg["rels"], st2, sc2, stubs=set(ext), isa=rg["isa"])
        X, Y = sc2((12, 18)); pdf.setFont(FONTB, 16 * s2); pdf.setFillColor(black)
        pdf.drawString(X, Y - 8 * s2, f"Appendix: group {g}")
        X, Y = sc2((12, 46)); pdf.setFont(FONT, 10 * s2)
        pdf.drawString(X, Y, "Grey dashed boxes belong to other groups and are shown only for their relationships. Full detail of every group is on the A3 ERD.")
        pdf.showPage()
    pdf.save()
    # ---- draw.io
    FR_[0] = res["frames"]
    pages.append(("ERD A3 (all 74 entities)", W, H, res["xy"], res["sizes"], res["routes"], res["rels"], st, set(), res["isa"],
                  [(12, 4, 1200, 22, "<b>Makany Parking Lot Management System (PLMS): Entity Relationship Diagram (R2)</b>", 15),
                   (12, 24, 1200, 14, "Crow's foot notation, Oracle data types. 74 entities in 11 groups (SRS v1.0 Section 6). E-JUST Database Systems, Fall 2026, CNC Sec 2.", 8),
                   (lx, ly, 360, 200, legend_html(), 7)]))
    for (g, W2_, H2_, rg, ext) in app_pages:
        pages.append((f"Appendix {g}", W2_, H2_, rg["xy"], rg["sizes"], rg["routes"], rg["rels"], st2, ext, rg["isa"],
                      [(12, 4, 1200, 24, f"<b>Appendix: group {html.escape(g)}</b>", 16),
                       (12, 28, 1200, 16, "Grey dashed boxes belong to other groups and are shown only for their relationships.", 10)]))
    erd.FRAMES[0] = res["frames"]
    open(f"{R2}/plms_erd.drawio", "w").write(drawio_xml(pages))
    print("done")


def legend_html():
    rows = "".join(f'<span style="background:{GCOLOR[g]};border:1px solid #000">&nbsp;&nbsp;&nbsp;&nbsp;</span> {html.escape(g)}<br>' for g in GROUPS)
    return ("<b>Entity groups (SRS Section 6)</b><br>" + rows +
            "<b>Symbols</b><br>PK primary key, FK foreign key, PF PK that is also an FK (subtype)<br>"
            "U unique, U1/U2 composite UNIQUE, * NOT NULL<br>"
            "[1] exclusive arc: exactly one marked FK filled (CHECK); [1+] at least one; [0-1] at most one<br>"
            "(d) disjoint, partial specialization of DEVICE<br>"
            "Line ends: bar+bar exactly one; circle+bar zero or one; bar+crow one or many; circle+crow zero or many")


if __name__ == "__main__":
    main()
