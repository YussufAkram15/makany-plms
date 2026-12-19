"""Lay out, route and render the PLMS ERD (crow's foot) to draw.io XML and PDF.
Usage: python3 -I erd.py <r2_dir>
"""
import json, math, random, heapq, sys, html
from collections import defaultdict
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.lib.colors import HexColor, black, white

R2 = sys.argv[1]
M = json.load(open(f"{R2}/model.json"))
ENT = {e["name"]: e for e in M["entities"]}
RELS = M["relationships"]
GROUPS = M["groups"]
GCOL = ["#F8CECC", "#DAE8FC", "#D5E8D4", "#FFE6CC", "#E1D5E7", "#FFF2CC",
        "#D0E0E3", "#F5D0E6", "#E6F0C2", "#CCE5FF", "#E0E0E0"]
GCOLOR = {g: GCOL[i] for i, g in enumerate(GROUPS)}

FONT, FONTB = "Helvetica", "Helvetica-Bold"


class Style:
    def __init__(self, fs, hh, rh):
        self.fs, self.hh, self.rh = fs, hh, rh


def key_marks(e):
    """per attribute: key text, NN star, arc suffix"""
    uqg = {}
    for i, grp in enumerate(e["unique"], 1):
        for c in grp:
            uqg.setdefault(c, []).append(f"U{i}" if len(e["unique"]) > 1 else "U1")
    arcs = {}
    for a in e["arcs"]:
        sym = {"exactly_one": "[1]", "at_least_one": "[1+]", "at_most_one": "[0-1]"}[a["kind"]]
        for c in a["columns"]:
            arcs[c] = sym
    out = []
    for a in e["attributes"]:
        k = ""
        if a["pk"] and a["fk"]:
            k = "PF"
        elif a["pk"]:
            k = "PK"
        elif a["fk"]:
            k = "FK"
        u = []
        if a["unique"] and not a["pk"]:
            u.append("U")
        u += uqg.get(a["name"], [])
        k = (k + " " + ",".join(u)).strip()
        out.append((k, "*" if a["not_null"] and not a["pk"] else "", a["name"] + ((" " + arcs[a["name"]]) if a["name"] in arcs else ""), a["type"]))
    return out


def name_w(rows, st):
    return max(stringWidth(r[2], FONTB if r[0].startswith("P") else FONT, st.fs) for r in rows)


def box_size(name, st, stub=False):
    if stub:
        return stringWidth(name, FONTB, st.fs + 0.5) + 12, st.hh + 2
    e = ENT[name]
    rows = key_marks(e)
    kw = max(stringWidth(r[0], FONT, st.fs - 1) for r in rows)
    nw = name_w(rows, st)
    tw = max(stringWidth(r[3], FONT, st.fs - 0.5) for r in rows)
    w = max(3 + max(kw, 9) + 3 + 5 + nw + 6 + tw + 4, stringWidth(name, FONTB, st.fs + 0.5) + 10)
    return math.ceil(w), st.hh + len(rows) * st.rh + 2


