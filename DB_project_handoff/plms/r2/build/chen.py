"""PLMS R2 ERD in Elmasri/Navathe (Chen) notation: 1/N/M cardinality ratios and double lines for total participation
(NOTATION=minmax gives the alternative (min,max) version, not used for the hand-in).
Entities = rectangles, relationships = diamonds, attributes = ovals (key underlined,
partial key dashed underline, derived dashed oval, composite oval with parts), weak entities =
double rectangle + double diamond, EER specialization circle 'd' for DEVICE.
Usage: python3 -I chen.py <r2_dir> <build_dir> <out_dir> [seed]
"""
import sys, os, json, math, random, html
from collections import defaultdict
sys.path.insert(0, sys.argv[2])
import erd
from erd import Router, simplify, place, place_regions, GROUPS, GCOLOR, ENT, RELS, M
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.lib.colors import HexColor, black, white
from reportlab.lib.pagesizes import A3, landscape

OUT = sys.argv[3]; os.makedirs(f"{OUT}/data", exist_ok=True)
SEED = int(sys.argv[4]) if len(sys.argv) > 4 else 1
FONT, FONTB, FONTI = "Helvetica", "Helvetica-Bold", "Helvetica-Oblique"
MARGIN = 28  # printable margin on every side of the A3 sheet, in points (about 10 mm)
MM = 72 / 25.4  # points per millimetre
ONLY = [x for x in os.environ.get("ONLY", "").split(",") if x]  # debug: e.g. ONLY=OV,C,I