# ---------------------------------------------------------------- placement (simulated annealing on a cell grid)
def place(nodes, edges, cols, rows, fixed=None, span2=(), iters=60000, seed=7, group_of=None, gw=1.5):
    """nodes: list of ids. span2: ids occupying 2 vertical cells. Returns {id:(c,r)}"""
    rnd = random.Random(seed)
    fixed = fixed or {}
    occ = {}
    pos = {}
    for n, (c, r) in fixed.items():
        pos[n] = (c, r)
        occ[(c, r)] = n
    free = [(c, r) for r in range(rows) for c in range(cols) if (c, r) not in occ]
    rnd.shuffle(free)
    for n in nodes:
        if n in fixed:
            continue
        if n in span2:
            for (c, r) in free:
                if r + 1 < rows and (c, r + 1) not in occ and (c, r) not in occ:
                    pos[n] = (c, r); occ[(c, r)] = n; occ[(c, r + 1)] = n
                    break
        else:
            for (c, r) in free:
                if (c, r) not in occ:
                    pos[n] = (c, r); occ[(c, r)] = n
                    break
    adj = defaultdict(list)
    for a, b, w in edges:
        adj[a].append((b, w)); adj[b].append((a, w))

    def ctr(n):
        c, r = pos[n]
        return (c, r + (0.5 if n in span2 else 0))

    def ncost(n):
        x, y = ctr(n)
        s = 0.0
        for m, w in adj[n]:
            if m == n:
                continue
            X, Y = ctr(m)
            s += w * (abs(x - X) * 1.0 + abs(y - Y) * 1.15)
        if group_of:
            g = group_of[n]
            mates = [m for m in nodes if group_of[m] == g and m != n]
            if mates:
                s += gw * sum(abs(x - ctr(m)[0]) + abs(y - ctr(m)[1]) for m in mates) / len(mates)
        return s

    def total():
        return sum(ncost(n) for n in nodes) / 2

    T0, T1 = 2.0, 0.02
    cur = total()
    movable = [n for n in nodes if n not in fixed]
    for it in range(iters):
        T = T0 * (T1 / T0) ** (it / iters)
        n = rnd.choice(movable)
        c, r = rnd.randrange(cols), rnd.randrange(rows)
        if n in span2:
            if r + 1 >= rows:
                continue
            tgt = [(c, r), (c, r + 1)]
            src = [pos[n], (pos[n][0], pos[n][1] + 1)]
            if set(tgt) & set(src):
                continue
            others = [occ.get(t) for t in tgt]
            if any(o is not None and (o in fixed or o in span2) for o in others):
                continue
            affected = [n] + [o for o in others if o]
            before = sum(ncost(a) for a in affected)
            old = dict(pos)
            for t in src:
                occ.pop(t, None)
            for t in tgt:
                occ.pop(t, None)
            pos[n] = tgt[0]; occ[tgt[0]] = n; occ[tgt[1]] = n
            for o, s in zip(others, src):
                if o:
                    pos[o] = s; occ[s] = o
            after = sum(ncost(a) for a in affected)
            d = after - before
            if d > 0 and rnd.random() > math.exp(-d / T):
                # undo
                for t in tgt:
                    occ.pop(t, None)
                for s in src:
                    occ.pop(s, None)
                for a in affected:
                    pos[a] = old[a]
                    occ[old[a]] = a
                    if a in span2:
                        occ[(old[a][0], old[a][1] + 1)] = a
            continue
        o = occ.get((c, r))
        if o == n or (o is not None and (o in fixed or o in span2)):
            continue
        affected = [n] + ([o] if o else [])
        before = sum(ncost(a) for a in affected)
        p0 = pos[n]
        occ.pop(p0, None)
        pos[n] = (c, r); occ[(c, r)] = n
        if o:
            pos[o] = p0; occ[p0] = o
        after = sum(ncost(a) for a in affected)
        d = after - before
        if d > 0 and rnd.random() > math.exp(-d / T):
            pos[n] = p0; occ[p0] = n
            if o:
                pos[o] = (c, r); occ[(c, r)] = o
            else:
                occ.pop((c, r), None)
    return pos


def to_coords(pos, sizes, cols, rows, x0, y0, cw, chh, span2=()):
    """Cells to box coords. Column widths follow the widest box in each column; spare width is shared as gaps."""
    maxw = [max([sizes[n][0] for n in pos if pos[n][0] == c] or [60]) for c in range(cols)]
    total = cw * cols
    gap = (total - sum(maxw)) / cols
    xs, x = [], x0 + gap / 2
    for c in range(cols):
        xs.append(x)
        x += maxw[c] + gap
    xy = {}
    for n, (c, r) in pos.items():
        w, h = sizes[n]
        cell_h = chh * (2 if n in span2 else 1)
        cy = y0 + r * chh + cell_h / 2
        xy[n] = [xs[c] + (maxw[c] - w) / 2, cy - h / 2]
    to_coords.cols_x = (xs, maxw, gap)
    return xy