class ChenRouter(Router):
    """Router whose committed lines also repel lines running beside them (so unrelated parallel lines keep apart
    and do not read as double lines) and whose ports are spread along the entity side (one label per line)."""

    def commit(self, cells):
        for (a, b) in zip(cells, cells[1:]):
            horiz = a[1] == b[1]
            for c_ in (a, b):
                for d_, wgt in ((0, 1.0), (1, 0.45), (2, 0.25), (3, 0.12)):
                    for sg in ((1, -1) if d_ else (1,)):
                        if horiz:
                            self.useH[(c_[0], c_[1] + sg * d_)] += wgt
                        else:
                            self.useV[(c_[0] + sg * d_, c_[1])] += wgt
        for (px_, py_) in (cells[-1], cells[0]):
            for dx in range(-4, 5):
                for dy in range(-4, 5):
                    dd = max(abs(dx), abs(dy))
                    self.port_use[(px_ + dx, py_ + dy)] += (1.0, 0.9, 0.8, 0.6, 0.35)[dd]

    def mark_segment(self, a, b, wgt=1.0):
        """Rasterise a straight (possibly diagonal) line so other routes do not run along it."""
        n = int(max(abs(b[0] - a[0]), abs(b[1] - a[1])) / self.s) + 1
        for j in range(n + 1):
            t = j / n
            gx, gy = self.g(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    w_ = wgt if dx == dy == 0 else wgt * 0.4
                    self.useH[(gx + dx, gy + dy)] += w_
                    self.useV[(gx + dx, gy + dy)] += w_

# ------------------------------------------------------------------ conceptual model
# junction tables whose identity is exactly the pair -> M:N relationship types (attributes on the diamond)
MN = {"LOT_AMENITY": "OFFERS", "VEHICLE_TYPE_RATE": "RATES", "EVENT_ALLOCATION": "ALLOCATED_TO"}
# existence-dependent tables identified by owner + partial key -> weak entity types
WEAK = {"OPERATING_HOURS": ("parking_lot_id", ["weekday"]), "TARIFF_RULE": ("tariff_id", ["from_minute"]),
        "HOLIDAY": ("country_id", ["holiday_date"]), "INVOICE_LINE": ("invoice_id", ["line_no"])}
# multivalued attributes: table -> (owner entity, value column); drawn as double ovals on the owner
MULTI = {"OPERATOR_PHONE": ("PARKING_OPERATOR", "phone_number"), "CUSTOMER_PHONE": ("CUSTOMER", "phone_number"),
         "VIOLATION_PHOTO": ("VIOLATION", "photo_url"), "INCIDENT_PHOTO": ("INCIDENT", "photo_url")}
NOTATION = os.environ.get("NOTATION", "1N")  # "minmax" = (min,max); "1N" = 1/N/M ratios + double lines for total participation
# derived attributes (not stored, SRS BR-05): shown as dashed ovals
DERIVED = {"PARKING_SESSION": ["duration_min", "session_state"], "RESERVATION": ["reservation_state"],
           "MONTHLY_PERMIT": ["is_expired"], "PAYMENT": ["total_amount"], "COUPON": ["times_used"],
           "CORPORATE_ALLOCATION": ["quota_used"], "WAITLIST": ["position"], "TICKET": ["is_lost"], "INVOICE": ["invoice_total"],
           "PARKING_LOT": ["capacity"], "PARKING_LEVEL": ["capacity"], "PARKING_ZONE": ["capacity"],
           "DEVICE": ["last_service_date"], "VIOLATION": ["payment_status"],
           "CASH_DRAWER_SESSION": ["expected_balance"]}
RNAME = {
    ("COUNTRY", "PARKING_OPERATOR", "country_id"): "REGISTERED_IN",
    ("PARKING_OPERATOR", "PARKING_OPERATOR", "head_office_id"): "BRANCH_OF",
    ("CURRENCY", "COUNTRY", "currency_id"): "USES",
    ("CURRENCY", "EXCHANGE_RATE", "from_currency_id"): "CONVERTS_FROM",
    ("CURRENCY", "EXCHANGE_RATE", "to_currency_id"): "CONVERTS_TO",
    ("COUNTRY", "CITY", "country_id"): "HAS_CITY",
    ("CITY", "DISTRICT", "city_id"): "HAS_DISTRICT",
    ("COUNTRY", "TAX", "country_id"): "LEVIES",
    ("PARKING_OPERATOR", "PARKING_LOT", "parking_operator_id"): "RUNS",
    ("RESERVATION", "INVOICE_LINE", "reservation_id"): "BILLS_BOOKING",
    ("DISTRICT", "PARKING_LOT", "district_id"): "LOCATED_IN",
    ("PARKING_LOT", "OPERATING_HOURS", "parking_lot_id"): "OPENS",
    ("PARKING_LOT", "PARKING_LEVEL", "parking_lot_id"): "HAS_LEVEL",
    ("PARKING_LEVEL", "PARKING_ZONE", "parking_level_id"): "HAS_ZONE",
    ("PARKING_ZONE", "PARKING_SPACE", "parking_zone_id"): "HAS_SPACE",
    ("SPACE_TYPE", "PARKING_SPACE", "space_type_id"): "OF_TYPE",
    ("PARKING_LOT", "GATE", "parking_lot_id"): "HAS_GATE",
    ("PARKING_SPACE", "SPACE_BLOCK", "parking_space_id"): "BLOCKS",
    ("PARKING_LOT", "DEVICE", "parking_lot_id"): "INSTALLED_AT",
    ("GATE", "CAMERA", "gate_id"): "WATCHES",
    ("PARKING_SPACE", "EV_CHARGER", "parking_space_id"): "CHARGES_AT",
    ("PARKING_SPACE", "SENSOR", "parking_space_id"): "SENSES",
    ("PARKING_SESSION", "CHARGING_SESSION", "parking_session_id"): "CHARGED_IN",
    ("EV_CHARGER", "CHARGING_SESSION", "device_id"): "SUPPLIES",
    ("CAMERA", "PLATE_RECOGNITION_EVENT", "device_id"): "CAPTURES",
    ("PARKING_SESSION", "PLATE_RECOGNITION_EVENT", "parking_session_id"): "OPENED_BY",
    ("GATE", "GATE_OVERRIDE", "gate_id"): "OVERRIDDEN_AT",
    ("EMPLOYEE", "GATE_OVERRIDE", "employee_id"): "AUTHORIZES",
    ("PARKING_SESSION", "GATE_OVERRIDE", "parking_session_id"): "OVERRIDE_FOR",
    ("DEVICE", "MAINTENANCE_TASK", "device_id"): "REPAIRS",
    ("PARKING_SPACE", "MAINTENANCE_TASK", "parking_space_id"): "FIXES",
    ("MAINTENANCE_TASK", "MAINTENANCE_LOG", "maintenance_task_id"): "LOGGED_IN",
    ("EMPLOYEE", "MAINTENANCE_LOG", "employee_id"): "PERFORMS",
    ("COUNTRY", "CORPORATE_ACCOUNT", "country_id"): "INCORPORATED_IN",
    ("CORPORATE_ACCOUNT", "CORPORATE_ALLOCATION", "corporate_account_id"): "HOLDS",
    ("PARKING_LOT", "CORPORATE_ALLOCATION", "parking_lot_id"): "ALLOCATES",
    ("EMPLOYEE", "EMPLOYEE", "supervisor_id"): "SUPERVISES",
    ("PARKING_LOT", "EMPLOYEE", "parking_lot_id"): "WORKS_AT",
    ("EMPLOYEE", "EMPLOYEE_SHIFT", "employee_id"): "ASSIGNED",
    ("SHIFT", "EMPLOYEE_SHIFT", "shift_id"): "COVERS",
    ("VEHICLE", "BLACKLIST", "vehicle_id"): "BANS_VEHICLE",
    ("CUSTOMER", "BLACKLIST", "customer_id"): "BANS_CUSTOMER",
    ("EMPLOYEE", "BLACKLIST", "employee_id"): "BLACKLISTS",
    ("EMPLOYEE", "USER_ACCOUNT", "employee_id"): "STAFF_LOGIN",
    ("CUSTOMER", "USER_ACCOUNT", "customer_id"): "CUSTOMER_LOGIN",
    ("VEHICLE_TYPE", "VEHICLE_MODEL", "vehicle_type_id"): "CATEGORIZES",
    ("VEHICLE_MODEL", "VEHICLE", "vehicle_model_id"): "OF_MODEL",
    ("COUNTRY", "VEHICLE", "country_id"): "PLATED_IN",
    ("CUSTOMER", "CUSTOMER_VEHICLE", "customer_id"): "OWNS",
    ("VEHICLE", "CUSTOMER_VEHICLE", "vehicle_id"): "OWNED_AS",
    ("VEHICLE", "PARKING_SESSION", "vehicle_id"): "PARKS",
    ("PARKING_SPACE", "PARKING_SESSION", "parking_space_id"): "OCCUPIES",
    ("TARIFF", "PARKING_SESSION", "tariff_id"): "PRICED_BY",
    ("RESERVATION", "PARKING_SESSION", "reservation_id"): "FULFILS",
    ("MONTHLY_PERMIT", "PARKING_SESSION", "monthly_permit_id"): "USES_PERMIT",
    ("PARKING_SESSION", "TICKET", "parking_session_id"): "ISSUES",
    ("TICKET", "LOST_TICKET_REPORT", "ticket_id"): "REPORTS_LOSS",
    ("EMPLOYEE", "LOST_TICKET_REPORT", "employee_id"): "VERIFIES",
    ("PARKING_SESSION", "VALET_REQUEST", "parking_session_id"): "REQUESTS",
    ("EMPLOYEE", "VALET_REQUEST", "employee_id"): "HANDLES",
    ("PARKING_SPACE", "SPACE_OCCUPANCY_LOG", "parking_space_id"): "TRACKS",
    ("SENSOR", "SPACE_OCCUPANCY_LOG", "device_id"): "DETECTS",
    ("PARKING_ZONE", "TARIFF", "parking_zone_id"): "PRICES",
    ("TARIFF", "TARIFF_RULE", "tariff_id"): "HAS_BAND",
    ("TARIFF", "PEAK_PERIOD", "tariff_id"): "HAS_PEAK",
    ("COUNTRY", "HOLIDAY", "country_id"): "OBSERVES",
    ("DISCOUNT", "COUPON", "discount_id"): "REDEEMS",
    ("PARKING_LOT", "MERCHANT", "parking_lot_id"): "PARTNERS",
    ("MERCHANT", "VALIDATION_VOUCHER", "merchant_id"): "VALIDATES",
    ("PARKING_SESSION", "VALIDATION_VOUCHER", "parking_session_id"): "APPLIED_TO",
    ("CUSTOMER", "RESERVATION", "customer_id"): "BOOKS",
    ("PARKING_SPACE", "RESERVATION", "parking_space_id"): "RESERVES",
    ("VEHICLE", "RESERVATION", "vehicle_id"): "BOOKED_FOR",
    ("PARKING_LOT", "SUBSCRIPTION_PLAN", "parking_lot_id"): "OFFERS_PLAN",
    ("SUBSCRIPTION_PLAN", "MONTHLY_PERMIT", "subscription_plan_id"): "UNDER_PLAN",
    ("CUSTOMER", "MONTHLY_PERMIT", "customer_id"): "HOLDS_PERMIT",
    ("CORPORATE_ACCOUNT", "MONTHLY_PERMIT", "corporate_account_id"): "SPONSORS",
    ("MONTHLY_PERMIT", "PERMIT_VEHICLE", "monthly_permit_id"): "LISTS",
    ("VEHICLE", "PERMIT_VEHICLE", "vehicle_id"): "PERMITTED",
    ("MONTHLY_PERMIT", "ACCESS_CREDENTIAL", "monthly_permit_id"): "GRANTS",
    ("ACCESS_CREDENTIAL", "ACCESS_CREDENTIAL", "replaces_credential_id"): "REPLACES",
    ("SUBSCRIPTION_PLAN", "WAITLIST", "subscription_plan_id"): "QUEUES",
    ("CUSTOMER", "WAITLIST", "customer_id"): "WAITS_FOR",
    ("PARKING_SESSION", "PAYMENT", "parking_session_id"): "SETTLES",
    ("RESERVATION", "PAYMENT", "reservation_id"): "PAYS_BOOKING",
    ("MONTHLY_PERMIT", "PAYMENT", "monthly_permit_id"): "PAYS_PERMIT",
    ("VIOLATION", "PAYMENT", "violation_id"): "PAYS_FINE",
    ("TAX", "PAYMENT", "tax_id"): "TAXED_BY",
    ("COUPON", "PAYMENT", "coupon_id"): "USES_COUPON",
    ("DISCOUNT", "PAYMENT", "discount_id"): "GETS",
    ("PAYMENT_KIOSK", "PAYMENT", "device_id"): "PAID_AT",
    ("CASH_DRAWER_SESSION", "PAYMENT", "cash_drawer_session_id"): "TAKES_CASH",
    ("PAYMENT", "PAYMENT_TRANSACTION", "payment_id"): "ATTEMPTS",
    ("CUSTOMER", "INVOICE", "customer_id"): "BILLS",
    ("CORPORATE_ACCOUNT", "INVOICE", "corporate_account_id"): "BILLS_COMPANY",
    ("INVOICE", "INVOICE_LINE", "invoice_id"): "CONTAINS",
    ("PARKING_SESSION", "INVOICE_LINE", "parking_session_id"): "BILLS_STAY",
    ("MONTHLY_PERMIT", "INVOICE_LINE", "monthly_permit_id"): "BILLS_MONTH",
    ("CORPORATE_ALLOCATION", "INVOICE_LINE", "corporate_allocation_id"): "BILLS_ALLOCATION",
    ("PAYMENT", "REFUND", "payment_id"): "REFUNDS",
    ("EMPLOYEE", "REFUND", "employee_id"): "APPROVES",
    ("GATE", "CASH_DRAWER_SESSION", "gate_id"): "DRAWER_AT",
    ("EMPLOYEE", "CASH_DRAWER_SESSION", "cashier_id"): "OPERATES",
    ("EMPLOYEE", "CASH_DRAWER_SESSION", "reconciled_by_id"): "RECONCILES",
    ("PAYMENT_KIOSK", "CASH_COLLECTION", "device_id"): "EMPTIED_IN",
    ("EMPLOYEE", "CASH_COLLECTION", "employee_id"): "COLLECTS",
    ("VIOLATION_TYPE", "VIOLATION", "violation_type_id"): "CLASSIFIES",
    ("VEHICLE", "VIOLATION", "vehicle_id"): "COMMITS",
    ("PARKING_LOT", "VIOLATION", "parking_lot_id"): "OCCURS_AT",
    ("EMPLOYEE", "VIOLATION", "employee_id"): "ISSUES_FINE",
    ("INCIDENT_TYPE", "INCIDENT", "incident_type_id"): "TYPED_AS",
    ("PARKING_LOT", "INCIDENT", "parking_lot_id"): "HAPPENS_AT",
    ("EMPLOYEE", "INCIDENT", "employee_id"): "RECORDS",
    ("VEHICLE", "INCIDENT", "vehicle_id"): "INVOLVES",
    ("RESERVATION", "NOTIFICATION", "reservation_id"): "ALERTS_BOOKING",
    ("MONTHLY_PERMIT", "NOTIFICATION", "monthly_permit_id"): "ALERTS_PERMIT",
    ("VIOLATION", "NOTIFICATION", "violation_id"): "ALERTS_FINE",
    ("USER_ACCOUNT", "AUDIT_LOG", "user_account_id"): "AUDITS",
}
ROLES = {  # (parent role, child role) for recursive / repeated pairs
    ("PARKING_OPERATOR", "PARKING_OPERATOR", "head_office_id"): ("Head office", "Branch"),
    ("EMPLOYEE", "EMPLOYEE", "supervisor_id"): ("Supervisor", "Supervisee"),
    ("ACCESS_CREDENTIAL", "ACCESS_CREDENTIAL", "replaces_credential_id"): ("Original", "Replacement"),
    ("CURRENCY", "EXCHANGE_RATE", "from_currency_id"): ("From", None),
    ("CURRENCY", "EXCHANGE_RATE", "to_currency_id"): ("To", None),
    ("EMPLOYEE", "CASH_DRAWER_SESSION", "cashier_id"): ("Cashier", None),
    ("EMPLOYEE", "CASH_DRAWER_SESSION", "reconciled_by_id"): ("Reconciler", None),
}
SUBS = ["CAMERA", "PAYMENT_KIOSK", "EV_CHARGER", "SENSOR"]


def ent_attrs(n):
    e = ENT[n]
    out = []
    names = [a["name"] for a in e["attributes"]]
    for a in e["attributes"]:
        if a["fk"]:
            continue  # FKs are relationships in the ER model; subtypes inherit the key
        if n in WEAK and a["name"] in WEAK[n][1]:
            out.append([a["name"], "partial"])
        elif a["pk"] or a["unique"]:  # every single-attribute key is underlined (L3 p15, Elmasri Fig 3.7)
            out.append([a["name"], "key"])
        else:
            out.append([a["name"], "attr"])
    if "first_name" in names and "last_name" in names:
        i = [x[0] for x in out].index("first_name")
        out = [x for x in out if x[0] not in ("first_name", "last_name")]
        out.insert(i, ["full_name", "composite", ["first_name", "last_name"]])
    for t, (owner, col) in MULTI.items():
        if owner == n:
            out.append([col, "multi"])
    for d in DERIVED.get(n, []):
        out.append([d, "derived"])
    return out


def build_concept():
    ents = [e["name"] for e in M["entities"] if e["name"] not in MN and e["name"] not in MULTI]
    rels = []
    for r in RELS:
        if r["kind"] == "ISA" or r["child"] in MN or r["child"] in MULTI:
            continue
        key = (r["parent"], r["child"], r["fk"])
        nm = RNAME[key]
        pr, cr = ROLES.get(key, (None, None))
        ccard = "(1,1)" if r["parent_min"] == 1 else "(0,1)"
        pcard = "(%d,%s)" % (r["child_min"], "1" if r["child_max"] == 1 else "N")
        ident = r["child"] in WEAK and WEAK[r["child"]][0] == r["fk"]
        rels.append(dict(name=nm, ends=[(r["parent"], pcard, pr), (r["child"], ccard, cr)], ident=ident,
                         attrs=[], mn=False, group=ENT[r["child"]]["group"], trace=r["trace"]))
    for t, nm in MN.items():
        e = ENT[t]
        fks = [a for a in e["attributes"] if a["fk"]]
        ends = [(a["fk"], "(0,N)", None) for a in fks]
        attrs = [[a["name"], "attr"] for a in e["attributes"] if not a["fk"] and not a["pk"]]
        rels.append(dict(name=nm, ends=ends, ident=False, attrs=attrs, mn=True, group=e["group"], table=t, trace=e["trace"]))
    for r in rels:  # total participation flags (min = 1), used by the 1/N notation
        r["total"] = [c[1].startswith("(1,") for c in r["ends"]]
    if NOTATION == "1N":
        for r in rels:
            if r["mn"]:
                r["ends"] = [(e[0], "MN"[j % 2], e[2]) for j, e in enumerate(r["ends"])]
            else:
                mx = [c[1].strip("()").split(",")[1] for c in r["ends"]]
                r["ends"] = [(r["ends"][0][0], mx[1], r["ends"][0][2]), (r["ends"][1][0], mx[0], r["ends"][1][2])]
    return ents, rels


ENTS, CRELS = build_concept()
assert len({r["name"] for r in CRELS}) == len(CRELS), "duplicate relationship names"


# ------------------------------------------------------------------ geometry of a node (cluster)
class St:
    def __init__(self, fe, fa, fr, fc, oh, pitch):
        self.fe, self.fa, self.fr, self.fc, self.oh, self.pitch = fe, fa, fr, fc, oh, pitch


def tw(t, f, s):
    return stringWidth(t, f, s)


def diamond_size(label, st, ident=False):
    w = tw(label, FONTB, st.fr) * 1.18 + 26 + (6 if ident else 0)
    h = st.fr * 2.2 + 16 + (4 if ident else 0)
    return math.ceil(w), math.ceil(h)


def make_node(kind, label, attrs, st, ident=False, hub=0):
    """kind: entity, weak, stub, mn (diamond with attribute ovals). Coordinates relative to node top-left.
    hub = number of relationship lines at a busy entity: its attributes all go on the left so that the top,
    bottom and right sides stay free, and the rectangle grows so every line gets its own port and label."""
    if kind == "mn":
        cw, ch = diamond_size(label, st)
    else:
        cw = max(tw(label, FONTB, st.fe) + 18, 64)
        ch = st.fe + 14
        if kind == "weak":
            cw += 6; ch += 6
        if hub:
            cw = max(cw, 16 * math.ceil(hub * 0.42) + 20)
            ch = max(ch, 14 * math.ceil(hub * 0.2) + 14)
    ovals = []
    if kind == "stub" or not attrs:
        return dict(kind=kind, label=label, w=math.ceil(cw), h=math.ceil(ch), core=(0, 0, cw, ch), ovals=[], links=[],
                    blocks=[(0, 0, cw, ch)], free_sides={"L", "R", "T", "B"}, ident=ident)
    n = len(attrs)
    left = attrs[:math.ceil(n / 2)] if not hub else list(attrs)
    right = attrs[math.ceil(n / 2):] if not hub else []
    # composites always on the left side so their parts can sit in an outer column
    comp = [a for a in right if a[1] == "composite"]
    for a in comp:
        right.remove(a); left.append(a)
    ow = lambda a: math.ceil(tw(a[0], FONTB if a[1] == "key" else FONT, st.fa) + 16)
    pitch = st.pitch
    parts = []
    for a in left:
        if a[1] == "composite":
            parts += a[2]
    lw = max([ow(a) for a in left] or [0])
    rw = max([ow(a) for a in right] or [0])
    pw = max([math.ceil(tw(p, FONT, st.fa) + 16) for p in parts] or [0])
    gap_core = 22
    gap_out = 14
    hl, hr = len(left) * pitch, len(right) * pitch
    H = max(hl, hr, ch + 8, len(parts) * pitch)
    x_out = 0
    x_left = (pw + gap_out) if parts else 0
    x_core = x_left + lw + gap_core
    x_right = x_core + cw + gap_core
    W = x_right + (rw if right else -gap_core)
    cy = H / 2
    core = (x_core, cy - ch / 2, cw, ch)
    links = []
    y0 = cy - hl / 2
    comp_idx = []
    for j, a in enumerate(left):
        w = ow(a)
        oy = y0 + j * pitch + (pitch - st.oh) / 2
        ovals.append((x_left + lw - w, oy, w, st.oh, a[0], a[1]))
        links.append((len(ovals) - 1, "core"))
        if a[1] == "composite":
            comp_idx.append((len(ovals) - 1, a[2]))
    y0 = cy - hr / 2
    for j, a in enumerate(right):
        w = ow(a)
        oy = y0 + j * pitch + (pitch - st.oh) / 2
        ovals.append((x_right, oy, w, st.oh, a[0], a[1]))
        links.append((len(ovals) - 1, "core"))
    for ci, plist in comp_idx:
        cyy = ovals[ci][1] + st.oh / 2
        py0 = cyy - len(plist) * pitch / 2
        py0 = max(0, min(H - len(plist) * pitch, py0))
        for j, p in enumerate(plist):
            w = math.ceil(tw(p, FONT, st.fa) + 16)
            ovals.append((x_out + pw - w, py0 + j * pitch + (pitch - st.oh) / 2, w, st.oh, p, "part"))
            links.append((len(ovals) - 1, ci))
    blocks = [core]
    if left:
        ys = [o[1] for o in ovals[:len(left)]]
        blocks.append((0, min(ys) - 2, x_core - 6, max(ys) + st.oh + 4 - min(ys)))
    if right:
        rr = ovals[len(left):len(left) + len(right)]
        ys = [o[1] for o in rr]
        blocks.append((x_core + cw + 6, min(ys) - 2, W - (x_core + cw + 6), max(ys) + st.oh + 4 - min(ys)))
    if parts:
        pp = [o for o in ovals if o[5] == "part"]
        ys = [o[1] for o in pp]
        blocks.append((0, min(ys) - 2, x_core - 6, max(ys) + st.oh + 4 - min(ys)))
    free = {"T", "B"}
    if not left and not parts:
        free.add("L")
    if not right:
        free.add("R")
    if kind == "mn":
        free = {"T", "B"} | ({"L"} if not left else set()) | ({"R"} if not right else set())
    return dict(kind=kind, label=label, w=math.ceil(W), h=math.ceil(H), core=core, ovals=ovals, links=links,
                blocks=blocks, free_sides=free, ident=ident)


# ------------------------------------------------------------------ page builder
def diamond_pts(b):
    x, y, w, h = b
    return {"L": (x, y + h / 2), "R": (x + w, y + h / 2), "T": (x + w / 2, y), "B": (x + w / 2, y + h)}


def overlaps(b, boxes, m):
    x, y, w, h = b
    for (X, Y, W, H) in boxes:
        if x < X + W + m and X < x + w + m and y < Y + H + m and Y < y + h + m:
            return True
    return False


def layout_cells(pos, nodes, x0, y0, gx, gy, min_w=40, min_h=30):
    cols = max(c for c, r in pos.values()) + 1
    rows = max(r for c, r in pos.values()) + 1
    cw = [max([nodes[n]["w"] for n in pos if pos[n][0] == c] or [min_w]) + gx for c in range(cols)]
    rh = [max([nodes[n]["h"] for n in pos if pos[n][1] == r] or [min_h]) + gy for r in range(rows)]
    xs = [x0 + sum(cw[:c]) for c in range(cols)]
    ys = [y0 + sum(rh[:r]) for r in range(rows)]
    xy = {}
    for n, (c, r) in pos.items():
        xy[n] = (xs[c] + (cw[c] - nodes[n]["w"]) / 2, ys[r] + (rh[r] - nodes[n]["h"]) / 2)
    return xy, x0 + sum(cw), y0 + sum(rh), (xs, cw, ys, rh)


def seg_hits_box(a, b, box, m=1.0):
    x, y, w, h = box
    x0, y0, x1, y1 = x - m, y - m, x + w + m, y + h + m
    t0, t1 = 0.0, 1.0
    dx, dy = b[0] - a[0], b[1] - a[1]
    for p, q in ((-dx, a[0] - x0), (dx, x1 - a[0]), (-dy, a[1] - y0), (dy, y1 - a[1])):
        if p == 0:
            if q < 0:
                return False
        else:
            t = q / p
            if p < 0:
                t0 = max(t0, t)
            else:
                t1 = min(t1, t)
    return t0 < t1 - 1e-9


def clip_rect(b, frm):
    x, y, w, h = b
    cx, cy = x + w / 2, y + h / 2
    dx, dy = frm[0] - cx, frm[1] - cy
    if dx == 0 and dy == 0:
        return (cx, cy)
    t = min((w / 2) / abs(dx) if dx else 1e9, (h / 2) / abs(dy) if dy else 1e9)
    return (cx + dx * t, cy + dy * t)


def clip_diamond(b, frm):
    x, y, w, h = b
    cx, cy = x + w / 2, y + h / 2
    dx, dy = frm[0] - cx, frm[1] - cy
    if dx == 0 and dy == 0:
        return (cx, cy)
    t = 1.0 / (abs(dx) / (w / 2) + abs(dy) / (h / 2))
    return (cx + dx * t, cy + dy * t)


def ctr_of(b):
    return (b[0] + b[2] / 2, b[1] + b[3] / 2)


def pt_seg_dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    if L2 == 0:
        return math.hypot(p[0] - a[0], p[1] - a[1])
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def par_overlap(a1, b1, a2, b2, minsep):
    """Length of segment 1 that runs beside segment 2 (directions within ~20 degrees, closer than minsep)."""
    if (max(a1[0], b1[0]) + minsep < min(a2[0], b2[0]) or max(a2[0], b2[0]) + minsep < min(a1[0], b1[0]) or
            max(a1[1], b1[1]) + minsep < min(a2[1], b2[1]) or max(a2[1], b2[1]) + minsep < min(a1[1], b1[1])):
        return 0.0
    d1 = (b1[0] - a1[0], b1[1] - a1[1]); d2 = (b2[0] - a2[0], b2[1] - a2[1])
    L1, L2 = math.hypot(*d1), math.hypot(*d2)
    if L1 < 2 or L2 < 2 or abs(d1[0] * d2[0] + d1[1] * d2[1]) / (L1 * L2) < 0.94:
        return 0.0
    n = max(2, int(L1 / 3))
    hit = sum(1 for j in range(n + 1) if pt_seg_dist((a1[0] + d1[0] * j / n, a1[1] + d1[1] * j / n), a2, b2) < minsep)
    return L1 * hit / (n + 1)


def parallel_conflicts(lines, minsep, min_len):
    """lines: list of (owner, polyline). Pairs of segments of different owners that run side by side
    closer than minsep over more than min_len (they would print like one double line)."""
    segs = [(o, a, b) for o, pts in lines for a, b in zip(pts, pts[1:])]
    out = []
    for x in range(len(segs)):
        for y in range(x + 1, len(segs)):
            if segs[x][0] == segs[y][0]:
                continue
            ov = min(par_overlap(segs[x][1], segs[x][2], segs[y][1], segs[y][2], minsep),
                     par_overlap(segs[y][1], segs[y][2], segs[x][1], segs[x][2], minsep))
            if ov > min_len:
                out.append((segs[x][0], segs[y][0], round(ov, 1)))
    return out


ISA_R = 9


def isa_geometry(abs_core, c, ends):
    out = []
    for en in ends:
        q = clip_rect(abs_core[en], c)
        dx, dy = q[0] - c[0], q[1] - c[1]
        L = math.hypot(dx, dy) or 1
        out.append((en, [(c[0] + dx / L * ISA_R, c[1] + dy / L * ISA_R), q]))
    return out


def place_isa(abs_core, obstacles, occupied, subs, W, H):
    """Circle of the DEVICE specialization: one trunk to DEVICE, one straight branch to each subclass.
    Chosen to cross nothing, keep the branches well apart in angle and stay short."""
    S = abs_core["DEVICE"]
    cS = ctr_of(S)
    ends = ["DEVICE"] + list(subs)
    best = None
    tops = [abs_core[e][1] for e in subs]
    if min(tops) > S[1] + S[3] + 70:
        # group page: subclasses in the row below DEVICE. Trunk straight down to the circle, then one
        # line per subclass fanning out from the circle and dropping vertically into the subclass.
        span = int(min(tops) - S[1] - S[3] - 50)
        mid = max(22, int(span * 0.4))
        for d in sorted(range(22, span, 4), key=lambda v: abs(v - mid)):
            c = (cS[0], S[1] + S[3] + d + ISA_R)
            bx = (c[0] - ISA_R, c[1] - ISA_R, 2 * ISA_R, 2 * ISA_R)
            if overlaps(bx, occupied, 8):
                continue
            geo = [("DEVICE", [(c[0], c[1] - ISA_R), (c[0], S[1] + S[3])])]
            for en in subs:
                E = abs_core[en]
                ex = E[0] + E[2] / 2
                py = E[1] - 28
                if abs(ex - c[0]) < 2:
                    geo.append((en, [(c[0], c[1] + ISA_R), (c[0], E[1])]))
                    continue
                dx, dy = ex - c[0], py - c[1]
                L = math.hypot(dx, dy)
                geo.append((en, [(c[0] + dx / L * ISA_R, c[1] + dy / L * ISA_R), (ex, py), (ex, E[1])]))
            cross = sum(1 for en, pl in geo for p_, q_ in zip(pl, pl[1:]) for kk, o in obstacles.items()
                        if kk != (en, 0) and kk != ("DEVICE", 0) and seg_hits_box(p_, q_, o, 3))
            if cross == 0:
                return bx, geo
    for side in "TBLR":
        for off in range(28, 170, 8):
            for shift in (0, -20, 20, -40, 40, -70, 70):
                if side == "T":
                    c = (cS[0] + shift, S[1] - off)
                elif side == "B":
                    c = (cS[0] + shift, S[1] + S[3] + off)
                elif side == "L":
                    c = (S[0] - off, cS[1] + shift * 0.5)
                else:
                    c = (S[0] + S[2] + off, cS[1] + shift * 0.5)
                bx = (c[0] - ISA_R, c[1] - ISA_R, 2 * ISA_R, 2 * ISA_R)
                if not (4 < bx[0] and bx[0] + bx[2] < W - 4 and 60 < bx[1] and bx[1] + bx[3] < H - 4) or overlaps(bx, occupied, 14):
                    continue
                geo = isa_geometry(abs_core, c, ends)
                cross = 0
                for en, (p, q) in geo:
                    for kk, o in obstacles.items():
                        if kk == (en, 0):
                            continue
                        if seg_hits_box(p, q, o, 3):
                            cross += 1
                angs = sorted(math.atan2(q[1] - c[1], q[0] - c[0]) for en, (p, q) in geo)
                gaps = [b_ - a_ for a_, b_ in zip(angs, angs[1:])] + [angs[0] + 2 * math.pi - angs[-1]]
                L = sum(math.hypot(q[0] - p[0], q[1] - p[1]) for en, (p, q) in geo)
                trunk = geo[0][1]
                cost = cross * 1500 + L + max(0.0, 0.5 - min(gaps)) * 1500 + abs(shift) * 0.6 + \
                    (0 if abs(trunk[0][0] - trunk[1][0]) < 1 or abs(trunk[0][1] - trunk[1][1]) < 1 else 40)
                if best is None or cost < best[0]:
                    best = (cost, bx, geo)
    if best is None:
        raise RuntimeError("no room for the specialization circle")
    return best[1], best[2]


def corridor(p, q, r=5, step=7):
    n = max(1, int(math.hypot(q[0] - p[0], q[1] - p[1]) / step))
    return [(p[0] + (q[0] - p[0]) * j / n - r, p[1] + (q[1] - p[1]) * j / n - r, 2 * r, 2 * r) for j in range(n + 1)]


def build_page(nodes, rels, xy, W, H, st, isa_sub, seed, label_cards=True, straight=False, extra_occ=(), minsep=12.0):
    """nodes: id -> node dict; xy: id -> top-left. rels: list of dict(name, ends, ident, mn, node_id?)
    Places the specialization circle and the 1:N diamonds, routes all lines, places the ratio/role labels."""
    rnd = random.Random(seed)
    abs_core = {n: (xy[n][0] + nodes[n]["core"][0], xy[n][1] + nodes[n]["core"][1], nodes[n]["core"][2], nodes[n]["core"][3]) for n in nodes}
    obstacles = {}
    for n in nodes:
        for k, b in enumerate(nodes[n]["blocks"]):
            obstacles[(n, k)] = (xy[n][0] + b[0], xy[n][1] + b[1], b[2], b[3])
    occupied = list(obstacles.values()) + list(extra_occ)
    # ---- EER specialization first, so diamonds and lines keep out of it
    isa, isa_lines, isa_corr = None, [], []
    if isa_sub:
        isa, isa_lines = place_isa(abs_core, obstacles, occupied, isa_sub, W, H)
        occupied.append(isa); obstacles[("isa",)] = isa
        for en, pl in isa_lines:
            for p, q in zip(pl, pl[1:]):
                occupied += corridor(p, q)
                isa_corr += corridor(p, q)
    dia = {}
    rec_geo = {}
    # straight segments already fixed (M:N nodes, specialization): new straight lines should not run beside them
    fixed_segs = []
    def eclip(n, frm):
        return clip_diamond(abs_core[n], frm) if nodes[n]["kind"] == "mn" else clip_rect(abs_core[n], frm)

    if straight:
        for i, r in enumerate(rels):
            if r.get("node"):
                nc = ctr_of(abs_core[r["node"]])
                for (en, _, _) in r["ends"]:
                    fixed_segs.append((i, eclip(r["node"], ctr_of(abs_core[en])), eclip(en, nc)))
        for en, pl in isa_lines:
            for p, q in zip(pl, pl[1:]):
                fixed_segs.append(("isa", p, q))

    def par_cost(i, segs):
        tot = 0.0
        for (a1, b1) in segs:
            for (o, a2, b2) in fixed_segs:
                if o == i:
                    continue
                ov = par_overlap(a1, b1, a2, b2, minsep)
                if ov > 6:
                    tot += ov
        return tot

    # ---- place diamonds of binary 1:N/1:1 relationships
    order = sorted(range(len(rels)), key=lambda i: 0 if rels[i]["ends"][0][0] == rels[i]["ends"][1][0] else 1)

    def place_one(i):
        r = rels[i]
        a, b = r["ends"][0][0], r["ends"][1][0]
        dw, dh = diamond_size(r["name"], st, r["ident"])
        A, B = abs_core[a], abs_core[b]
        ac = (A[0] + A[2] / 2, A[1] + A[3] / 2); bc = (B[0] + B[2] / 2, B[1] + B[3] / 2)
        if a == b:
            cands = [(ac[0], A[1] - dh / 2 - 34), (ac[0], A[1] + A[3] + dh / 2 + 34), (ac[0] + A[2] / 2 + dw / 2 + 30, ac[1] - 40)]
            pref = cands
        else:
            mid = ((ac[0] + bc[0]) / 2, (ac[1] + bc[1]) / 2)
            pref = [(bc[0], ac[1]), (ac[0], bc[1]), mid, (mid[0], ac[1]), (mid[0], bc[1]), (ac[0], mid[1]), (bc[0], mid[1])]
            if NEAR_LINE:
                pref = [(ac[0] + (bc[0] - ac[0]) * t, ac[1] + (bc[1] - ac[1]) * t) for t in (0.5, 0.42, 0.58, 0.34, 0.66, 0.26, 0.74)] + [(bc[0], ac[1]), (ac[0], bc[1])]
        placed = None
        if straight and a == b:
            # recursive relationship: diamond off one corner; one role line enters the top/bottom edge,
            # the other role line enters the side edge, so the two roles never share an edge
            x, y, w, h = A
            others = [v for kk, v in obstacles.items() if kk != (a, 0) and kk != ("dia", i)]
            best = None
            for sx in (1, -1):
                for sy in (-1, 1):
                    for gap in (14, 22, 32, 44):
                        xa = x + w / 2 + sx * (w / 2 - min(w * 0.25, 18))
                        cx = x + w + gap if sx > 0 else x - gap
                        cx = max(cx, xa + dw / 2 + 8) if sx > 0 else min(cx, xa - dw / 2 - 8)
                        cy = y - gap - dh / 2 if sy < 0 else y + h + gap + dh / 2
                        bx = (cx - dw / 2, cy - dh / 2, dw, dh)
                        if not (0 < bx[0] and bx[0] + dw < W and 0 < bx[1] and bx[1] + dh < H) or overlaps(bx, occupied, 6):
                            continue
                        L1 = [(cx - sx * dw / 2, cy), (xa, cy), (xa, y if sy < 0 else y + h)]
                        L2 = [(cx, cy - sy * dh / 2), (cx, y + h / 2), (x + w if sx > 0 else x, y + h / 2)]
                        cross = sum(1 for o in others for pl in (L1, L2) for p_, q_ in zip(pl, pl[1:]) if seg_hits_box(p_, q_, o, -1))
                        cost = cross * 400 + gap
                        if best is None or cost < best[0]:
                            best = (cost, bx, (L1, L2))
            if best:
                rec_geo[i] = best[2]
                return best[1]
        if straight and a != b:
            pref = []
            others = [v for kk, v in obstacles.items() if kk[0] not in (a, b) and kk != ("dia", i)]
            best = None
            for rad in [0] + list(range(6, 260, 6)):
                nk = 1 if rad == 0 else max(8, rad // 3)
                for k2 in range(nk):
                    ang = 2 * math.pi * k2 / nk
                    cx, cy = ac[0] + (bc[0] - ac[0]) / 2 + rad * math.cos(ang), ac[1] + (bc[1] - ac[1]) / 2 + rad * 0.7 * math.sin(ang)
                    bx = (cx - dw / 2, cy - dh / 2, dw, dh)
                    if not (0 < bx[0] and bx[0] + dw < W and 0 < bx[1] and bx[1] + dh < H) or overlaps(bx, occupied, 6):
                        continue
                    cost = rad * 2
                    if best is not None and cost >= best[0]:
                        continue
                    cost += 400 * sum(1 for o in others if seg_hits_box(ac, (cx, cy), o) or seg_hits_box(bc, (cx, cy), o))
                    if best is not None and cost >= best[0]:
                        continue
                    cost += 6 * par_cost(i, [(eclip(a, (cx, cy)), (cx, cy)), ((cx, cy), eclip(b, (cx, cy)))])
                    if best is None or cost < best[0]:
                        best = (cost, bx)
                if best and best[0] < rad * 2 + 1:
                    break
            if best:
                placed = best[1]
        for (cx, cy) in pref:
            bx = (cx - dw / 2, cy - dh / 2, dw, dh)
            if 0 < bx[0] and bx[0] + dw < W and 0 < bx[1] and bx[1] + dh < H and not overlaps(bx, occupied, 14):
                placed = bx; break
        if not placed:
            base = pref[2] if a != b and len(pref) > 2 else (pref[0] if pref else ((ac[0] + bc[0]) / 2, (ac[1] + bc[1]) / 2))
            best = None
            for rad in range(8, 700, 8):
                for k in range(max(8, rad // 4)):
                    ang = 2 * math.pi * k / max(8, rad // 4)
                    cx, cy = base[0] + rad * math.cos(ang), base[1] + rad * 0.8 * math.sin(ang)
                    bx = (cx - dw / 2, cy - dh / 2, dw, dh)
                    if 0 < bx[0] and bx[0] + dw < W and 0 < bx[1] and bx[1] + dh < H and not overlaps(bx, occupied, 14):
                        d = math.hypot(cx - ac[0], cy - ac[1]) + math.hypot(cx - bc[0], cy - bc[1])
                        if NEAR_LINE:
                            d += 0.5 * rad
                        if best is None or d < best[0]:
                            best = (d, bx)
                if best:
                    break
            placed = best[1] if best else (base[0] - dw / 2, base[1] - dh / 2, dw, dh)
        return placed

    def add_dia(i, bx):
        dia[i] = bx
        occupied.append(bx)
        obstacles[("dia", i)] = bx
        if straight:
            if i in rec_geo:
                for pl in rec_geo[i]:
                    for p_, q_ in zip(pl, pl[1:]):
                        fixed_segs.append((i, p_, q_))
            else:
                c = ctr_of(bx)
                for (en, _, _) in rels[i]["ends"]:
                    ec = ctr_of(abs_core[en])
                    fixed_segs.append((i, clip_diamond(bx, ec), eclip(en, c)))

    def drop_dia(i):
        bx = dia.pop(i)
        occupied.remove(bx)
        obstacles.pop(("dia", i), None)
        fixed_segs[:] = [f for f in fixed_segs if f[0] != i]
        rec_geo.pop(i, None)

    for i in order:
        if rels[i].get("node"):
            continue
        add_dia(i, place_one(i))
    if straight:
        # repair pass: re-place the diamonds of lines that still run beside another line
        for _ in range(3):
            lines = [(o, [p, q]) for (o, p, q) in fixed_segs]
            bad_ids = {o for pair in parallel_conflicts(lines, minsep, 10) for o in pair[:2] if isinstance(o, int) and not rels[o].get("node")}
            if not bad_ids:
                break
            for i in sorted(bad_ids):
                drop_dia(i)
                add_dia(i, place_one(i))
    def refine():
        """Local search on the diamond positions of straight-line pages. Cost of one relationship =
        its lines through other boxes (entities, diamonds, the specialization circle), other lines through its
        diamond or close to the specialization lines, and lines running beside another line closer than minsep."""
        isa_segs = [(p_, q_) for _, pl in isa_lines for p_, q_ in zip(pl, pl[1:])]

        def seg_box_ok(a_, b_, o):
            return not (max(a_[0], b_[0]) < o[0] or min(a_[0], b_[0]) > o[0] + o[2] or
                        max(a_[1], b_[1]) < o[1] or min(a_[1], b_[1]) > o[1] + o[3])

        def cost_of(i, bx, cur=None):
            a, b = rels[i]["ends"][0][0], rels[i]["ends"][1][0]
            c = ctr_of(bx)
            segs = [(clip_diamond(bx, ctr_of(abs_core[e])), eclip(e, c)) for e in (a, b)]
            tot = 0.0
            for kk, o in obstacles.items():
                if kk[0] in (a, b) or kk == ("dia", i):
                    continue
                for p_, q_ in segs:
                    if seg_box_ok(p_, q_, o) and seg_hits_box(p_, q_, o, -1):
                        tot += 60
            if cur is not None and tot >= cur:
                return tot
            for (o_, p_, q_) in fixed_segs:
                if o_ == i:
                    continue
                if o_ != "isa":
                    if seg_box_ok(p_, q_, bx) and seg_hits_box(p_, q_, bx, 1):
                        tot += 40
            for p_, q_ in isa_segs:
                if seg_hits_box(p_, q_, bx, 10):
                    tot += 90
            if cur is not None and tot >= cur:
                return tot
            tot += 8 * par_cost(i, segs)
            tot += 0.04 * sum(math.hypot(p_[0] - q_[0], p_[1] - q_[1]) for p_, q_ in segs)
            return tot

        for sweep in range(4):
            moved = 0
            ids = [i for i in range(len(rels)) if not rels[i].get("node") and rels[i]["ends"][0][0] != rels[i]["ends"][1][0]]
            rnd.shuffle(ids)
            for i in ids:
                old_bx = dia[i]
                drop_dia(i)
                w_, h_ = old_bx[2], old_bx[3]
                cc = ctr_of(old_bx)
                best = (cost_of(i, old_bx), old_bx)
                if best[0] > 0.04 * 60:
                    for rad in range(8, 170, 8):
                        nk = max(8, rad // 4)
                        for k2 in range(nk):
                            ang = 2 * math.pi * k2 / nk
                            cx, cy = cc[0] + rad * math.cos(ang), cc[1] + rad * 0.8 * math.sin(ang)
                            bx = (cx - w_ / 2, cy - h_ / 2, w_, h_)
                            if not (0 < bx[0] and bx[0] + w_ < W and 0 < bx[1] and bx[1] + h_ < H) or overlaps(bx, occupied, 6):
                                continue
                            cst = cost_of(i, bx, best[0] - 1) + 0.15 * rad
                            if cst < best[0] - 1:
                                best = (cst, bx)
                if best[1] != old_bx:
                    moved += 1
                add_dia(i, best[1])
            if not moved:
                break

    if straight:
        refine()
    for i, r in enumerate(rels):
        if r.get("node"):
            dia[i] = abs_core[r["node"]]
    if straight:
        res = straight_routes(nodes, rels, dia, isa, isa_lines, rec_geo, abs_core, obstacles, occupied, st, label_cards, minsep)
        res["corr"] = isa_corr
        return res
    # ---- routing
    R = ChenRouter(W, H, obstacles, step=4, margin=3)
    for en, pl in isa_lines:
        for p, q in zip(pl, pl[1:]):
            R.mark_segment(p, q, 1.0)
    s = 4
    stub = 10
    used_vertex = defaultdict(set)
    routes = []  # (rel index, end index, pts)

    def goals_for(n):
        b = abs_core[n]
        x, y, w, h = b
        g = {}
        sides = nodes[n]["free_sides"]
        if nodes[n]["kind"] == "mn":
            dp = diamond_pts(b)
            for sd in sides:
                if sd in used_vertex[("node", n)]:
                    continue
                px, py = dp[sd]
                gx, gy = vertex_cell(px, py, sd)
                g[(gx, gy)] = {"T": 2, "B": 3, "L": 0, "R": 1}[sd]
            return g
        if "T" in sides or "B" in sides:
            xr = range(int(math.ceil((x + 7) / s)), int(math.floor((x + w - 7) / s)) + 1)
            if len(xr) == 0:
                xr = [int(round((x + w / 2) / s))]
            for xx in xr:
                if "T" in sides:
                    g[(xx, int(math.floor((y - stub) / s)))] = 2
                if "B" in sides:
                    g[(xx, int(math.ceil((y + h + stub) / s)))] = 3
        yr = range(int(math.ceil((y + 5) / s)), int(math.floor((y + h - 5) / s)) + 1)
        if len(yr) == 0:
            yr = [int(round((y + h / 2) / s))]
        for yy in yr:
            if "L" in sides:
                g[(int(math.floor((x - stub) / s)), yy)] = 0
            if "R" in sides:
                g[(int(math.ceil((x + w + stub) / s)), yy)] = 1
        return g

    def vertex_cell(px, py, sd):
        if sd == "L":
            return int(math.floor((px - stub) / s)), int(round(py / s))
        if sd == "R":
            return int(math.ceil((px + stub) / s)), int(round(py / s))
        if sd == "T":
            return int(round(px / s)), int(math.floor((py - stub) / s))
        return int(round(px / s)), int(math.ceil((py + stub) / s))

    def starts_for(key, b, sides, reuse=False):
        dp = diamond_pts(b)
        st_ = []
        for sd in sides:
            if not reuse and sd in used_vertex[key]:
                continue
            gx, gy = vertex_cell(*dp[sd], sd)
            st_.append((gx, gy, {"L": 1, "R": 0, "T": 3, "B": 2}[sd], sd))
        return st_

    def edge_pt(n, last):
        x, y, w, h = abs_core[n]
        lx, ly = last
        if nodes[n]["kind"] == "mn":
            dp = diamond_pts(abs_core[n])
            return min(dp.values(), key=lambda p: abs(p[0] - lx) + abs(p[1] - ly))
        if lx < x:
            return (x, ly)
        if lx > x + w:
            return (x + w, ly)
        if ly < y:
            return (lx, y)
        return (lx, y + h)

    jobs = []
    for i, r in enumerate(rels):
        b = dia[i]
        for k, (en, card, role) in enumerate(r["ends"]):
            A = abs_core[en]
            d = abs(A[0] + A[2] / 2 - b[0] - b[2] / 2) + abs(A[1] + A[3] / 2 - b[1] - b[3] / 2)
            jobs.append((d, i, k))
    jobs.sort()
    bad = 0
    rec_side = {}
    for d, i, k in jobs:
        r = rels[i]
        en = r["ends"][k][0]
        key = ("node", r["node"]) if r.get("node") else ("dia", i)
        sides = nodes[r["node"]]["free_sides"] if r.get("node") else ["L", "R", "T", "B"]
        sts = starts_for(key, dia[i], sides)
        if not sts:
            sts = starts_for(key, dia[i], sides, reuse=True)
        goals = goals_for(en)
        recursive = r["ends"][0][0] == r["ends"][1][0]
        if recursive and i in rec_side:  # the second role line must enter a different side of the entity
            goals = {g_: v for g_, v in goals.items() if v != rec_side[i]}
        cells = R.route([(a, b_, c) for a, b_, c, _ in sts], goals) if goals else None
        if cells is None:
            bad += 1
            print("NO ROUTE", r["name"], en, file=sys.stderr)
            continue
        if recursive:
            rec_side[i] = goals[cells[-1]]
        R.commit(cells)
        sv = [sd for (a, b_, c, sd) in sts if (a, b_) == cells[0]]
        sd = sv[0] if sv else "L"
        used_vertex[key].add(sd)
        if nodes[en]["kind"] == "mn":
            # mark the entity-side vertex of an M:N node as used
            dp = diamond_pts(abs_core[en])
            ep = edge_pt(en, (cells[-1][0] * s, cells[-1][1] * s))
            for nm_, p in dp.items():
                if p == ep:
                    used_vertex[("node", en)].add(nm_)
        pts = [(gx * s, gy * s) for gx, gy in cells]
        first = diamond_pts(dia[i])[sd]
        last = edge_pt(en, pts[-1])
        routes.append((i, k, simplify([first] + pts + [last])))
    res = finish_page(routes, rels, dia, isa, isa_lines, abs_core, occupied, st, label_cards, minsep, bad)
    res["corr"] = isa_corr
    return res


def finish_page(routes, rels, dia, isa, isa_lines, abs_core, occupied, st, label_cards, minsep, bad):
    isa_pts = [pts for _, pts in isa_lines]
    labels, miss, own_fail = place_labels(routes, rels, occupied, st, label_cards, isa_pts)
    lines = [(i, pts) for (i, k, pts) in routes] + [("isa", pts) for pts in isa_pts]
    par = parallel_conflicts(lines, minsep, 10)
    length = sum(sum(math.hypot(a[0] - b_[0], a[1] - b_[1]) for a, b_ in zip(p, p[1:])) for _, _, p in routes)
    bends = sum(len(p) - 2 for _, _, p in routes)
    return dict(dia=dia, routes=routes, isa=isa, isa_routes=isa_lines, labels=labels, bad=bad, miss=miss,
                own_fail=own_fail, par=par, length=length, bends=bends, abs_core=abs_core, occupied=occupied)


def straight_routes(nodes, rels, dia, isa, isa_lines, rec_geo, abs_core, obstacles, occupied, st, label_cards, minsep):
    routes = []
    cross = 0

    def clip(n, frm):
        if nodes[n]["kind"] == "mn":
            return clip_diamond(abs_core[n], frm)
        return clip_rect(abs_core[n], frm)
    for i, r in enumerate(rels):
        D = dia[i]
        ends = r["ends"]
        for k, (en, card, role) in enumerate(ends):
            dc = ctr_of(D)
            ec = ctr_of(abs_core[en])
            if ends[0][0] == ends[1][0]:  # recursive: role lines on two different edges (see place_one)
                pts = list(rec_geo[i][k])
            else:
                pts = [clip_diamond(D, ec), clip(en, dc)]
            for kk, o in obstacles.items():
                if kk[0] == en or kk == ("dia", i) or (r.get("node") and kk[0] == r["node"]):
                    continue
                if any(seg_hits_box(p_, q_, o, -1) for p_, q_ in zip(pts, pts[1:])):
                    cross += 1
            routes.append((i, k, pts))
    return finish_page(routes, rels, dia, isa, isa_lines, abs_core, occupied, st, label_cards, minsep, cross)


def place_labels(routes, rels, occupied, st, label_cards, extra_lines=()):
    """One ratio label (with the role name, if any) beside the entity end of every line. A label is accepted
    only if it touches no box, no other label and no line, and its own line is clearly the nearest one."""
    labels = []
    if not label_cards:
        return labels, 0, 0
    all_segs = []
    for (i, k, pts) in routes:
        for a, b_ in zip(pts, pts[1:]):
            all_segs.append(((i, k), a, b_))
    for pts in extra_lines:
        for a, b_ in zip(pts, pts[1:]):
            all_segs.append((("x",), a, b_))
    seg_boxes = [(min(a[0], b_[0]) - 0.5, min(a[1], b_[1]) - 0.5, abs(a[0] - b_[0]) + 1, abs(a[1] - b_[1]) + 1) for _, a, b_ in all_segs]
    allb = list(occupied)
    lab_boxes = []
    miss = own_fail = 0

    def ownership(bb, key):
        x, y, w, h = bb
        probe = [(x, y), (x + w, y), (x, y + h), (x + w, y + h), (x + w / 2, y + h / 2), (x + w / 2, y), (x + w / 2, y + h)]
        d_own, d_oth = 1e9, 1e9
        for kk, a, b_ in all_segs:
            if min(a[0], b_[0]) > x + w + 25 or max(a[0], b_[0]) < x - 25 or min(a[1], b_[1]) > y + h + 25 or max(a[1], b_[1]) < y - 25:
                continue
            d = min(pt_seg_dist(p, a, b_) for p in probe)
            if kk == key:
                d_own = min(d_own, d)
            else:
                d_oth = min(d_oth, d)
        return d_oth >= max(d_own + 2.0, 3.0)

    for (i, k, pts) in routes:
        en, card, role = rels[i]["ends"][k]
        txt = card if not role else f"{role} {card}"
        w_ = tw(txt, FONT, st.fc) + 2; h_ = st.fc + 1.5
        # anchors walking back from the entity end along the line
        anchors = []
        rev = list(reversed(pts))
        acc = 0.0
        targets = [3, 8, 14, 22, 32, 44, 58]
        ti = 0
        for p, q in zip(rev, rev[1:]):
            L = math.hypot(q[0] - p[0], q[1] - p[1])
            if L < 1e-6:
                continue
            ux, uy = (q[0] - p[0]) / L, (q[1] - p[1]) / L
            while ti < len(targets) and targets[ti] <= acc + L - 2:
                t = targets[ti] - acc
                anchors.append((p[0] + ux * t, p[1] + uy * t, ux, uy))
                ti += 1
            acc += L
            if ti >= len(targets):
                break
        if not anchors:
            p, q = pts[-1], pts[-2]
            L = math.hypot(q[0] - p[0], q[1] - p[1]) or 1
            anchors = [(p[0] + (q[0] - p[0]) / 2, p[1] + (q[1] - p[1]) / 2, (q[0] - p[0]) / L, (q[1] - p[1]) / L)]
        cands = []
        for ax, ay, ux, uy in anchors:
            if 0.25 < abs(ux) < 0.97:  # diagonal: above/below or beside
                cands += [(ax + 2.5, ay - h_ / 2), (ax - 2.5 - w_, ay - h_ / 2), (ax - w_ / 2, ay - h_ - 2), (ax - w_ / 2, ay + 2)]
            elif abs(ux) < 0.5:  # vertical segment: text beside it
                yb = ay if uy > 0 else ay - h_
                cands += [(ax + 2.5, yb), (ax - 2.5 - w_, yb), (ax + 2.5, ay - h_ / 2), (ax - 2.5 - w_, ay - h_ / 2)]
            else:
                xb = ax if ux > 0 else ax - w_
                cands += [(xb, ay - h_ - 1.5), (xb, ay + 1.5), (ax - w_ / 2, ay - h_ - 1.5), (ax - w_ / 2, ay + 1.5)]
        best = None
        for j, (bx, by) in enumerate(cands):
            bb = (bx, by, w_, h_)
            pen = 0
            if overlaps(bb, allb, 0.5):
                pen += 1000
            if overlaps(bb, lab_boxes, 1):
                pen += 800
            if overlaps(bb, seg_boxes, 0.3):
                pen += 300
            if pen < 1000:
                if not ownership(bb, (i, k)):
                    pen += 200
            pen += j * 0.5
            if best is None or pen < best[0]:
                best = (pen, bb)
            if pen < 50:
                break
        pen, ok = best
        if pen >= 50:
            miss += 1
        if not ownership(ok, (i, k)):
            own_fail += 1
        lab_boxes.append(ok)
        labels.append((ok, txt))
    return labels, miss, own_fail


ISA_VALUES = {"CAMERA": "'CAMERA'", "PAYMENT_KIOSK": "'KIOSK'", "EV_CHARGER": "'EV_CHARGER'", "SENSOR": "'SENSOR'"}


def add_isa_text(res, W, H, size, values=True):
    """Defining attribute on the DEVICE -> circle line, the value on each subclass line (Elmasri ch. 4,
    attribute-defined specialization) and a short note next to the circle."""
    res["texts"] = []
    if not res["isa"]:
        return
    corr = set(res.get("corr", []))
    boxes = [b for b in res["occupied"] if b not in corr] + [b for b, _ in res["labels"]]
    segs = [(a, b_) for _, _, p in res["routes"] for a, b_ in zip(p, p[1:])] + [(a, b_) for _, p in res["isa_routes"] for a, b_ in zip(p, p[1:])]
    items = []
    for en, pts in res["isa_routes"]:
        if en != "DEVICE":
            cx, cy = subset_center(pts)
            boxes.append((cx - 6, cy - 6, 12, 12))
    for en, pts in res["isa_routes"]:
        p, q = (pts[0], pts[1]) if en == "DEVICE" else (pts[-1], pts[-2])
        if en == "DEVICE":
            items.append(("device_kind", FONTI, [(p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t) for t in (0.5, 0.35, 0.65, 0.2, 0.8)]))
        elif values:
            anc = [(p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t) for t in (0.55, 0.4, 0.7, 0.3, 0.8)]
            if len(pts) > 2:  # also along the fanning part, near its lower end
                a_, b_ = pts[-2], pts[-3]
                anc += [(a_[0] + (b_[0] - a_[0]) * t, a_[1] + (b_[1] - a_[1]) * t) for t in (0.08, 0.15, 0.25)]
            items.append((ISA_VALUES[en], FONT, anc))
    c = ctr_of(res["isa"])
    ring = [(c[0] + r_ * math.cos(a_), c[1] + r_ * math.sin(a_)) for r_ in (16, 26, 38, 52, 70, 90, 115) for a_ in [k * math.pi / 8 for k in range(16)]]
    items.append(("EER specialization (Elmasri ch. 4): disjoint, partial", FONTI, ring))
    for txt, font, anchors in items:
        bb, pen = place_text(txt, size, font, anchors, boxes, segs, W, H)
        boxes.append(bb)
        res["texts"].append((bb, txt, size, font))
        if pen >= 300:
            print("ISA TEXT CLASH", txt, pen, file=sys.stderr)


def place_text(txt, size, font, anchors, boxes, segs, W, H):
    """Free text near one of the anchor points (x, y): touches no box and no line if possible."""
    w_ = tw(txt, font, size) + 2; h_ = size + 2
    best = None
    for j, (ax, ay) in enumerate(anchors):
        for (bx, by) in ((ax + 3, ay - h_ / 2), (ax - 3 - w_, ay - h_ / 2), (ax - w_ / 2, ay - h_ - 3), (ax - w_ / 2, ay + 3),
                         (ax + 3, ay - h_ - 2), (ax + 3, ay + 2), (ax - 3 - w_, ay - h_ - 2), (ax - 3 - w_, ay + 2)):
            bb = (bx, by, w_, h_)
            pen = j * 2
            if not (2 < bx and bx + w_ < W - 2 and 2 < by and by + h_ < H - 2):
                pen += 5000
            if overlaps(bb, boxes, 1):
                pen += 1000
            if any(seg_hits_box(a, b_, bb, 1) for a, b_ in segs):
                pen += 300
            if best is None or pen < best[0]:
                best = (pen, bb)
    return best[1], best[0]


# ------------------------------------------------------------------ PDF drawing
def draw_page(c, nodes, xy, rels, res, st, sc, s, stubs=()):
    # lines: relationships
    c.setStrokeColor(HexColor("#222222"))
    for (i, k, pts) in res["routes"]:
        r = rels[i]
        en = r["ends"][k][0]
        double = (r["ident"] and en in WEAK) or (NOTATION == "1N" and r["total"][k])
        if double:
            draw_double(c, pts, sc, s)
        else:
            c.setLineWidth(0.6 * s)
            pth = c.beginPath(); x, y = sc(pts[0]); pth.moveTo(x, y)
            for q in pts[1:]:
                x, y = sc(q); pth.lineTo(x, y)
            c.drawPath(pth, stroke=1, fill=0)
    for (en, pts) in res["isa_routes"]:
        c.setLineWidth(0.6 * s)
        pth = c.beginPath(); x, y = sc(pts[0]); pth.moveTo(x, y)
        for q in pts[1:]:
            x, y = sc(q); pth.lineTo(x, y)
        c.drawPath(pth, stroke=1, fill=0)
        if en != "DEVICE":
            draw_subset(c, pts, sc, s)
    # attribute links and ovals
    for n, nd in nodes.items():
        X0, Y0 = xy[n]
        core = (X0 + nd["core"][0], Y0 + nd["core"][1], nd["core"][2], nd["core"][3])
        c.setLineWidth(0.5 * s); c.setStrokeColor(HexColor("#444444"))
        for (oi, tgt) in nd["links"]:
            ox, oy, ow, oh, _, _ = nd["ovals"][oi]
            ox += X0; oy += Y0
            if tgt == "core":
                if ox > core[0]:
                    a = (ox, oy + oh / 2)
                    b = (core[0] + core[2], min(max(oy + oh / 2, core[1] + 3), core[1] + core[3] - 3))
                else:
                    a = (ox + ow, oy + oh / 2)
                    b = (core[0], min(max(oy + oh / 2, core[1] + 3), core[1] + core[3] - 3))
                if nd["kind"] == "mn":  # attach to the diamond edge
                    dcx = core[0] + core[2] / 2; dcy = core[1] + core[3] / 2
                    b = (dcx + (core[2] / 2 if ox > core[0] else -core[2] / 2) * 0.5, dcy + (core[3] / 2) * 0.5 * (1 if a[1] > dcy else -1))
            else:
                tx, ty, tw_, th, _, _ = nd["ovals"][tgt]
                a = (ox + ow, oy + oh / 2); b = (X0 + tx, Y0 + ty + th / 2)
            A, B = sc(a), sc(b)
            c.line(A[0], A[1], B[0], B[1])
        for (ox, oy, ow, oh, txt, kind) in nd["ovals"]:
            draw_oval(c, X0 + ox, Y0 + oy, ow, oh, txt, kind, st, sc, s)
        if nd["kind"] == "mn":
            draw_diamond(c, core, nd["label"], st, sc, s, fill=GCOLOR[rels_group_of(n)])
        else:
            draw_entity(c, core, nd, st, sc, s, stub=(n in stubs))
    for i, r in enumerate(rels):
        if r.get("node"):
            continue
        draw_diamond(c, res["dia"][i], r["name"], st, sc, s, ident=r["ident"])
    if res["isa"]:
        x, y, w, h = res["isa"]
        X, Y = sc((x + w / 2, y + h / 2))
        c.setFillColor(white); c.setStrokeColor(black); c.setLineWidth(0.7 * s)
        c.circle(X, Y, 9 * s, stroke=1, fill=1)
        c.setFillColor(black); c.setFont(FONTB, 9 * s); c.drawCentredString(X, Y - 3.2 * s, "d")
    c.setFillColor(black)
    for (bx, by, w_, h_), txt in res["labels"]:
        X, Y = sc((bx + 1, by + h_ - 1.6))
        c.setFont(FONT, st.fc * s); c.drawString(X, Y, txt)
    for (bx, by, w_, h_), txt, size, font in res.get("texts", []):
        X0, Y0 = sc((bx, by + h_))
        c.setFillColor(white); c.rect(X0, Y0, w_ * s, h_ * s, stroke=0, fill=1)  # lines never strike through the note
        c.setFillColor(black)
        X, Y = sc((bx + 1, by + h_ - 1.8))
        c.setFont(font, size * s); c.drawString(X, Y, txt)


REL_GROUP = {}


def rels_group_of(n):
    return REL_GROUP.get(n, GROUPS[0])


def draw_double(c, pts, sc, s):
    c.setLineWidth(2.4 * s); c.setStrokeColor(HexColor("#222222"))
    pth = c.beginPath(); x, y = sc(pts[0]); pth.moveTo(x, y)
    for q in pts[1:]:
        x, y = sc(q); pth.lineTo(x, y)
    c.drawPath(pth, stroke=1, fill=0)
    c.setLineWidth(1.0 * s); c.setStrokeColor(white)
    c.drawPath(pth, stroke=1, fill=0)
    c.setStrokeColor(HexColor("#222222"))


def subset_center(pts):
    p, q = pts[-1], pts[-2]
    dx, dy = q[0] - p[0], q[1] - p[1]
    L = math.hypot(dx, dy) or 1
    ux, uy = dx / L, dy / L
    t = min(max(L * 0.45, 8), 26)
    return p[0] + ux * t, p[1] + uy * t


def draw_subset(c, pts, sc, s):
    # subset symbol on the subclass line, opening toward the superclass (circle) side
    p, q = pts[-1], pts[-2]
    dx, dy = q[0] - p[0], q[1] - p[1]
    L = math.hypot(dx, dy) or 1
    ux, uy = dx / L, dy / L
    cx, cy = subset_center(pts)
    nx_, ny_ = -uy, ux
    c.setLineWidth(0.7 * s)
    pth = c.beginPath()
    for j in range(0, 13):
        a = math.pi * j / 12
        # semicircle bulging toward the subclass
        px_ = cx + nx_ * 4.5 * math.cos(a) - ux * 4.5 * math.sin(a)
        py_ = cy + ny_ * 4.5 * math.cos(a) - uy * 4.5 * math.sin(a)
        X, Y = sc((px_, py_))
        if j == 0:
            pth.moveTo(X, Y)
        else:
            pth.lineTo(X, Y)
    c.drawPath(pth, stroke=1, fill=0)


def draw_entity(c, b, nd, st, sc, s, stub=False):
    x, y, w, h = b
    X, Y = sc((x, y + h))
    if stub:
        c.setDash(2.5 * s, 1.5 * s); c.setFillColor(HexColor("#F2F2F2"))
    else:
        c.setFillColor(HexColor(GCOLOR[ENT[nd["label"]]["group"]]))
    c.setStrokeColor(black); c.setLineWidth(0.8 * s)
    c.rect(X, Y, w * s, h * s, stroke=1, fill=1)
    c.setDash()
    if nd["kind"] == "weak":
        c.rect(X + 3 * s, Y + 3 * s, (w - 6) * s, (h - 6) * s, stroke=1, fill=0)
    c.setFillColor(HexColor("#555555") if stub else black)
    c.setFont(FONTB, st.fe * s)
    c.drawCentredString(X + w * s / 2, Y + h * s / 2 - st.fe * 0.36 * s, nd["label"])


def draw_diamond(c, b, label, st, sc, s, ident=False, fill="#FFFFFF"):
    x, y, w, h = b
    def poly(inset):
        pts = [(x + w / 2, y + inset), (x + w - inset * 1.6, y + h / 2), (x + w / 2, y + h - inset), (x + inset * 1.6, y + h / 2)]
        pth = c.beginPath()
        for j, p in enumerate(pts):
            X, Y = sc(p)
            if j == 0:
                pth.moveTo(X, Y)
            else:
                pth.lineTo(X, Y)
        pth.close()
        return pth
    c.setFillColor(HexColor(fill)); c.setStrokeColor(black); c.setLineWidth(0.8 * s)
    c.drawPath(poly(0), stroke=1, fill=1)
    if ident:
        c.drawPath(poly(3.2), stroke=1, fill=0)
    c.setFillColor(black); c.setFont(FONTB, st.fr * s)
    X, Y = sc((x + w / 2, y + h / 2))
    c.drawCentredString(X, Y - st.fr * 0.36 * s, label)


def draw_oval(c, x, y, w, h, txt, kind, st, sc, s):
    X, Y = sc((x, y + h))
    c.setStrokeColor(black); c.setLineWidth(0.6 * s); c.setFillColor(white)
    if kind == "derived":
        c.setDash(2 * s, 1.5 * s)
    c.ellipse(X, Y, X + w * s, Y + h * s, stroke=1, fill=1)
    if kind == "multi":
        c.ellipse(X + 1.6 * s, Y + 1.6 * s, X + (w - 1.6) * s, Y + (h - 1.6) * s, stroke=1, fill=0)
    c.setDash()
    f = FONTB if kind == "key" else FONT
    c.setFillColor(black); c.setFont(f, st.fa * s)
    tx, ty = X + w * s / 2, Y + h * s / 2 - st.fa * 0.34 * s
    c.drawCentredString(tx, ty, txt)
    t_w = tw(txt, f, st.fa) * s
    if kind in ("key", "partial"):
        c.setLineWidth(0.6 * s)
        if kind == "partial":
            c.setDash(1.6 * s, 1.2 * s)
        c.line(tx - t_w / 2, ty - 1.4 * s, tx + t_w / 2, ty - 1.4 * s)
        c.setDash()


def scaler(H, s, ox=0, oy=0):
    def sc(p):
        return (ox + p[0] * s, oy + (H - p[1]) * s)
    return sc


# ------------------------------------------------------------------ draw.io
def drawio_page(pid, title, W, H, nodes, xy, rels, res, st, stubs=(), frames=(), notes=()):
    out = [f'<diagram id="c{pid}" name="{html.escape(title)}"><mxGraphModel dx="1600" dy="1100" grid="0" gridSize="5" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="{int(W)}" pageHeight="{int(H)}" math="0" shadow="0"><root><mxCell id="0"/><mxCell id="1" parent="0"/>']
    nid = [0]
    def new(p="x"):
        nid[0] += 1
        return f"{p}{pid}_{nid[0]}"
    for (g, fx, fy, fw, fh) in frames:
        out.append(f'<mxCell id="{new("f")}" value="{html.escape(g)}" style="rounded=0;whiteSpace=wrap;html=1;dashed=1;fillColor={GCOLOR[g]};opacity=30;strokeColor=#888888;align=left;verticalAlign=top;fontStyle=1;fontSize=9;spacingLeft=6;textOpacity=100;" vertex="1" parent="1"><mxGeometry x="{fx:.1f}" y="{fy:.1f}" width="{fw:.1f}" height="{fh:.1f}" as="geometry"/></mxCell>')
    edges_out = []
    cell_of = {}
    for n, nd in nodes.items():
        X0, Y0 = xy[n]
        x, y, w, h = X0 + nd["core"][0], Y0 + nd["core"][1], nd["core"][2], nd["core"][3]
        cid = new("e")
        cell_of[n] = cid
        if nd["kind"] == "mn":
            sty = f"shape=rhombus;perimeter=rhombusPerimeter;whiteSpace=wrap;html=1;fontStyle=1;fontSize={st.fr};fillColor={GCOLOR[rels_group_of(n)]};"
        elif n in stubs:
            sty = f"rounded=0;whiteSpace=wrap;html=1;dashed=1;fillColor=#F2F2F2;fontStyle=1;fontSize={st.fe};fontColor=#555555;"
        else:
            sty = f"rounded=0;whiteSpace=wrap;html=1;fontStyle=1;fontSize={st.fe};fillColor={GCOLOR[ENT[n]['group']]};" + ("shape=ext;double=1;" if nd["kind"] == "weak" else "")
        out.append(f'<mxCell id="{cid}" value="{html.escape(nd["label"])}" style="{sty}" vertex="1" parent="1"><mxGeometry x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" as="geometry"/></mxCell>')
        oids = []
        for (ox, oy, ow, oh, txt, kind) in nd["ovals"]:
            oid = new("o"); oids.append(oid)
            val = html.escape(txt)
            sty = f"ellipse;whiteSpace=wrap;html=1;fontSize={st.fa};"
            if kind == "key":
                sty += "fontStyle=5;"
            elif kind == "partial":
                val = html.escape(f'<span style="border-bottom:1px dashed #000">{html.escape(txt)}</span>')
            elif kind == "derived":
                sty += "dashed=1;"
            elif kind == "multi":
                sty = f"shape=doubleEllipse;whiteSpace=wrap;html=1;fontSize={st.fa};"
            out.append(f'<mxCell id="{oid}" value="{val}" style="{sty}" vertex="1" parent="1"><mxGeometry x="{X0+ox:.1f}" y="{Y0+oy:.1f}" width="{ow:.1f}" height="{oh:.1f}" as="geometry"/></mxCell>')
        for (oi, tgt) in nd["links"]:
            tid = cid if tgt == "core" else oids[tgt]
            edges_out.append(f'<mxCell id="{new("l")}" style="endArrow=none;html=1;rounded=0;strokeWidth=0.6;edgeStyle=none;" edge="1" parent="1" source="{oids[oi]}" target="{tid}"><mxGeometry relative="1" as="geometry"/></mxCell>')
    for i, r in enumerate(rels):
        if r.get("node"):
            cell_of[("rel", i)] = cell_of[r["node"]]
            continue
        x, y, w, h = res["dia"][i]
        did = new("d")
        cell_of[("rel", i)] = did
        sty = f"shape=rhombus;perimeter=rhombusPerimeter;whiteSpace=wrap;html=1;fontStyle=1;fontSize={st.fr};" + ("double=1;" if r["ident"] else "")
        out.append(f'<mxCell id="{did}" value="{html.escape(r["name"])}" style="{sty}" vertex="1" parent="1"><mxGeometry x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" as="geometry"/></mxCell>')
    for (i, k, pts) in res["routes"]:
        r = rels[i]
        en = r["ends"][k][0]
        sty = "endArrow=none;html=1;rounded=0;edgeStyle=none;strokeWidth=0.7;"
        if (r["ident"] and en in WEAK) or (NOTATION == "1N" and r["total"][k]):
            sty += "shape=link;strokeWidth=1;"
        mid = "".join(f'<mxPoint x="{p[0]:.1f}" y="{p[1]:.1f}"/>' for p in pts[1:-1])
        out.append(f'<mxCell id="{new("r")}" style="{sty}" edge="1" parent="1" source="{cell_of[("rel", i)]}" target="{cell_of[en]}"><mxGeometry relative="1" as="geometry"><mxPoint x="{pts[0][0]:.1f}" y="{pts[0][1]:.1f}" as="sourcePoint"/><mxPoint x="{pts[-1][0]:.1f}" y="{pts[-1][1]:.1f}" as="targetPoint"/><Array as="points">{mid}</Array></mxGeometry></mxCell>')
    if res["isa"]:
        x, y, w, h = res["isa"]
        iid = new("i")
        out.append(f'<mxCell id="{iid}" value="d" style="ellipse;whiteSpace=wrap;html=1;fontStyle=1;fontSize=9;" vertex="1" parent="1"><mxGeometry x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" as="geometry"/></mxCell>')
        for en, pts in res["isa_routes"]:
            mid = "".join(f'<mxPoint x="{p[0]:.1f}" y="{p[1]:.1f}"/>' for p in pts[1:-1])
            arrow = "endArrow=none;" if en == "DEVICE" else "endArrow=halfCircle;endFill=0;endSize=6;"
            out.append(f'<mxCell id="{new("r")}" style="{arrow}html=1;rounded=0;edgeStyle=none;strokeWidth=0.7;" edge="1" parent="1" source="{iid}" target="{cell_of[en]}"><mxGeometry relative="1" as="geometry"><Array as="points">{mid}</Array></mxGeometry></mxCell>')
    out += edges_out
    for (bx, by, w_, h_), txt in res["labels"]:
        out.append(f'<mxCell id="{new("t")}" value="{html.escape(txt)}" style="text;html=1;align=left;verticalAlign=middle;spacing=0;fontSize={st.fc};" vertex="1" parent="1"><mxGeometry x="{bx:.1f}" y="{by:.1f}" width="{w_+2:.1f}" height="{h_:.1f}" as="geometry"/></mxCell>')
    for (tx, ty, tw_, th, txt, fs) in notes:
        out.append(f'<mxCell id="{new("n")}" value="{html.escape(txt)}" style="text;html=1;align=left;verticalAlign=top;whiteSpace=wrap;fontSize={fs};spacing=2;" vertex="1" parent="1"><mxGeometry x="{tx}" y="{ty}" width="{tw_}" height="{th}" as="geometry"/></mxCell>')
    out.append('</root></mxGraphModel></diagram>')
    return "\n".join(out)


# ------------------------------------------------------------------ driver
import os
OV_GX, OV_GY = int(os.environ.get("OV_GX", 60)), int(os.environ.get("OV_GY", 100))
OV_STRAIGHT = os.environ.get("OV_STRAIGHT", "1") == "1"
NEAR_LINE = False
OV_LABELS = os.environ.get("OV_LABELS", "0") == "1"  # V-06: no ratio/role labels on page 1
OV_Y0 = 58
HUB_DEG = int(os.environ.get("HUB_DEG", 6))
GP_GX, GP_GY = int(os.environ.get("GP_GX", 80)), int(os.environ.get("GP_GY", 70))
GP_STRAIGHT = os.environ.get("GP_STRAIGHT", "0") == "1"
MAP = ["AABBFEEKK", "AABBFEEJJ", "AABBFHHJJ", "AABBFHHDD", "GGBBFHHDD",
       "GGBBFIIDD", "GGCCCIIDD", "GGCCCIIDD", "GGCCCII..", "GGCCCII.."]


def regions_from_map():
    letters = {g[0]: g for g in GROUPS}
    reg = {}
    for r, line in enumerate(MAP):
        for c, ch in enumerate(line):
            if ch in letters:
                reg.setdefault(letters[ch], []).append((c, r))
    return reg


def node_id(r):
    return "REL:" + r["name"]


def rel_copy(r, with_node):
    d = dict(r)
    if r["mn"] and with_node:
        d["node"] = node_id(r)
    return d


def overview(seed):
    st = St(8.5, 7, 6.5, 6.2, 14, 17)
    nodes = {}
    group_of = {}
    for n in ENTS:
        nodes[n] = make_node("weak" if n in WEAK else "entity", n, [], st)
        nodes[n]["free_sides"] = {"L", "R", "T", "B"}
        group_of[n] = ENT[n]["group"]
    rels = []
    for r in CRELS:
        rc = rel_copy(r, True)
        if r["mn"]:
            nid = node_id(r)
            nodes[nid] = make_node("mn", r["name"], [], st)
            group_of[nid] = r["group"]; REL_GROUP[nid] = r["group"]
        rels.append(rc)
    edges = []
    for r in rels:
        ends = [e[0] for e in r["ends"]]
        if r.get("node"):
            for e in ends:
                edges.append((r["node"], e, 1.0))
        elif ends[0] != ends[1]:
            edges.append((ends[0], ends[1], 1.0))
    for s_ in SUBS:
        edges.append(("DEVICE", s_, 2.0))
    regions = regions_from_map()
    pos = place_regions(list(nodes), edges, regions, group_of, iters=150000, seed=seed)
    xy, W, H, (xs, cw, ys, rh) = layout_cells(pos, nodes, 10, OV_Y0, OV_GX, OV_GY)
    frames = []
    for g, cells in regions.items():
        c0, c1 = min(c for c, r in cells), max(c for c, r in cells)
        r0, r1 = min(r for c, r in cells), max(r for c, r in cells)
        frames.append((g, xs[c0] + 3, ys[r0] + 3, xs[c1] + cw[c1] - xs[c0] - 6, ys[r1] + rh[r1] - ys[r0] - 6))
    W += 10; H += 8
    legend_at = (xs[7] + 4, ys[8] + 6, xs[8] + cw[8] - xs[7] - 8, ys[9] + rh[9] - ys[8] - 10)
    # frame titles and the legend are kept free of diamonds (V-38)
    extra = [(fx + 2, fy - 5, stringWidth(g, FONTB, 9) + 8, 13) for g, fx, fy, fw, fh in frames] + [legend_at]
    PW, PH = landscape(A3)
    s_est = min((PW - 2 * MARGIN) / W, (PH - 2 * MARGIN) / H)
    global NEAR_LINE
    NEAR_LINE = os.environ.get("OV_NEAR", "1") == "1"
    res = build_page(nodes, rels, xy, W, H, st, SUBS, seed, straight=OV_STRAIGHT, label_cards=OV_LABELS,
                     extra_occ=extra, minsep=3.0 * MM / s_est)
    NEAR_LINE = False
    add_isa_text(res, W, H, 7.5, values=False)
    return dict(st=st, nodes=nodes, rels=rels, xy=xy, W=W, H=H, res=res, frames=frames, legend=legend_at)


def group_page(g, seed):
    st = St(10, 8.5, 8, 8, 17, 21)
    nodes = {}
    rels = [rel_copy(r, True) for r in CRELS if r["group"] == g]
    members = [n for n in ENTS if ENT[n]["group"] == g]
    deg = defaultdict(int)
    for r in rels:
        for (e, _, _) in r["ends"]:
            deg[e] += 1
    stubs = set()
    for n in members:
        nodes[n] = make_node("weak" if n in WEAK else "entity", n, ent_attrs(n), st, hub=deg[n] if deg[n] >= HUB_DEG else 0)
    for r in rels:
        if r.get("node"):
            nodes[r["node"]] = make_node("mn", r["name"], r["attrs"], st)
            REL_GROUP[r["node"]] = g
        for (e, _, _) in r["ends"]:
            if e not in nodes:
                nodes[e] = make_node("stub", e, [], st)
                stubs.add(e)
    edges = []
    for r in rels:
        ends = [e[0] for e in r["ends"]]
        if r.get("node"):
            for e in ends:
                edges.append((r["node"], e, 1.0))
        elif ends[0] != ends[1]:
            edges.append((ends[0], ends[1], 1.0))
    isa_sub = [s_ for s_ in SUBS if s_ in nodes] if "DEVICE" in nodes else []
    for s_ in isa_sub:
        edges.append(("DEVICE", s_, 3.0))
    ids = list(nodes)
    n = len(ids)
    PW, PH = landscape(A3)
    ratio_t = (PW - 2 * MARGIN) / (PH - 2 * MARGIN)
    # V-40: pick the grid that prints largest on A3, then open the gaps so the drawing fills the sheet
    best = None
    for cols in range(2, 9):
        rows = math.ceil(n / cols) + (1 if n > 4 else 0)
        if cols * rows < n:
            continue
        fixed = None
        if len(isa_sub) >= 3:
            # V-01: DEVICE above its subclasses, the subclasses side by side in the next row
            if cols < len(isa_sub):
                continue
            fixed = isa_fixed(ids, edges, cols, rows, isa_sub, seed)
        pos = place(ids, edges, cols, rows, fixed=fixed, iters=40000, seed=seed)
        xy, W, H, _ = layout_cells(pos, nodes, 10, 56, GP_GX, GP_GY)
        fit = max(W + 10, (H + 8) * ratio_t)
        if best is None or fit < best[0]:
            best = (fit, cols, rows, pos, W, H)
    _, cols, rows, pos, W, H = best
    gx, gy = GP_GX, GP_GY
    W += 10; H += 8
    if W / H > ratio_t:
        gy += (W / ratio_t - H) / rows
    else:
        gx += (H * ratio_t - W) / cols
    xy, W, H, _ = layout_cells(pos, nodes, 10, 56, gx, gy)
    W += 10; H += 8
    s_est = min((PW - 2 * MARGIN) / W, (PH - 2 * MARGIN) / H)
    res = build_page(nodes, rels, xy, W, H, st, isa_sub, seed, straight=GP_STRAIGHT, minsep=3.0 * MM / s_est)
    add_isa_text(res, W, H, 8, values=True)
    return dict(st=st, nodes=nodes, rels=rels, xy=xy, W=W, H=H, res=res, stubs=stubs, g=g)


def edge_cost(pos, edges):
    return sum(w * (abs(pos[a][0] - pos[b][0]) + 1.15 * abs(pos[a][1] - pos[b][1])) for a, b, w in edges if a != b)


def isa_fixed(ids, edges, cols, rows, subs, seed):
    orders = [list(subs), list(reversed(subs))]
    for k in range(1, len(subs)):
        orders.append(list(subs[k:]) + list(subs[:k]))
    best = None
    for r in range(rows - 1):
        for s0 in range(cols - len(subs) + 1):
            for dc in sorted({s0 + (len(subs) - 1) // 2, s0 + len(subs) // 2}):
                for order in orders:
                    fixed = {"DEVICE": (dc, r)}
                    for j, e in enumerate(order):
                        fixed[e] = (s0 + j, r + 1)
                    pos = place(ids, edges, cols, rows, fixed=fixed, iters=6000, seed=seed)
                    cst = edge_cost(pos, edges)
                    if best is None or cst < best[0]:
                        best = (cst, fixed)
    return best[1]


def score(p):
    r = p["res"]
    return r["length"] + 30 * r["bends"] + 5000 * r["bad"] + 300 * r["miss"] + 300 * r["own_fail"] + 3000 * len(r["par"])


def metrics(p):
    r = p["res"]
    return f"bad {r['bad']} miss {r['miss']} own_fail {r['own_fail']} parallel<3mm {len(r['par'])} score {int(score(p))}"


def draw_frames(c, sc, frames, s, titles=False):
    for g, x, y, w, h in frames:
        X, Y = sc((x, y))
        if not titles:
            c.setFillColor(HexColor(GCOLOR[g]), alpha=0.22); c.setStrokeColor(HexColor("#888888"))
            c.setLineWidth(0.5 * s); c.setDash(3 * s, 2 * s)
            c.rect(X, Y - h * s, w * s, h * s, stroke=1, fill=1); c.setDash()
            c.setFillAlpha(1)
            continue
        # titles are drawn last, on a white tab, so no line or diamond can cover them (V-38)
        t_w = stringWidth(g, FONTB, 9) * s
        c.setFillColor(white); c.setStrokeColor(HexColor("#888888")); c.setLineWidth(0.4 * s)
        c.rect(X + 4 * s, Y - 6 * s, t_w + 4 * s, 10 * s, stroke=1, fill=1)
        c.setFillColor(HexColor("#333333")); c.setFont(FONTB, 9 * s)
        c.drawString(X + 6 * s, Y - 3.4 * s, g)


LEGEND_ITEMS = [("ent", "Entity type"), ("weak", "Weak entity type (double rectangle)"),
                ("dia", "Relationship type"), ("idia", "Identifying relationship (double diamond)"),
                ("mn", "M:N relationship type (shaded)"), ("stub", "Entity of another group (grey, dashed)"),
                ("key", "Key attribute (underlined)"), ("partial", "Partial key (dashed underline)"),
                ("att", "Attribute"), ("comp", "Composite attribute with its parts"),
                ("der", "Derived attribute (dashed oval)"), ("multi", "Multivalued attribute (double oval)"),
                ("isa", "EER specialization circle: d = disjoint"), ("sub", "Subset mark on each subclass line")]


def legend_lines():
    return (["(min,max) next to an entity: each instance of that entity takes part in at least min",
             "and at most max instances of the relationship. (1,1) = exactly one, (0,N) = any number."]
            if NOTATION == "minmax" else
            ["Pages 2-12: 1, N, M on a line = cardinality ratio (EMPLOYEE N : 1 PARKING_LOT = many employees",
             "work at one lot). Role names are written beside the lines of recursive relationships.",
             "Double line = total participation (every instance takes part); single line = partial.",
             "Single line from DEVICE to the circle = partial specialization (a device may be of no subclass)."]) + [
        "Also underlined: other single-attribute keys (UNIQUE). Composite natural keys are listed in R3.",
        "Foreign keys are not drawn as attributes: each one is a relationship here (mapped in R3).",
        "Exclusive choices (for example a payment pays exactly one of session, booking, permit or fine)",
        "are CHECK constraints (listed in the R3 report, section 'Rules and constraints')."]


def draw_legend(c, sc, s, box, st):
    x, y, w, h = box
    X, Y = sc((x, y)); c.setStrokeColor(black); c.setLineWidth(0.5 * s); c.setFillColor(white)
    c.rect(X, Y - h * s, w * s, h * s, stroke=1, fill=1)
    c.setFillColor(black); c.setFont(FONTB, 8 * s)
    X, Y = sc((x + 6, y + 11)); c.drawString(X, Y, "Notation (Elmasri and Navathe, " + ("(min,max)" if NOTATION == "minmax" else "1/N ratios and double lines") + ")")
    yy = y + 18
    rowh = 17
    colw = (w - 12) / 2
    tsz = 6.2
    sst = St(6, 5.6, 5.4, 6, 10, 12)
    for j, (k, t) in enumerate(LEGEND_ITEMS):
        col = j % 2; row = j // 2
        bx = x + 6 + col * colw; by = yy + row * rowh
        sw = 58
        if k in ("ent", "weak", "stub"):
            lab = {"ent": "CUSTOMER", "weak": "INVOICE_LINE", "stub": "GATE"}[k]
            draw_entity(c, (bx, by, sw, 12), dict(kind="weak" if k == "weak" else "entity", label=lab), sst, sc, s, stub=(k == "stub"))
        elif k in ("dia", "idia"):
            draw_diamond(c, (bx - 2, by - 3, sw + 4, 18), "BOOKS" if k == "dia" else "CONTAINS", sst, sc, s, ident=(k == "idia"))
        elif k == "mn":
            draw_diamond(c, (bx - 2, by - 3, sw + 4, 18), "OFFERS", sst, sc, s, fill=GCOLOR[GROUPS[1]])
        elif k == "comp":
            draw_oval(c, bx, by + 1, 28, 10, "full_name", "attr", St(6, 4.6, 5, 6, 10, 12), sc, s)
            for jj, (pt_, py_) in enumerate((("first", by - 3), ("last", by + 7))):
                draw_oval(c, bx + 32, py_ + 0.5, 16, 7, pt_, "part", St(6, 4.2, 5, 6, 7, 12), sc, s)
                A = sc((bx + 28, by + 6)); B = sc((bx + 32, py_ + 4))
                c.setStrokeColor(black); c.setLineWidth(0.4 * s); c.line(A[0], A[1], B[0], B[1])
        elif k in ("key", "partial", "der", "att", "multi"):
            draw_oval(c, bx, by, sw, 12, {"key": "customer_id", "partial": "line_no", "der": "total", "att": "email", "multi": "phone"}[k],
                      {"key": "key", "partial": "partial", "der": "derived", "att": "attr", "multi": "multi"}[k], sst, sc, s)
        elif k == "isa":
            X, Y = sc((bx + 23, by + 6)); c.setFillColor(white); c.setStrokeColor(black); c.setLineWidth(0.6 * s)
            c.circle(X, Y, 6 * s, stroke=1, fill=1)
            c.setFillColor(black); c.setFont(FONTB, 7 * s); c.drawCentredString(X, Y - 2.4 * s, "d")
        elif k == "sub":
            A = sc((bx + 4, by + 6)); B = sc((bx + sw - 4, by + 6))
            c.setStrokeColor(black); c.setLineWidth(0.6 * s); c.line(A[0], A[1], B[0], B[1])
            draw_subset(c, [(bx + 4, by + 6), (bx + sw - 4, by + 6)][::-1], sc, s)
        X, Y = sc((bx + sw + 5, by + 8.5)); c.setFillColor(black); c.setFont(FONT, tsz * s); c.drawString(X, Y, t)
    yy += math.ceil(len(LEGEND_ITEMS) / 2) * rowh + 4
    c.setFont(FONT, tsz * s)
    for j, L in enumerate(legend_lines()):
        X, Y = sc((x + 6, yy + j * 8.4)); c.drawString(X, Y, L)
    return yy + len(legend_lines()) * 8.4  # bottom of the text, for the fit check


def legend_fits(box):
    x, y, w, h = box
    colw = (w - 12) / 2
    worst = max(58 + 5 + stringWidth(t, FONT, 6.2) - colw for k, t in LEGEND_ITEMS)
    worst = max(worst, max(stringWidth(L, FONT, 6.2) - (w - 12) for L in legend_lines()))
    bottom = y + 18 + math.ceil(len(LEGEND_ITEMS) / 2) * 17 + 4 + len(legend_lines()) * 8.4
    return worst, bottom - (y + h)


OV_NOTE = "Page 1 shows only entities, relationships and participation (double line = total). Cardinality ratios, role names and attributes are on the group pages 2-12."
GP_SUB = "Each relationship is drawn once, on its group's page; grey dashed boxes are entities from other groups."


def main():
    out_pdf = f"{OUT}/Makany_ERD{"_minmax" if NOTATION == "minmax" else ""}_A3.pdf"
    PW, PH = landscape(A3)
    pdf = rl_canvas.Canvas(out_pdf, pagesize=landscape(A3))
    pdf.setTitle("PLMS ERD (R2), Elmasri " + ("(min,max)" if NOTATION == "minmax" else "1/N") + " notation")
    pages = []
    if not ONLY or "OV" in ONLY:
        best = None
        for sd in range(SEED, SEED + int(os.environ.get("OV_NSEEDS", "4"))):
            p = overview(sd)
            print("overview seed", sd, "W", int(p["W"]), "H", int(p["H"]), metrics(p), flush=True)
            if best is None or score(p) < score(best):
                best = p
        ov = best
        print("overview chosen:", metrics(ov), "parallel pairs:", [(ov["rels"][a_]["name"] if isinstance(a_, int) else a_, ov["rels"][b_]["name"] if isinstance(b_, int) else b_, o_) for a_, b_, o_ in ov["res"]["par"]])
        wl, hl = legend_fits(ov["legend"])
        print("legend overflow (units, <=0 is fine): width", round(wl, 1), "height", round(hl, 1))
        s = min((PW - 2 * MARGIN) / ov["W"], (PH - 2 * MARGIN) / ov["H"])
        sc = scaler(ov["H"], s, (PW - ov["W"] * s) / 2, (PH - ov["H"] * s) / 2)
        draw_frames(pdf, sc, ov["frames"], s)
        draw_page(pdf, ov["nodes"], ov["xy"], ov["rels"], ov["res"], ov["st"], sc, s)
        draw_frames(pdf, sc, ov["frames"], s, titles=True)
        X, Y = sc((12, 18)); pdf.setFont(FONTB, 17 * s); pdf.setFillColor(black)
        pdf.drawString(X, Y, "Makany Parking Lot Management System (PLMS): ER Diagram (R2), overview")
        X, Y = sc((12, 33)); pdf.setFont(FONT, 9 * s)
        sub = f"{len(ENTS)} entity types and {len(CRELS)} relationship types ({len(M['entities'])} tables in R3) in 11 groups. E-JUST Database Systems, Fall 2026, CNC Sec 2."
        pdf.drawString(X, Y, sub)
        X, Y = sc((12, 46)); pdf.setFont(FONTB, 9.5 * s)
        pdf.drawString(X, Y, OV_NOTE)
        draw_legend(pdf, sc, s, ov["legend"], ov["st"])
        pdf.showPage()
        print("overview scale", round(s, 3), "pt/unit")
        pages.append(("ER overview (all entities)", ov, [(12, 4, 1400, 20, "<b>Makany Parking Lot Management System (PLMS): ER Diagram (R2), overview</b>", 16),
                                                        (12, 24, 1400, 14, html.escape(sub), 9), (12, 38, 1400, 14, "<b>" + html.escape(OV_NOTE) + "</b>", 9),
                                                        (ov["legend"][0], ov["legend"][1], ov["legend"][2], ov["legend"][3],
                                                         "<b>Notation</b><br>" + "<br>".join(html.escape(t) for _, t in LEGEND_ITEMS) + "<br>" + "<br>".join(html.escape(L) for L in legend_lines()), 6)]))
    for g in GROUPS:
        if ONLY and g[0] not in ONLY:
            continue
        bg = None
        for sd in range(1, int(os.environ.get('GP_NSEEDS', '4')) + 1):
            p = group_page(g, sd)
            if bg is None or score(p) < score(bg):
                bg = p
        print(g, "nodes", len(bg["nodes"]), "W", int(bg["W"]), "H", int(bg["H"]), metrics(bg), flush=True)
        if bg["res"]["par"]:
            print("   parallel pairs:", [(bg["rels"][a]["name"] if isinstance(a, int) else a, bg["rels"][b]["name"] if isinstance(b, int) else b, ov_) for a, b, ov_ in bg["res"]["par"]])
        s2 = min((PW - 2 * MARGIN) / bg["W"], (PH - 2 * MARGIN) / bg["H"])
        sc2 = scaler(bg["H"], s2, (PW - bg["W"] * s2) / 2, (PH - bg["H"] * s2) / 2)
        draw_page(pdf, bg["nodes"], bg["xy"], bg["rels"], bg["res"], bg["st"], sc2, s2, stubs=bg["stubs"])
        X, Y = sc2((12, 22)); pdf.setFont(FONTB, 18 * s2); pdf.setFillColor(black)
        pdf.drawString(X, Y, f"PLMS ER Diagram (R2): group {g}")
        X, Y = sc2((12, 42)); pdf.setFont(FONT, 10 * s2)
        pdf.drawString(X, Y, GP_SUB)
        pdf.showPage()
        print("   scale", round(s2, 3), "pt/unit")
        pages.append((f"Group {g}", bg, [(12, 4, 1400, 24, f"<b>PLMS ER Diagram (R2): group {html.escape(g)}</b>", 16),
                                         (12, 30, 1400, 16, html.escape(GP_SUB), 10)]))
    pdf.save()
    xml = ['<mxfile host="plms-generator" type="device">']
    for pid, (title, p, notes) in enumerate(pages):
        notes = list(notes) + [(round(b[0], 1), round(b[1], 1), round(b[2] + 4, 1), round(b[3], 1), html.escape(t), sz)
                               for b, t, sz, f in p["res"].get("texts", [])]
        xml.append(drawio_page(pid, title, p["W"], p["H"], p["nodes"], p["xy"], p["rels"], p["res"], p["st"],
                               stubs=p.get("stubs", ()), frames=p.get("frames", ()), notes=notes))
    xml.append("</mxfile>")
    open(f"{OUT}/plms_erd{"_minmax" if NOTATION == "minmax" else ""}.drawio", "w").write("\n".join(xml))
    json.dump(dict(entities=ENTS, relationships=[dict(name=r["name"], ends=r["ends"], total=r["total"], identifying=r["ident"], mn=r["mn"],
                                                      attributes=[a[0] for a in r["attrs"]], group=r["group"], trace=r["trace"]) for r in CRELS],
                   weak={k: v[1] for k, v in WEAK.items()}, mn_tables=MN, multivalued=MULTI, derived=DERIVED,
                   specializations=[dict(superclass="DEVICE", subclasses=SUBS, disjoint=True, total=False,
                                         defining_attribute="device_kind", mapping="option 8A (superclass table + one table per subclass)")],
                   notation=NOTATION),
              open(f"{OUT}/data/er_conceptual.json", "w"), indent=1)
    print("done")


if __name__ == "__main__":
    main()