# ---------------------------------------------------------------- orthogonal router (A* on a grid)
class Router:
    def __init__(self, W, H, boxes, step=4, margin=3):
        self.s = step
        self.nx, self.ny = int(W // step) + 1, int(H // step) + 1
        self.block = bytearray(self.nx * self.ny)
        self.boxes = boxes
        for (x, y, w, h) in boxes.values():
            for gx in range(max(0, int((x - margin) // step)), min(self.nx, int((x + w + margin) // step) + 1)):
                for gy in range(max(0, int((y - margin) // step)), min(self.ny, int((y + h + margin) // step) + 1)):
                    self.block[gy * self.nx + gx] = 1
        self.useH = defaultdict(int)
        self.useV = defaultdict(int)
        self.port_use = defaultdict(int)

    def g(self, x, y):
        return int(round(x / self.s)), int(round(y / self.s))

    def route(self, starts, goals):
        """starts: list of (gx,gy,dir); goals: dict (gx,gy)->(dir_required). dir: 0=E,1=W,2=S,3=N"""
        D = [(1, 0), (-1, 0), (0, 1), (0, -1)]
        nx, ny = self.nx, self.ny
        xs = [a for a, b in goals]; ys = [b for a, b in goals]
        X0, X1, Y0, Y1 = min(xs), max(xs), min(ys), max(ys)
        def h(x, y):
            return max(X0 - x, 0, x - X1) + max(Y0 - y, 0, y - Y1)
        openq = []
        best = {}
        for (x, y, d) in starts:
            st = (x, y, d)
            best[st] = 0
            heapq.heappush(openq, (h(x, y), 0, st, None))
        parent = {}
        while openq:
            f, gc, st, par = heapq.heappop(openq)
            if gc > best.get(st, 1e18):
                continue
            if st in parent and parent[st] != par and best.get(st) < gc:
                continue
            parent.setdefault(st, par)
            x, y, d = st
            if (x, y) in goals and goals[(x, y)] == d:
                path = [st]
                while parent.get(path[-1]) is not None:
                    path.append(parent[path[-1]])
                return [(p[0], p[1]) for p in reversed(path)]
            for nd, (dx, dy) in enumerate(D):
                if (d == 0 and nd == 1) or (d == 1 and nd == 0) or (d == 2 and nd == 3) or (d == 3 and nd == 2):
                    continue
                X, Y = x + dx, y + dy
                if not (0 <= X < nx and 0 <= Y < ny):
                    continue
                if self.block[Y * nx + X] and (X, Y) not in goals:
                    continue
                c = 1.0
                if nd != d:
                    c += 6
                horiz = nd < 2
                if horiz:
                    c += 30 * self.useH[(X, Y)] + 3 * self.useV[(X, Y)]
                else:
                    c += 30 * self.useV[(X, Y)] + 3 * self.useH[(X, Y)]
                if (X, Y) in goals:
                    c += 25 * self.port_use[(X, Y)]
                ng = gc + c
                ns = (X, Y, nd)
                if ng < best.get(ns, 1e18):
                    best[ns] = ng
                    parent[ns] = st
                    heapq.heappush(openq, (ng + h(X, Y), ng, ns, st))
        return None

    def commit(self, cells):
        for (a, b) in zip(cells, cells[1:]):
            if a[1] == b[1]:
                self.useH[b] += 1; self.useH[a] += 1
            else:
                self.useV[b] += 1; self.useV[a] += 1
        for (px_, py_) in (cells[-1], cells[0]):
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    self.port_use[(px_ + dx, py_ + dy)] += 1 if (dx, dy) == (0, 0) else 0.7


def simplify(pts):
    out = [pts[0]]
    for p in pts[1:]:
        if len(out) >= 2 and (out[-2][0] == out[-1][0] == p[0] or out[-2][1] == out[-1][1] == p[1]):
            out[-1] = p
        else:
            out.append(p)
    return out


def route_all(xy, sizes, rels, W, H, row_y, extra_boxes=None, step=4, stub=12):
    boxes = {n: (xy[n][0], xy[n][1], sizes[n][0], sizes[n][1]) for n in xy}
    if extra_boxes:
        boxes.update(extra_boxes)
    R = Router(W, H, boxes, step=step)
    s = step
    order = sorted(range(len(rels)), key=lambda i: abs(boxes[rels[i]["child"]][0] - boxes[rels[i]["parent"]][0]) + abs(boxes[rels[i]["child"]][1] - boxes[rels[i]["parent"]][1]))
    routes = {}
    for i in order:
        r = rels[i]
        cx, cy, cw, ch = boxes[r["child"]]
        px, py, pw, ph = boxes[r["parent"]]
        if r["child"] == r["parent"]:
            continue
        ry = row_y(r["child"], r["fk"]) if r.get("fk") else cy + ch / 2
        gy = int(round(ry / s))
        starts = []
        gxl = int(math.floor((cx - stub) / s)); gxr = int(math.ceil((cx + cw + stub) / s))
        starts.append((gxl, gy, 1)); starts.append((gxr, gy, 0))
        if r.get("child_any_side"):
            gxm = int(round((cx + cw / 2) / s))
            starts.append((gxm, int(math.ceil((cy + ch + stub) / s)), 2))
            starts.append((gxm, int(math.floor((cy - stub) / s)), 3))
        goals = {}
        # parent ports: left/right sides along the height, top/bottom along the width
        y_lo, y_hi = py + 6, py + ph - 4
        if math.floor(y_hi / s) < math.ceil(y_lo / s):
            y_lo = y_hi = round((py + ph / 2) / s) * s
        for yy in range(int(math.ceil(y_lo / s)), int(math.floor(y_hi / s)) + 1):
            goals[(int(math.floor((px - stub) / s)), yy)] = 0
            goals[(int(math.ceil((px + pw + stub) / s)), yy)] = 1
        xr = range(int(math.ceil((px + 8) / s)), int(math.floor((px + pw - 8) / s)) + 1)
        if len(xr) == 0:
            xr = [int(round((px + pw / 2) / s))]
        for xx in xr:
            goals[(xx, int(math.floor((py - stub) / s)))] = 2
            goals[(xx, int(math.ceil((py + ph + stub) / s)))] = 3
        cells = R.route(starts, goals)
        if cells is None:
            print("NO ROUTE", r["child"], r["parent"], file=sys.stderr)
            routes[i] = None
            continue
        R.commit(cells)
        pts = [(gx * s, gy_ * s) for gx, gy_ in cells]
        # stubs to the box edges
        x0, y0 = pts[0]
        if x0 < cx:
            first = (cx, y0)
        elif x0 > cx + cw:
            first = (cx + cw, y0)
        elif y0 > cy + ch:
            first = (x0, cy + ch)
        else:
            first = (x0, cy)
        lx, ly = pts[-1]
        if lx < px:
            last = (px, ly)
        elif lx > px + pw:
            last = (px + pw, ly)
        elif ly < py:
            last = (lx, py)
        else:
            last = (lx, py + ph)
        routes[i] = simplify([first] + pts + [last])
    return routes


# ---------------------------------------------------------------- crow's foot drawing (PDF)
def draw_end(c, p, q, kind, sc):
    """p = point on the box edge, q = next point along the line. kind: 'one','zero_one','many','zero_many','one_many'"""
    dx, dy = q[0] - p[0], q[1] - p[1]
    L = math.hypot(dx, dy) or 1
    ux, uy = dx / L, dy / L
    nx_, ny_ = -uy, ux
    k = 1.0
    def P(t, s=0):
        return (p[0] + ux * t * k + nx_ * s * k, p[1] + uy * t * k + ny_ * s * k)
    def line(a, b):
        c.line(sc(a)[0], sc(a)[1], sc(b)[0], sc(b)[1])
    def circ(t, r):
        x, y = sc(P(t))
        c.setFillColor(white); c.circle(x, y, r * SCALE[0], stroke=1, fill=1)
    if kind in ("many", "zero_many", "one_many"):
        line(P(0, -3.2), P(6)); line(P(0, 3.2), P(6)); line(P(0), P(6))
        if kind == "zero_many":
            circ(8.8, 2.2)
        elif kind == "one_many":
            line(P(8, -3), P(8, 3))
    else:
        line(P(3, -3), P(3, 3))
        if kind == "zero_one":
            circ(7.5, 2.2)
        else:
            line(P(6, -3), P(6, 3))


SCALE = [1.0]


def end_kinds(r):
    parent_kind = "one" if r["parent_min"] == 1 else "zero_one"
    if r["child_max"] == 1:
        child_kind = "one" if r["child_min"] == 1 else "zero_one"
    else:
        child_kind = "one_many" if r["child_min"] == 1 else "zero_many"
    return child_kind, parent_kind


def render_pdf(c, xy, sizes, routes, rels, st, sc, stubs=(), isa=None, show_rows=True, offset=(0, 0)):
    s = SCALE[0]
    # lines first
    c.setLineWidth(0.55 * s)
    c.setStrokeColor(HexColor("#333333"))
    for i, pts in routes.items():
        if not pts:
            continue
        r = rels[i]
        if r.get("dashed"):
            c.setDash(2 * s, 1.5 * s)
        p = c.beginPath()
        x, y = sc(pts[0]); p.moveTo(x, y)
        for q in pts[1:]:
            x, y = sc(q); p.lineTo(x, y)
        c.drawPath(p, stroke=1, fill=0)
        c.setDash()
        ck, pk = end_kinds(r)
        if r.get("no_child_end"):
            ck = None
        if ck:
            draw_end(c, pts[0], pts[1], ck, sc)
        if not r.get("no_parent_end"):
            draw_end(c, pts[-1], pts[-2], pk, sc)
    # self relationships
    for i, r in enumerate(rels):
        if r["child"] == r["parent"] and r["child"] in xy and r["child"] not in stubs:
            x, y = xy[r["child"]]; w, h = sizes[r["child"]]
            fy = row_center(r["child"], r["fk"], xy, st)
            py = y + st.hh + st.rh / 2
            pts = [(x + w, fy), (x + w + 14, fy), (x + w + 14, py), (x + w, py)]
            p = c.beginPath(); a = sc(pts[0]); p.moveTo(*a)
            for q in pts[1:]:
                p.lineTo(*sc(q))
            c.drawPath(p, stroke=1, fill=0)
            ck, pk = end_kinds(r)
            draw_end(c, pts[0], pts[1], ck, sc); draw_end(c, pts[-1], pts[-2], pk, sc)
    if isa:
        (ix, iy) = isa
        x, y = sc((ix, iy))
        c.setFillColor(white); c.setStrokeColor(black)
        c.circle(x, y, 6 * s, stroke=1, fill=1)
        c.setFillColor(black); c.setFont(FONTB, 7 * s)
        c.drawCentredString(x, y - 2.4 * s, "d")
    # boxes
    for n, (x, y) in xy.items():
        w, h = sizes[n]
        grp = ENT[n]["group"] if n in ENT else None
        X, Y = sc((x, y))
        c.setStrokeColor(black); c.setLineWidth(0.6 * s)
        if n in stubs:
            c.setFillColor(HexColor("#F2F2F2")); c.setDash(2 * s, 1.5 * s)
            c.rect(X, Y - h * s, w * s, h * s, stroke=1, fill=1); c.setDash()
            c.setFillColor(HexColor("#555555")); c.setFont(FONTB, (st.fs + 0.5) * s)
            c.drawCentredString(X + w * s / 2, Y - (h / 2 + st.fs * 0.35) * s, n)
            continue
        c.setFillColor(white)
        c.rect(X, Y - h * s, w * s, h * s, stroke=1, fill=1)
        c.setFillColor(HexColor(GCOLOR[grp]))
        c.rect(X, Y - st.hh * s, w * s, st.hh * s, stroke=1, fill=1)
        c.setFillColor(black); c.setFont(FONTB, (st.fs + 0.5) * s)
        c.drawCentredString(X + w * s / 2, Y - (st.hh - 3.3) * s, n)
        rows = key_marks(ENT[n])
        kw = max(max(stringWidth(r_[0], FONT, st.fs - 1) for r_ in rows), 9)
        nw = name_w(rows, st)
        for j, (k, star, nm, typ) in enumerate(rows):
            ry = y + st.hh + 1 + j * st.rh + st.rh - 2.6
            _, RY = sc((0, ry))
            c.setFont(FONTB if k.startswith("P") else FONT, (st.fs - 1) * s)
            c.setFillColor(HexColor("#8B0000") if k.startswith("P") else (HexColor("#00408B") if "F" in k[:2] else black))
            c.drawString(X + 3 * s, RY, k)
            c.setFillColor(black); c.setFont(FONT, st.fs * s)
            c.drawString(X + (3 + kw + 2) * s, RY, star)
            if k.startswith("P"):
                c.setFont(FONTB, st.fs * s)
            c.drawString(X + (3 + kw + 3 + 5) * s, RY, nm)
            c.setFont(FONT, (st.fs - 0.5) * s); c.setFillColor(HexColor("#555555"))
            c.drawString(X + (3 + kw + 3 + 5 + nw + 6) * s, RY, typ)
        # separator under key rows
        npk = sum(1 for a in ENT[n]["attributes"] if a["pk"])
        sy = y + st.hh + 1 + npk * st.rh
        c.setStrokeColor(HexColor("#999999")); c.setLineWidth(0.3 * s)
        a = sc((x, sy)); b = sc((x + w, sy)); c.line(a[0], a[1], b[0], b[1])


def row_center(n, col, xy, st):
    x, y = xy[n]
    for j, a in enumerate(ENT[n]["attributes"]):
        if a["name"] == col:
            return y + st.hh + 1 + j * st.rh + st.rh / 2
    return y + st.hh / 2


# ---------------------------------------------------------------- draw.io export
FRAMES = {}


def drawio_xml(pages):
    out = ['<mxfile host="plms-generator" type="device">']
    for pid, (title, W, H, xy, sizes, routes, rels, st, stubs, isa, notes) in enumerate(pages):
        out.append(f'<diagram id="p{pid}" name="{html.escape(title)}"><mxGraphModel dx="1600" dy="1100" grid="0" gridSize="5" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="{int(W)}" pageHeight="{int(H)}" math="0" shadow="0"><root><mxCell id="0"/><mxCell id="1" parent="0"/>')
        cid = 2
        ids = {}
        for k, (g, fx, fy, fw, fh) in enumerate(FRAMES.get(pid, [])):
            out.append(f'<mxCell id="f{pid}_{k}" value="{html.escape(g)}" style="rounded=0;whiteSpace=wrap;html=1;dashed=1;fillColor={GCOLOR[g]};opacity=35;strokeColor=#888888;align=left;verticalAlign=top;fontStyle=1;fontSize=8;spacingLeft=6;spacingTop=-4;textOpacity=100;" vertex="1" parent="1"><mxGeometry x="{fx:.1f}" y="{fy:.1f}" width="{fw:.1f}" height="{fh:.1f}" as="geometry"/></mxCell>')
        for n, (x, y) in xy.items():
            w, h = sizes[n]
            nid = f"e{pid}_{n}"
            ids[n] = nid
            if n in stubs:
                out.append(f'<mxCell id="{nid}" value="{n}" style="rounded=0;whiteSpace=wrap;html=1;dashed=1;fillColor=#F2F2F2;fontStyle=1;fontSize={st.fs+0.5};fontColor=#555555;" vertex="1" parent="1"><mxGeometry x="{x:.1f}" y="{y:.1f}" width="{w}" height="{h}" as="geometry"/></mxCell>')
                continue
            col = GCOLOR[ENT[n]["group"]]
            out.append(f'<mxCell id="{nid}" value="{n}" style="swimlane;fontStyle=1;startSize={st.hh};horizontal=1;collapsible=0;html=1;fillColor={col};swimlaneFillColor=#FFFFFF;fontSize={st.fs+0.5};spacing=0;" vertex="1" parent="1"><mxGeometry x="{x:.1f}" y="{y:.1f}" width="{w}" height="{h}" as="geometry"/></mxCell>')
            rows = key_marks(ENT[n])
            kw = max(max(stringWidth(r_[0], FONT, st.fs - 1) for r_ in rows), 9)
            nw = name_w(rows, st)
            for j, (k, star, nm, typ) in enumerate(rows):
                ry = st.hh + 1 + j * st.rh
                isp = k.startswith("P")
                kc = "#8B0000" if isp else ("#00408B" if "F" in k[:2] else "#000000")
                for (tx, tw, txt, fs, extra) in [(2, kw + 2, k, st.fs - 1, f"fontColor={kc};" + ("fontStyle=1;" if isp else "")),
                                                 (3 + kw + 1, 6, star, st.fs, ""),
                                                 (3 + kw + 3 + 4, nw + 4, nm, st.fs, "fontStyle=5;" if isp else ""),
                                                 (3 + kw + 3 + 5 + nw + 5, w - (3 + kw + 3 + 5 + nw + 5), typ, st.fs - 0.5, "fontColor=#555555;")]:
                    if not txt:
                        continue
                    out.append(f'<mxCell id="c{pid}_{cid}" value="{html.escape(txt)}" style="text;html=1;align=left;verticalAlign=middle;spacing=0;spacingLeft=0;fontSize={fs};{extra}resizable=0;movable=0;" vertex="1" parent="{nid}"><mxGeometry x="{tx:.1f}" y="{ry:.1f}" width="{tw:.1f}" height="{st.rh}" as="geometry"/></mxCell>')
                    cid += 1
        if isa:
            out.append(f'<mxCell id="isa{pid}" value="d" style="ellipse;whiteSpace=wrap;html=1;fontStyle=1;fontSize=8;" vertex="1" parent="1"><mxGeometry x="{isa[0]-6:.1f}" y="{isa[1]-6:.1f}" width="12" height="12" as="geometry"/></mxCell>')
            ids["__ISA__"] = f"isa{pid}"
        sym = {"one": "ERmandOne", "zero_one": "ERzeroToOne", "zero_many": "ERzeroToMany", "one_many": "ERoneToMany"}
        for i, pts in routes.items():
            if not pts:
                continue
            r = rels[i]
            ck, pk = end_kinds(r)
            sa = "none" if r.get("no_child_end") else sym[ck]
            ea = "none" if r.get("no_parent_end") else sym[pk]
            src, tgt = ids[r["child"]], ids[r["parent"]]
            def rel_pt(n, p):
                if n == "__ISA__":
                    return ""
                x, y = xy[n]; w, h = sizes[n]
                return f"{(p[0]-x)/w:.4f}", f"{(p[1]-y)/h:.4f}"
            sxy = rel_pt(r["child"], pts[0]); txy = rel_pt(r["parent"], pts[-1])
            style = f"edgeStyle=none;rounded=0;html=1;endArrow={ea};startArrow={sa};endFill=0;startFill=0;strokeWidth=0.7;strokeColor=#333333;endSize=7;startSize=7;"
            if sxy:
                style += f"exitX={sxy[0]};exitY={sxy[1]};exitDx=0;exitDy=0;exitPerimeter=0;"
            if txy:
                style += f"entryX={txy[0]};entryY={txy[1]};entryDx=0;entryDy=0;entryPerimeter=0;"
            if r.get("dashed"):
                style += "dashed=1;"
            mid = "".join(f'<mxPoint x="{p[0]:.1f}" y="{p[1]:.1f}"/>' for p in pts[1:-1])
            out.append(f'<mxCell id="r{pid}_{i}" value="" style="{style}" edge="1" parent="1" source="{src}" target="{tgt}"><mxGeometry relative="1" as="geometry"><Array as="points">{mid}</Array></mxGeometry></mxCell>')
        for k, r in enumerate(rels):
            if r["child"] == r["parent"] and r["child"] in xy and r["child"] not in stubs:
                n = r["child"]; x, y = xy[n]; w, h = sizes[n]
                fy = row_center(n, r["fk"], xy, st); py = y + st.hh + st.rh / 2
                ck, pk = end_kinds(r)
                style = f"edgeStyle=none;rounded=0;html=1;endArrow={sym[pk]};startArrow={sym[ck]};endFill=0;startFill=0;strokeWidth=0.7;endSize=7;startSize=7;exitX=1;exitY={(fy-y)/h:.4f};exitPerimeter=0;entryX=1;entryY={(py-y)/h:.4f};entryPerimeter=0;"
                out.append(f'<mxCell id="s{pid}_{k}" value="" style="{style}" edge="1" parent="1" source="{ids[n]}" target="{ids[n]}"><mxGeometry relative="1" as="geometry"><Array as="points"><mxPoint x="{x+w+14:.1f}" y="{fy:.1f}"/><mxPoint x="{x+w+14:.1f}" y="{py:.1f}"/></Array></mxGeometry></mxCell>')
        for j, (tx, ty, tw, th, txt, fs) in enumerate(notes):
            out.append(f'<mxCell id="n{pid}_{j}" value="{html.escape(txt)}" style="text;html=1;align=left;verticalAlign=top;whiteSpace=wrap;fontSize={fs};spacing=2;" vertex="1" parent="1"><mxGeometry x="{tx}" y="{ty}" width="{tw}" height="{th}" as="geometry"/></mxCell>')
        out.append('</root></mxGraphModel></diagram>')
    out.append('</mxfile>')
    return "\n".join(out)


def place_regions(nodes, edges, regions, group_of, span2=(), iters=150000, seed=7):
    """regions: group -> list of cells. Each node stays inside its group's cells."""
    rnd = random.Random(seed)
    pos, occ = {}, {}
    for g, cells in regions.items():
        mem = [n for n in nodes if group_of[n] == g]
        cells = list(cells)
        rnd.shuffle(cells)
        cs = set(cells)
        for n in sorted(mem, key=lambda n: n not in span2):
            if n in span2:
                for (c, r) in cells:
                    if (c, r + 1) in cs and (c, r) not in occ and (c, r + 1) not in occ:
                        pos[n] = (c, r); occ[(c, r)] = n; occ[(c, r + 1)] = n
                        break
                else:
                    raise RuntimeError("no room for " + n)
            else:
                for cell in cells:
                    if cell not in occ:
                        pos[n] = cell; occ[cell] = n
                        break
                else:
                    raise RuntimeError("region too small for " + g)
    adj = defaultdict(list)
    for a, b, w in edges:
        if a != b:
            adj[a].append((b, w)); adj[b].append((a, w))

    def ctr(n):
        c, r = pos[n]
        return (c, r + (0.5 if n in span2 else 0))

    def ncost(n):
        x, y = ctr(n)
        return sum(w * (abs(x - ctr(m)[0]) + 1.15 * abs(y - ctr(m)[1])) for m, w in adj[n])

    for it in range(iters):
        T = 2.0 * (0.01 / 2.0) ** (it / iters)
        n = rnd.choice(nodes)
        cells = regions[group_of[n]]
        tgt = rnd.choice(cells)
        if n in span2:
            t2 = (tgt[0], tgt[1] + 1)
            if t2 not in cells:
                continue
            src = [pos[n], (pos[n][0], pos[n][1] + 1)]
            tg = [tgt, t2]
            if set(tg) & set(src):
                continue
            others = [occ.get(t) for t in tg]
            if any(o in span2 for o in others if o):
                continue
            aff = [n] + [o for o in others if o]
            before = sum(ncost(a) for a in aff)
            old = {a: pos[a] for a in aff}
            for t in src + tg:
                occ.pop(t, None)
            pos[n] = tg[0]; occ[tg[0]] = n; occ[tg[1]] = n
            for o, s_ in zip(others, src):
                if o:
                    pos[o] = s_; occ[s_] = o
            d = sum(ncost(a) for a in aff) - before
            if d > 0 and rnd.random() > math.exp(-d / T):
                for t in src + tg:
                    occ.pop(t, None)
                for a in aff:
                    pos[a] = old[a]; occ[old[a]] = a
                    if a in span2:
                        occ[(old[a][0], old[a][1] + 1)] = a
            continue
        o = occ.get(tgt)
        if o == n or (o in span2):
            continue
        aff = [n] + ([o] if o else [])
        before = sum(ncost(a) for a in aff)
        p0 = pos[n]
        occ.pop(p0, None)
        pos[n] = tgt; occ[tgt] = n
        if o:
            pos[o] = p0; occ[p0] = o
        d = sum(ncost(a) for a in aff) - before
        if d > 0 and rnd.random() > math.exp(-d / T):
            pos[n] = p0; occ[p0] = n
            if o:
                pos[o] = tgt; occ[tgt] = o
            else:
                occ.pop(tgt, None)
    return pos
