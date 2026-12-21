"""Build the R3 mapping + normalization report (docx) from model.json and er_conceptual.json.
Usage: python3 -I report.py <model.json> <er_conceptual.json> <out.docx>
Every count printed is computed from the two JSON files; nothing is typed by hand.
"""
import os
import re
import sys, json
from docx import Document
from docx.shared import Pt, Cm, Mm
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

M = json.load(open(sys.argv[1]))
C = json.load(open(sys.argv[2]))
OUT = sys.argv[3]
ENT = {e["name"]: e for e in M["entities"]}
RELS = M["relationships"]
ER = C["relationships"]
WEAK = C["weak"]; MN = C["mn_tables"]; MULTI = C["multivalued"]; DERIVED = C["derived"]
SPEC = C["specializations"]
SUB = [r["child"] for r in RELS if r["kind"] == "ISA"]
UNARY = [r for r in RELS if r["parent"] == r["child"]]
RULES = M["rules"]; INDEXES = M["indexes"]
N_ENT_ER = len(C["entities"]); N_REL_ER = len(ER)
N_REL = len(M["entities"]); N_ATT = sum(len(e["attributes"]) for e in M["entities"])
N_FK = sum(1 for e in M["entities"] for a in e["attributes"] if a["fk"])
N_DERIVED = sum(len(v) for v in DERIVED.values()); N_DERIVED_ENT = len(DERIVED)
N_COMPOSITE_PK = sum(1 for e in M["entities"] if sum(a["pk"] for a in e["attributes"]) > 1)
N_ER_PAGES = 1 + len(M["groups"])


def ends(r):
    return tuple(x[1] for x in r["ends"])


ER_11 = [r for r in ER if ends(r) == ("1", "1")]
ER_1N = [r for r in ER if not r["mn"] and set(ends(r)) == {"1", "N"}]
ER_MN = [r for r in ER if r["mn"]]
ER_ID = [r for r in ER if r["identifying"]]
assert len(ER_11) + len(ER_1N) + len(ER_MN) == N_REL_ER
# every 1:1 and 1:N gives one FK, every M:N two, every multivalued table one, every subclass one
assert len(ER_11) + len(ER_1N) + 2 * len(ER_MN) + len(MULTI) + len(SUB) == N_FK, "FK arithmetic does not close"
assert N_ENT_ER + len(MN) + len(MULTI) == N_REL

# stored values kept on purpose (section 6.3): 8 historical snapshots and 4 deliberate caches
SNAP = [
    ("PAYMENT", "base_amount", "The amount owed for the item at payment time: the BR-01 fee, the reservation price, the plan price or the fine.",
     "Tariffs, plan prices and fines can change later; a paid receipt must not. The value depends on payment_id."),
    ("PAYMENT", "discount_value", "The discount given at payment time (a percent of base_amount or a fixed amount).",
     "DISCOUNT rows are edited in place (not versioned), so the discount given that day depends on payment_id, not on discount_id."),
    ("VIOLATION", "fine_amount", "The fine at issue time, copied from VIOLATION_TYPE.default_fine.",
     "default_fine can change later; the fine already issued must not. violation_type_id does not determine fine_amount over time."),
    ("INVOICE_LINE", "line_amount", "The amount billed on the line.",
     "An issued invoice must stay as issued. The invoice total is SUM(line_amount) and is derived, not stored."),
    ("RESERVATION", "quoted_price", "The price paid at booking.",
     "Same case as Lab 1's model answer \"Total Price: persisted at booking time\"."),
    ("CHARGING_SESSION", "charging_cost", "energy_kwh times the charger's price per kWh at charging time.",
     "EV_CHARGER.price_per_kwh is the current price and is edited in place, so {device_id, energy_kwh} does not determine the cost over time."),
    ("PARKING_SESSION", "tariff_id", "WHICH tariff applied: the tariff of the space's zone valid at entry time (checked at insert by R08).",
     "It records which tariff version was used, so a later edit of the TARIFF dates cannot reprice an old stay and the fee function needs one lookup (R08 checks it at insert). The amount itself is frozen in PAYMENT.base_amount, because TARIFF_RULE prices are edited in place."),
    ("SPACE_OCCUPANCY_LOG", "parking_space_id", "The space where the status change happened.",
     "A sensor can be moved to another space later, so device_id does not determine parking_space_id over time. R17 checks at insert that it equals the sensor's space."),
]
CACHE = [
    ("PARKING_SPACE", "space_status", "R19",
     "Derivable from the latest SPACE_OCCUPANCY_LOG row, active SPACE_BLOCK rows and reservations.",
     "The live availability board (FR-11) reads one column per space instead of a four-table query.",
     "If not kept in step it disagrees with the log (update anomaly). TRG_SPACE_STATUS and a scheduled job keep it in step."),
    ("DEVICE", "parking_lot_id", "R15",
     "Derivable for sensors and EV chargers (space > zone > level > lot) and for gate cameras (gate > lot).",
     "Kiosks and OTHER devices have no space or gate, so the column is their only lot link; one FK serves every device.",
     "For sensors, chargers and gate cameras it could disagree with the space's or gate's lot. TRG_DEVICE_LOT rejects such a row."),
    ("PAYMENT", "tax_amount", "R20",
     "ROUND((base_amount - discount_value) x tax_rate / 100, 2), because the TAX row it used is frozen once a payment refers to it (R20).",
     "The receipt prints one legally rounded amount, and the revenue and tax reports sum a single column.",
     "A hand edit could make it differ from the rate. R20 freezes the rate; no trigger compares the amount, but the data check (check_data.py) recomputes it for every payment with a tax (known limit)."),
    ("PAYMENT_TRANSACTION", "amount", None,
     "The total of its payment: base_amount - discount_value + tax_amount.",
     "It records what was sent to the gateway in that attempt, kept even for declined attempts, so reconciliation with the bank needs no join.",
     "Every attempt asks for the whole payment total, but no trigger forces it; the data check compares them for every attempt (known limit)."),
]
for t_, c_, *_ in SNAP + CACHE:
    assert any(a["name"] == c_ for a in ENT[t_]["attributes"]), f"{t_}.{c_} missing from model.json"
assert len(SNAP) == 8 and len(CACHE) == 4
RULE_IDS = {r["id"]: r for r in RULES}
for _, _, rid, *_ in CACHE:
    assert rid is None or rid in RULE_IDS

# ---------------------------------------------------------------- document setup (A4)
doc = Document()
st = doc.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(10.5)


def set_page(sec, landscape=False):
    sec.orientation = WD_ORIENT.LANDSCAPE if landscape else WD_ORIENT.PORTRAIT
    sec.page_width, sec.page_height = (Mm(297), Mm(210)) if landscape else (Mm(210), Mm(297))
    sec.left_margin = sec.right_margin = Cm(2); sec.top_margin = sec.bottom_margin = Cm(1.8)


def footer(sec):
    p = sec.footer.paragraphs[0]
    p.text = ""
    r = p.add_run("PLMS R3: mapping and normalization. Page "); r.font.size = Pt(8)
    fld = OxmlElement("w:fldSimple"); fld.set(qn("w:instr"), "PAGE")
    rr = OxmlElement("w:r"); rpr = OxmlElement("w:rPr"); sz = OxmlElement("w:sz"); sz.set(qn("w:val"), "16"); rpr.append(sz); rr.append(rpr)
    tt = OxmlElement("w:t"); tt.text = "1"; rr.append(tt); fld.append(rr); p._p.append(fld)


for s in doc.sections:
    set_page(s); footer(s)


def shade(cell, hexc):
    tcPr = cell._tc.get_or_add_tcPr(); sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear"); sh.set(qn("w:color"), "auto"); sh.set(qn("w:fill"), hexc); tcPr.append(sh)


def repeat_header(row):
    trPr = row._tr.get_or_add_trPr(); h = OxmlElement("w:tblHeader"); h.set(qn("w:val"), "true"); trPr.append(h)


def table(headers, rows, widths=None, size=9, mono_cols=()):
    t = doc.add_table(rows=1, cols=len(headers)); t.style = "Table Grid"
    for i, h in enumerate(headers):
        c = t.rows[0].cells[i]; c.text = ""; r = c.paragraphs[0].add_run(h); r.bold = True; r.font.size = Pt(size); shade(c, "D9E2F3")
    repeat_header(t.rows[0])
    for row in rows:
        tr = t.add_row()
        trPr = tr._tr.get_or_add_trPr(); cs = OxmlElement("w:cantSplit"); cs.set(qn("w:val"), "true"); trPr.append(cs)
        cells = tr.cells
        for i, v in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            if isinstance(v, list):  # rich runs
                for txt, fmt in v:
                    rr = p.add_run(txt); rr.font.size = Pt(size)
                    rr.underline = "u" in fmt; rr.italic = "i" in fmt; rr.bold = "b" in fmt
            else:
                rr = p.add_run(str(v)); rr.font.size = Pt(size)
                if i in mono_cols:
                    rr.font.name = "Courier New"; rr.font.size = Pt(size - 1)
    if widths:
        t.autofit = False
        grid = t._tbl.tblGrid
        for i, gc in enumerate(grid.findall(qn("w:gridCol"))):
            gc.set(qn("w:w"), str(int(widths[i] * 567)))
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    doc.add_paragraph()
    return t


def H(t, l=1):
    doc.add_heading(t, level=l)


def P(t, b=False, i=False):
    p = doc.add_paragraph(); r = p.add_run(t); r.bold = b; r.italic = i; return p


def PR(runs):
    """paragraph from (text, fmt) runs; fmt letters b/i/u"""
    p = doc.add_paragraph()
    for txt, fmt in runs:
        r = p.add_run(txt); r.bold = "b" in fmt; r.italic = "i" in fmt; r.underline = "u" in fmt
    return p


def B(t):
    doc.add_paragraph(t, style="List Bullet")


def rel_runs(n, with_fk=True):
    e = ENT[n]; runs = [(n + "(", "b")]
    for k, a in enumerate(e["attributes"]):
        fmt = ("u" if a["pk"] else "") + ("i" if a["fk"] else "")
        runs.append((a["name"], fmt))
        if a["fk"] and with_fk:
            runs.append(("→" + a["fk"], ""))
        if k < len(e["attributes"]) - 1:
            runs.append((", ", ""))
    runs.append((")", "b"))
    return runs


def rel_para(n, size=9.5):
    p = doc.add_paragraph()
    for txt, fmt in rel_runs(n):
        r = p.add_run(txt); r.font.size = Pt(size); r.underline = "u" in fmt; r.italic = "i" in fmt; r.bold = "b" in fmt
    p.paragraph_format.space_after = Pt(2)


def small_rel(name, cols, pk):
    """an intermediate relation of a worked example: name(cols) with the pk underlined"""
    runs = [(name + "(", "b")]
    for k, c in enumerate(cols):
        runs.append((c, "u" if c in pk else ""))
        if k < len(cols) - 1:
            runs.append((", ", ""))
    runs.append((")", "b"))
    p = PR(runs); p.paragraph_format.left_indent = Cm(0.8); p.paragraph_format.space_after = Pt(1)


def pk_of(n):
    return [a["name"] for a in ENT[n]["attributes"] if a["pk"]]


def col(n, c):
    return next(a for a in ENT[n]["attributes"] if a["name"] == c)


def er_rel(name):
    r = next((x for x in ER if x["name"] == name), None)
    assert r is not None, name
    return r


# section numbers used in cross references
S_SUM, S_NOT, S_LEC, S_MAP, S_RULES, S_NORM, S_FINAL = range(1, 8)
S_DEF, S_EX, S_STORED, S_CHECK = (f"{S_NORM}.{k}" for k in range(1, 5))

# ---------------------------------------------------------------- title
doc.add_heading("PLMS: mapping the ERD to relations and normalizing them to 3NF (R3)", 0)
P("Makany Parking Lot Management System. Database Systems (CNC 314), E-JUST, Fall 2026, CNC section 2, Dr. Mohamed Issa. "
  "Textbook: Elmasri and Navathe. Covers the mapping of the ERD (R2) to the relational schema (R3) and its normalization. "
  "Hand-in copy, 22 December 2026.", i=True)

H(f"{S_SUM}. Summary")
table(["Item", "Count", "Where"], [
    ["Entity types on the ERD (rectangles, incl. the weak entities and the DEVICE subclasses)", N_ENT_ER, "r2/Makany_ERD_A3.pdf"],
    ["Relationship types on the ERD (diamonds), plus " + str(len(SPEC)) + " specialization circle", N_REL_ER, "same"],
    ["   of which 1:1 / 1:N / M:N", f"{len(ER_11)} / {len(ER_1N)} / {len(ER_MN)}", "same"],
    ["Weak entity types (identifying relationships)", len(WEAK), "same"],
    [f"Derived attributes (dashed ovals, not stored), on {N_DERIVED_ENT} entity types", N_DERIVED, "same"],
    ["Multivalued attributes (double ovals)", len(MULTI), "same"],
    ["Relations after mapping", N_REL, "r3/Makany_mapping_A3.pdf, section " + str(S_FINAL)],
    ["Attributes (columns)", N_ATT, "r2/data/attributes.csv"],
    ["Foreign keys", N_FK, "r2/data/relationships.csv, Appendix A"],
    ["Relations with a composite primary key", N_COMPOSITE_PK, f"section {S_MAP}"],
    ["Arc CHECK constraints / cross-row rules / function-based unique indexes",
     f"{sum(len(e['arcs']) for e in M['entities'])} / {len(RULES)} / {len(INDEXES)}", f"section {S_RULES}"],
], widths=[10, 2.2, 4.8])
P(f"Why {N_ENT_ER} entity types on the ERD but {N_REL} tables: the {len(MN)} M:N relationships ({', '.join(MN.values())}) are diamonds on the ERD and become "
  f"tables only in mapping step 5, and the {len(MULTI)} multivalued attributes (operator phone, customer phone, violation photo, incident photo) are double ovals "
  f"on the ERD and become tables in step 1. {N_ENT_ER} + {len(MN)} + {len(MULTI)} = {N_REL}.")
P(f"Why {N_REL_ER} relationship types but {N_FK} foreign keys: each 1:1 and each 1:N relationship gives one FK ({len(ER_11)} + {len(ER_1N)} = {len(ER_11) + len(ER_1N)}), "
  f"each M:N gives two ({2 * len(ER_MN)}), each multivalued table gives one ({len(MULTI)}) and each DEVICE subclass gives one ({len(SUB)}). "
  f"{len(ER_11) + len(ER_1N)} + {2 * len(ER_MN)} + {len(MULTI)} + {len(SUB)} = {N_FK}.")

# ---------------------------------------------------------------- notation
H(f"{S_NOT}. ERD notation (lecture rules)")
P("The ERD uses the Chen notation of Elmasri and Navathe with cardinality ratios (1 / N / M) on each line and a double line for total participation, "
  "the style followed in the labs.")
table(["File", "Notation", "Pages"], [
    ["r2/Makany_ERD_A3.pdf (editable: r2/plms_erd.drawio)", "Cardinality ratio 1 / N / M on each line, double line = total participation (Lecture 3 style, Fig 3.2)",
     f"{N_ER_PAGES} A3 pages: page 1 overview map, pages 2 to {N_ER_PAGES} one group each (A to {chr(ord('A') + len(M['groups']) - 1)})"],
], widths=[5, 7, 5])
P("Symbols used (Elmasri chapters 3 and 4):")
sp = SPEC[0]
for s in ["Rectangle = entity type; double rectangle = weak entity type (" + ", ".join(WEAK) + ").",
          "Diamond = relationship type; double diamond = identifying relationship of a weak entity.",
          "Oval = attribute; underlined = key; dashed underline = partial key of a weak entity; double oval = multivalued (phone_number, photo_url); "
          "dashed oval = derived (computed, not stored).",
          f"Circle with d = {'disjoint' if sp['disjoint'] else 'overlapping'} specialization of {sp['superclass']} into {', '.join(sp['subclasses'])} "
          f"({'total' if sp['total'] else 'partial: other devices exist'}). This is EER (Elmasri chapter 4), an extension beyond the lectures.",
          "Reading 1/N: the label next to E is the maximum of the other side; a double line means every E must take part (total participation), a single line means it may not (partial)."]:
    B(s)

# ---------------------------------------------------------------- lecture rules on the ERD
H(f"{S_LEC}. Lecture rules applied to the ERD")
table(["What the ERD shows", "Lecture rule", "Why"], [
    ["Operator phone and customer phone are multivalued attributes (double ovals). A customer has one or more numbers; an operator zero or more.",
     "Multivalued attribute (Lecture 3); mapped in Lab 4 step 1 to its own relation", "One phone column would force a list in one cell or lose numbers (1NF, Lecture 6)."],
    ["Violation and incident photos are multivalued attributes (double ovals), mapped to VIOLATION_PHOTO and INCIDENT_PHOTO.",
     "Same rule", "An officer or a guard attaches several photos to one violation or incident. Employee and merchant phones stay single columns: one work number is enough, so a separate table could be reduced away."],
    ["Weak entities, M:N tables and multivalued tables have composite primary keys, e.g. INVOICE_LINE(invoice_id, line_no), LOT_AMENITY(parking_lot_id, amenity_id).",
     "Lab 4 steps 2 and 5 (PK = owner key + partial key; PK = both FKs); Lecture 5 p23 (owner key + value)", "Matches the mapping steps exactly; the PK itself enforces the uniqueness."],
    [f"{N_DERIVED} derived attributes on {N_DERIVED_ENT} entity types are dashed ovals, e.g. PARKING_SESSION.duration_min, PARKING_LOT.capacity, INVOICE.invoice_total.",
     "Lab 4 p10: \"In the most cases Derived attribute not be stored in DB\"", "They are computed by queries or views. Storing them would let the stored and the computed value disagree (update anomaly)."],
    ["Entities with their own identifier are strong even when they depend on another entity for existence (PAYMENT_TRANSACTION, MAINTENANCE_LOG, PEAK_PERIOD).",
     "Lecture 3 p33: a weak entity is \"an entity that does not have a key attribute and that is identification-dependent on another entity type\"", "Only entities without a key of their own are drawn weak; see step 2."],
    ["The ERD is drawn in 1 / N / M with double lines for total participation.", "Lab and lecture notation (Fig 3.2)", "It is the style the labs follow, so the TA reads it the same way as the lab examples."],
], widths=[6.5, 4.5, 6])

# ---------------------------------------------------------------- mapping
H(f"{S_MAP}. Mapping the ERD to relations (Lab 4 steps)")
P("The steps follow Lab 4's numbering: 1 regular entity types (with their composite, multivalued and derived attributes), 2 weak entity types, "
  "3 binary 1:1, 4 binary 1:N, 5 binary M:N, 6 n-ary, 7 unary. Each step lists every relation or foreign key it produced, and Appendix A lists "
  "all foreign keys one by one with their step. The mapping diagram r3/Makany_mapping_A3.pdf draws every relation in the Figure 5.7 style: "
  "name above a row of boxes, primary key underlined, an arrow from each foreign key to the key it references.")

strong = [e["name"] for e in M["entities"] if e["name"] not in WEAK and e["name"] not in MN and e["name"] not in MULTI and e["name"] not in SUB]
H("Step 1: regular (strong) entity types", 2)
P(f"{len(strong)} strong entity types become relations with their simple attributes; the key becomes the primary key and any other key "
  "becomes a UNIQUE candidate key. A composite attribute keeps only its parts (Lab 4 p8): the composite name of CUSTOMER and EMPLOYEE becomes first_name, last_name. "
  f"The {len(SUB)} DEVICE subclasses are mapped with the specialization below.")
P(", ".join(strong), i=True)
P("Step 1, multivalued attributes (Lab 4 p9, Lecture 5 p23): each becomes its own relation with the owner's key as a foreign key; "
  "the primary key is the owner key plus the value.", b=False)
rows = [[f"{o}.{v}", t_, " + ".join(pk_of(t_))] for t_, (o, v) in MULTI.items()]
table(["Multivalued attribute", "New relation", "Primary key"], rows, widths=[6.2, 4.4, 6.4])
P(f"Step 1, derived attributes (Lab 4 p10): not mapped to columns. The {N_DERIVED} derived attributes are: "
  + "; ".join(f"{k}: {', '.join(v)}" for k, v in DERIVED.items()) + ". They are computed in views and reports.")

H("Step 2: weak entity types", 2)
rows = []
for w, pk in WEAK.items():
    owner = [a["fk"] for a in ENT[w]["attributes"] if a["pk"] and a["fk"]][0]
    idrel = next(r["name"] for r in ER_ID if any(x[0] == w for x in r["ends"]))
    rows.append([w, owner, idrel, ", ".join(pk), " + ".join(pk_of(w))])
table(["Weak entity", "Owner", "Identifying relationship", "Partial key", "Primary key of the relation"], rows, widths=[3.4, 3.2, 3.4, 2.6, 4.4])
P("Lab 4 step 2: the owner's key comes in as a foreign key, and the primary key is the partial key plus the owner's key. "
  "Each owner FK is declared ON DELETE CASCADE, because a weak entity cannot exist without its owner (delete policy below).")
P("Weak or strong (Lecture 3 p33): a weak entity is \"an entity that does not have a key attribute and that is identification-dependent on another "
  "entity type\". PAYMENT_TRANSACTION, MAINTENANCE_LOG and PEAK_PERIOD also exist only with their payment, task or tariff, but each has its "
  "own identifier (payment_transaction_id, maintenance_log_id, peak_period_id), so they are strong entity types with a total 1:N relationship.")

H("Step 3: binary 1:1 relationships", 2)
ONE = [r for r in RELS if r["kind"] == "1:1"]
both_partial_11 = [r for r in ER_11 if not any(r["total"]) and r["ends"][0][0] != r["ends"][1][0]]
P("Lab 4 (p13 to p16): both sides total → merge the two into one relation; one side total → put the FK on the total (mandatory) side. "
  "For both sides partial Lab 4 creates a third relation, while Lecture 5 p14 says a 1:1 \"can be implemented by adding a foreign key to either "
  "of the participating entity tables\". We use the Lecture 5 form for the " + str(len(both_partial_11)) + " both-partial 1:1 relationships "
  "(reasons under step 4). Every FK below has a UNIQUE constraint, which is what keeps the relationship 1:1.")
explain = {
    ("PARKING_SPACE", "EV_CHARGER"): ("charger total, space partial", "FK on EV_CHARGER (mandatory side)", "Lab 4 p13, p15"),
    ("PARKING_SPACE", "SENSOR"): ("sensor total, space partial", "FK on SENSOR (mandatory side)", "Lab 4 p13, p15"),
    ("PARKING_SESSION", "TICKET"): ("ticket total, session partial (permit and plate-read sessions have no paper ticket)", "FK on TICKET", "Lab 4 p13, p15; not merged because most sessions would have empty ticket columns"),
    ("TICKET", "LOST_TICKET_REPORT"): ("report total, ticket partial", "FK on LOST_TICKET_REPORT", "Lab 4 p13, p15"),
    ("PARKING_SESSION", "VALET_REQUEST"): ("request total, session partial", "FK on VALET_REQUEST", "Lab 4 p13, p15"),
    ("PARKING_SESSION", "PLATE_RECOGNITION_EVENT"): ("both partial (a camera read may not match a session)", "Nullable UNIQUE FK on PLATE_RECOGNITION_EVENT", "Lecture 5 p14 (FK in either table); placed on the side created later"),
    ("RESERVATION", "PARKING_SESSION"): ("both partial (no-show reservation; walk-in session)", "Nullable UNIQUE FK on PARKING_SESSION", "Lecture 5 p14; the session is created after the reservation"),
    ("EMPLOYEE", "USER_ACCOUNT"): ("both partial; an account belongs to exactly one employee OR customer (arc)", "Nullable UNIQUE FK on USER_ACCOUNT", "Lecture 5 p14; the arc CHECK makes the account side total over the arc"),
    ("CUSTOMER", "USER_ACCOUNT"): ("same arc as above", "Nullable UNIQUE FK on USER_ACCOUNT", "Same"),
    ("PARKING_SESSION", "PAYMENT"): ("both partial; a payment is for exactly one of session, reservation, permit, violation (arc)", "Nullable UNIQUE FK on PAYMENT", "Lecture 5 p14; total over the arc; a session is paid at most once"),
    ("VIOLATION", "PAYMENT"): ("same arc as above", "Nullable UNIQUE FK on PAYMENT", "Same; a fine is paid once"),
    ("ACCESS_CREDENTIAL", "ACCESS_CREDENTIAL"): ("unary, both partial", "Recursive FK replaces_credential_id", "Listed again under step 7"),
}
rows = []
for r in ONE:
    ex = explain.get((r["parent"], r["child"]))
    assert ex, ("no 1:1 explanation for", r["parent"], r["child"])
    rows.append([f'{r["parent"]} – {r["child"]}', ex[0], ex[1] + f' ({r["fk"]})', ex[2]])
table(["1:1 relationship", "Participation", "Result", "Reason"], rows, widths=[4.6, 4.0, 4.8, 3.6], size=8)
P("No 1:1 has both sides total, so no merge was needed." if not any(all(r["total"]) for r in ER_11) else "")

# step 4: non-recursive, non-identifying 1:N between two entity types (not the M:N or multivalued FKs)
ONEN = [r for r in RELS if r["kind"] == "1:N" and r["parent"] != r["child"] and not r["identifying"]
        and r["child"] not in MN and r["child"] not in MULTI]
opt = [r for r in ONEN if r["parent_min"] == 0]
tot = [r for r in ONEN if r["parent_min"] >= 1]
for r in ONEN:  # the NOT NULL flag must agree with the participation
    assert col(r["child"], r["fk"])["not_null"] == (r["parent_min"] >= 1), (r["child"], r["fk"])
er_step4 = [r for r in ER_1N if not r["identifying"] and r["ends"][0][0] != r["ends"][1][0]]
assert len(er_step4) == len(ONEN) and sum(1 for r in er_step4 if r["total"][1]) == len(tot)
H("Step 4: binary 1:N relationships", 2)
P(f"{len(ONEN)} non-recursive 1:N relationships (the {len(ER_ID)} identifying ones were mapped in step 2). In each, the key of the 1-side goes "
  f"into the N-side relation as a foreign key (Lab 4 p17; Lecture 5 p16; Elmasri step 4). In {len(tot)} of them the N side is total, so the FK is "
  f"NOT NULL. In {len(opt)} the N side is partial, so the FK allows NULL.")
for nm, why in [("BOOKED_FOR", "every reservation is for one vehicle, given at booking (N side total)"),
                ("BILLS_ALLOCATION", "a line may bill one month of a corporate allocation; it is one of the 4 arc columns"),
                ("DETECTS", "NULL means the status was changed by staff, not by a sensor"),
                ("HAS_CITY", "every city is in a country (CITY total); a country may have no city, e.g. one used only for foreign plates (COUNTRY partial)")]:
    r = er_rel(nm); p_, c_ = r["ends"][0][0], r["ends"][1][0]
    m = next(x for x in ONEN if x["parent"] == p_ and x["child"] == c_)
    B(f"{nm} ({p_} 1 : N {c_}): {c_}.{m['fk']} {'NOT NULL' if m['parent_min'] else 'NULL allowed'}; {why}.")
P("Partial N side: nullable FK, not a third table.", b=True)
P(f"Lecture 5 p16 maps every 1:N the same way: \"the foreign key is added to the table on the 'many' side of the relationship, referencing the "
  f"primary key of the 'one' side\"; Elmasri's step 4 and the COMPANY example (Super_ssn, a nullable FK) do the same, and Lecture 5 p14 allows the FK "
  f"in either table for a 1:1. Lab 4 (p16 for 1:1, p19 for 1:N) maps a partial side to a separate third relation instead. That design is also "
  f"correct; its benefit is that no FK column is ever NULL (Lecture 6, Guideline 3: as few NULLs as possible). We use the nullable FK because the "
  f"third-table form would add {len(opt)} tables for the 1:N relationships alone (plus {len(both_partial_11)} for the both-partial 1:1s), "
  f"and every lookup of the parent would need one more join, while it stores exactly the same facts. The {len(opt)} nullable FKs are:")
P(", ".join(f'{r["child"]}.{r["fk"]}' for r in opt), i=True)
one_side_total = [r for r in ER if not r["mn"] and r["ends"][0][1] == "1" and r["total"][0] and r["ends"][0][0] != r["ends"][1][0]]
P(f"Total participation on the 1-side ({', '.join(r['name'] for r in one_side_total)}, and a customer's phone) cannot be enforced by a foreign key, "
  "which only constrains the N side. It is cross-row rule R23 (section " + str(S_RULES) + "): the parent and its first child are saved in one "
  "transaction by the application, and a check query lists any parent without children.")

H("Step 5: binary M:N relationships", 2)
rows = []
for t_, rel in MN.items():
    e = ENT[t_]
    rows.append([rel, t_, " + ".join(pk_of(t_)), ", ".join(a["name"] for a in e["attributes"] if not a["pk"]) or "none"])
table(["Relationship", "New relation", "Primary key (both FKs)", "Relationship attributes"], rows, widths=[3.4, 4, 5.6, 4])
hist = [e["name"] for e in M["entities"] if e["name"] in ("CUSTOMER_VEHICLE", "PERMIT_VEHICLE", "EMPLOYEE_SHIFT", "CORPORATE_ALLOCATION", "WAITLIST", "EXCHANGE_RATE")]
P(f"{len(hist)} more tables also link two entity types but keep their own id: {', '.join(hist)}. They are drawn as entity types, not diamonds, "
  "because the same pair can appear again on another date (a car leaves a permit and comes back). Their real candidate key is the two FKs plus "
  "the date, enforced with UNIQUE; Lab 1's model answers allow such an id for an association table (\"the composite ... can also be used\").")

H("Step 6: n-ary (ternary) relationships", 2)
P("None. Every fact in the requirements links two entity types, or links more than two through an entity that has its own identity and attributes. "
  "For example a parking session links a vehicle, a space and a tariff, but it also has entry and exit times and is referenced by tickets and payments, "
  "so it is an entity type with three 1:N relationships, not a ternary diamond.")

H("Step 7: unary (recursive) relationships", 2)
rows = [[r["child"], r["label"] or "", r["kind"], r["fk"], "NULL allowed (the top of the chain has none)"] for r in UNARY]
table(["Entity", "Relationship", "Ratio", "Recursive FK", "Note"], rows, widths=[3.6, 2.6, 1.4, 4, 5.4])

H("Extension beyond the lectures: specialization (EER)", 2)
r16 = RULE_IDS["R16"]
P(f"{sp['superclass']} is the superclass; {', '.join(sp['subclasses'])} are {'disjoint' if sp['disjoint'] else 'overlapping'}, "
  f"{'total' if sp['total'] else 'partial'} subclasses, with defining attribute {sp['defining_attribute']}. Specialization is EER "
  "(Elmasri chapter 4) and its mapping is Elmasri chapter 9 step 8; neither is in the lectures or Lab 4, so it is marked here as an extension. "
  "We use option 8A: one relation for the superclass and one per subclass, each subclass keyed by device_id, which is also its FK to DEVICE. "
  "8A fits because the subclasses have different attributes and relationships (a charger has a space and charging sessions, a kiosk takes "
  "payments); option 8B is ruled out by a partial specialization, and 8C/8D would leave many NULL columns.")
B(f"Disjoint: enforced by trigger {r16['object']} (rule {r16['id']}): a subclass row is accepted only if DEVICE.{sp['defining_attribute']} "
  "names that subclass, so a device can sit in at most one subclass table.")
B(f"Partial: devices of kind 'OTHER' have no subclass row, and a DEVICE row needs no subclass row.")
B("Each subclass FK is ON DELETE CASCADE: the subclass row is part of the device.")

H("Delete policy of every foreign key", 2)
casc = [r for r in RELS if r["on_delete"] == "CASCADE"]
noact = [r for r in RELS if r["on_delete"] == "NO ACTION"]
other = [r for r in RELS if r["on_delete"] not in ("CASCADE", "NO ACTION")]
assert not other and len(casc) + len(noact) == N_FK
P("Lecture 4 p38: \"one of the above options [restrict, cascade, set null] must be specified during database design for each foreign key "
  f"constraint\". All {N_FK} FKs have an action in model.json: {len(casc)} are ON DELETE CASCADE, the other {len(noact)} restrict "
  "(Oracle's default, NO ACTION: the parent row cannot be deleted while rows refer to it, which protects history and money records). "
  "SET NULL is not used. Oracle has no ON UPDATE CASCADE; the surrogate primary keys are never updated, so nothing needs to propagate.")
grouped = {}
for r in casc:                                           # one row per reason, so the same sentence is not printed on every row
    grouped.setdefault(r["on_delete_reason"], []).append(r)
rows = [[", ".join(f'{r["child"]}.{r["fk"]}' for r in g), ", ".join(dict.fromkeys(r["parent"] for r in g)), why] for why, g in grouped.items()]
table(["Foreign keys (ON DELETE CASCADE)", "References", "Reason"], rows, widths=[7.4, 3.6, 6.0], size=8)

# ---------------------------------------------------------------- rules and constraints
H(f"{S_RULES}. Rules and constraints beyond keys")
arcs = [(e["name"], a) for e in M["entities"] for a in e["arcs"]]
KIND = {"exactly_one": "exactly one", "at_most_one": "at most one", "at_least_one": "at least one"}
split = {k: sum(1 for _, a in arcs if a["kind"] == k) for k in KIND}
P("Lecture 4 sorts constraints into schema-based ones (keys, entity and referential integrity, domains: written in the DDL) and semantic ones "
  "that are \"beyond the expressive power of the model\" and are enforced by the application. A CHECK sees one row only, so rules that compare "
  "rows or tables are written as triggers here.")
H(f"{S_RULES}.1 Arc CHECK constraints ({len(arcs)}: " + ", ".join(f"{v} {KIND[k]}" for k, v in split.items() if v) + ")", 2)
P("Each arc on the ERD (a set of optional FKs or columns of which exactly / at most / at least one may be filled) is one table-level CHECK, "
  "taken from model.json as it will be written in Oracle.")


def arc_check(tn, a):
    cols = a["columns"]
    for c in ENT[tn]["checks"]:
        if all(re.search(r"\b" + re.escape(x) + r"\b", c) for x in cols):
            if a["kind"] == "exactly_one" and "CASE" in c and c.rstrip().endswith("= 1"):
                return c
            if a["kind"] == "at_most_one" and c.startswith("NOT ("):
                return c
            if a["kind"] == "at_least_one" and " OR " in c:
                return c
    raise SystemExit(f"no CHECK in model.json for arc {tn} {a}")


rows = [[tn, KIND[a["kind"]], ", ".join(a["columns"]), "CHECK (" + arc_check(tn, a) + ")"] for tn, a in arcs]
table(["Table", "Kind", "Columns", "Oracle CHECK"], rows, widths=[3.6, 1.8, 3.8, 7.8], size=8, mono_cols=(3,))

H(f"{S_RULES}.2 Cross-row rules ({len(RULES)})", 2)
P("Each rule compares rows or tables, so no CHECK can hold it. The trigger name is the one the DDL script will create.")
rows = [[r["id"], r["rule"], r["source"], r["enforcement"], r["object"] or "none (application + check query)"] for r in RULES]
table(["ID", "Rule", "Source", "Enforcement", "Trigger"], rows, widths=[1.0, 6.4, 2.2, 2.3, 5.1], size=8)
P("R23 covers total participation on the 1-side (step 4), which no foreign key can enforce.")

H(f"{S_RULES}.3 Function-based unique indexes ({len(INDEXES)})", 2)
P("\"At most one X per Y\" rules that hold only for some rows (for example the open row of a history pair) are unique indexes on a CASE "
  "expression: rows where the CASE gives NULL are not indexed, so only the rows that matter compete for uniqueness.")
P("Written in Oracle as CREATE UNIQUE INDEX <index> ON <table> (<expression>).")
rows = [[ix["name"], ix["table"], ix["expression"], ix["rule"]] for ix in INDEXES]
table(["Index", "Table", "Expression", "Rule"], rows, widths=[4.4, 4.0, 5.4, 3.2], size=7.5, mono_cols=(2,))

# ---------------------------------------------------------------- normalization
H(f"{S_NORM}. Normalization to 3NF (Lecture 6 definitions, Lecture 7 exercise format)")
H(f"{S_DEF} Definitions used", 2)
P("From Lecture 6 (Elmasri chapter 14). The general definitions are used, so every candidate key counts, not only the primary key.")
B("Candidate key: a minimal superkey; the PK is one of them and the others are declared UNIQUE. Prime attribute: a member of any candidate key; "
  "non-prime: a member of none (Lecture 6 p28).")
B("1NF: every attribute holds one atomic value; no composite, multivalued or nested attributes (Lecture 6 p29).")
B("2NF (general, Lecture 6 p37): every non-prime attribute is fully functionally dependent on every candidate key, so a composite UNIQUE key is "
  "tested as well. A key with one column cannot have a part, so such a key passes 2NF automatically; this proves 2NF only, not 3NF "
  "(Lecture 6 Table 14.1).")
B("3NF (general, Lecture 6 p41): for every FD X → A in R, either X is a superkey of R or A is a prime attribute. In Table 14.1's words: no "
  "non-key attribute is determined by another non-key attribute or set of them. This is the test that needs the FDs of each table.")
P("FDs come from the meaning of the columns and the requirements (Lecture 6 p17 to p22), not from sample data.")

H(f"{S_EX} Worked examples", 2)
P("Each example starts from a form or receipt the system prints, in the answer format of the Lecture 7 exercises: the FDs, then each normal form "
  "with the reason it fails and the divided relations, then the final relations. Sample data is Egyptian; times are 12-hour. "
  "The final relations are printed from the real schema.")


def fd_table(rows):
    table(["Determinant", "→ Dependent attributes", "Kind"], rows, widths=[4.2, 8.6, 4.2], size=8.5)


def final(names):
    P("The final relations in the normalized form:", b=True)
    for n in names:
        rel_para(n, 9)
    doc.add_paragraph()


# Example 1
H("Example 1: operator form (1NF and 3NF)", 3)
iso = col("COUNTRY", "iso_code"); assert iso["unique"]
P("Unnormalized form, as the head office keeps it:")
table(["operator_no", "operator_name", "iso_code", "country_name", "phones"], [
    ["1", "Masr Parking Co.", "EG", "Egypt", "02 2735 1100, 010 0123 4567"],
    ["2", "Gulf Park KSA", "SA", "Saudi Arabia", "011 465 2200"]], widths=[2.4, 3.8, 2.2, 3, 5.6])
fd_table([["operator_no", "operator_name, iso_code", "full (key)"],
          ["iso_code", "country_name", "transitive (non-key → non-key)"],
          ["operator_no", "{phones}: several values", "multivalued"]])
PR([("First Normal Form: ", "b"), ("OPERATOR_FORM is not in 1NF since phones can hold several values for one operator_no. "
    "The relation is divided into two relations:", "")])
small_rel("R1", ["operator_no", "operator_name", "iso_code", "country_name"], ["operator_no"])
small_rel("R2", ["operator_no", "phone_number"], ["operator_no", "phone_number"])
PR([("Second Normal Form: ", "b"), ("R1 has a one-column key and R2 is all-key, so both are in 2NF.", "")])
PR([("Third Normal Form: ", "b"), ("R1 is not in 3NF since country_name (non prime attribute) is dependent on iso_code (non prime attribute). "
    "Divide R1 into:", "")])
small_rel("R11", ["operator_no", "operator_name", "iso_code"], ["operator_no"])
small_rel("R12", ["iso_code", "country_name"], ["iso_code"])
P("In the schema, R11 is PARKING_OPERATOR, R2 is OPERATOR_PHONE and R12 is COUNTRY. COUNTRY uses the surrogate key country_id and keeps "
  "iso_code as a UNIQUE candidate key, so PARKING_OPERATOR refers to it by country_id.")
final(["PARKING_OPERATOR", "OPERATOR_PHONE", "COUNTRY"])

# Example 2
H("Example 2: customer invoice (1NF, 2NF and 3NF), simplified", 3)
inv_cols = [a["name"] for a in ENT["INVOICE"]["attributes"]]
line_cols = [a["name"] for a in ENT["INVOICE_LINE"]["attributes"]]
P("Simplified: the example shows an invoice for a customer and leaves out corporate_account_id (a corporate invoice uses it instead, by the "
  "exclusive arc) and the line's billed-item FKs (parking_session_id, reservation_id, monthly_permit_id, corporate_allocation_id). "
  "The final relations below are the full ones.", i=True)
P("Unnormalized form: INVOICE_FORM(invoice_id, invoice_number, issue_date, due_date, customer_id, first_name, last_name, "
  "{line_no, description, line_amount}, invoice_total), where { } is the repeating group of lines.")
fd_table([["invoice_id", "invoice_number, issue_date, due_date, customer_id", "full (key)"],
          ["customer_id", "first_name, last_name", "transitive (non-key → non-key)"],
          ["{invoice_id, line_no}", "description, line_amount", "full"],
          ["invoice_id", "invoice_total = SUM(line_amount)", "derived: not stored"]])
PR([("First Normal Form: ", "b"), ("INVOICE_FORM is not in 1NF since (line_no, description, line_amount) repeat for one invoice_id. "
    "One row per line with key (invoice_id, line_no); invoice_total is derived and is dropped (Lab 4 p10):", "")])
small_rel("R1", ["invoice_id", "line_no", "invoice_number", "issue_date", "due_date", "customer_id", "first_name", "last_name", "description", "line_amount"],
          ["invoice_id", "line_no"])
PR([("Second Normal Form: ", "b"), ("R1 is not in 2NF since invoice_number, issue_date, due_date, customer_id, first_name and last_name "
    "(not prime attributes) are functionally dependent on invoice_id (prime attribute, part of the key). Divide R1 into:", "")])
small_rel("R11", ["invoice_id", "invoice_number", "issue_date", "due_date", "customer_id", "first_name", "last_name"], ["invoice_id"])
small_rel("R12", ["invoice_id", "line_no", "description", "line_amount"], ["invoice_id", "line_no"])
PR([("Third Normal Form: ", "b"), ("R11 is not in 3NF since first_name and last_name (non prime attributes) are dependent on customer_id "
    "(non prime attribute). Divide R11 into R111(invoice_id, invoice_number, issue_date, due_date, customer_id) and "
    "R112(customer_id, first_name, last_name). R12 is in 3NF.", "")])
assert {"invoice_id", "invoice_number", "issue_date", "due_date", "customer_id"} <= set(inv_cols)
assert {"invoice_id", "line_no", "description", "line_amount"} <= set(line_cols)
final(["INVOICE", "INVOICE_LINE", "CUSTOMER"])

# Example 3
H("Example 3: parking receipt (3NF chains)", 3)
P("A receipt shows: ticket 000481, plate SBR 4821 (Egypt), Hyundai Elantra, car, Cairo Festival City lot, level B1, zone A, space A-17, "
  "in 9:15 AM, out 1:40 PM, tariff 'Zone A weekday'. As one relation RECEIPT keyed by ticket_number:")
fd_table([["ticket_number", "parking_session_id, vehicle_id, parking_space_id, tariff_id, entry_time, exit_time", "full (key)"],
          ["vehicle_id → vehicle_model_id", "make, model_name, vehicle_type_id → type_name", "transitive chain"],
          ["parking_space_id → parking_zone_id", "→ parking_level_id → parking_lot_id → district_id → city_id → country_id", "transitive chain"],
          ["tariff_id", "tariff_name, daily_max", "transitive"]])
PR([("First and Second Normal Form: ", "b"), ("every value is atomic and the key has one column, so RECEIPT is in 1NF and 2NF.", "")])
PR([("Third Normal Form: ", "b"), ("RECEIPT is not in 3NF since make, model_name, the place names and tariff_name (non prime attributes) "
    "depend on vehicle_id, parking_space_id and tariff_id (non prime attributes). Each chain is divided off: VEHICLE, VEHICLE_MODEL, "
    "VEHICLE_TYPE; PARKING_SPACE, PARKING_ZONE, PARKING_LEVEL, PARKING_LOT, DISTRICT, CITY, COUNTRY; TARIFF. "
    "duration_min is derived from the two times and is not stored.", "")])
final(["PARKING_SESSION", "TICKET", "VEHICLE", "VEHICLE_MODEL", "TARIFF"])

# Example 4
H("Example 4: tariff rates (2NF)", 3)
fd_table([["{tariff_id, vehicle_type_id}", "multiplier", "full"],
          ["tariff_id", "tariff_name", "partial"],
          ["vehicle_type_id", "type_name", "partial"]])
PR([("Second Normal Form: ", "b"), ("RATE_DATA(tariff_id, vehicle_type_id, multiplier, tariff_name, type_name) is not in 2NF since "
    "tariff_name (not prime attribute) is functionally dependent on tariff_id (prime attribute), and type_name on vehicle_type_id. "
    "Divide into R1(tariff_id, vehicle_type_id, multiplier), R2(tariff_id, tariff_name), R3(vehicle_type_id, type_name), all in 3NF.", "")])
final(["VEHICLE_TYPE_RATE", "VEHICLE_TYPE"])

# Example 5
oh_cols = [a["name"] for a in ENT["OPERATING_HOURS"]["attributes"]]
assert "is_24h" not in oh_cols
H("Example 5: a derived flag removed (3NF)", 3)
P("Suppose OPERATING_HOURS stored a flag all_day_flag next to the opening and closing minutes.")
fd_table([["{parking_lot_id, weekday}", "open_minute, close_minute, all_day_flag", "full (key)"],
          ["{open_minute, close_minute}", "all_day_flag (= 'Y' exactly when 0 and 1440)", "transitive (non-key → non-key)"]])
PR([("Third Normal Form: ", "b"), ("all_day_flag (non prime attribute) is dependent on open_minute and close_minute (non prime attributes), "
    "so that design would not be in 3NF. Because the flag is derived, it is removed rather than split off: open 24 hours is stored as 0 to 1440, "
    "and a closed day has no row.", "")])
final(["OPERATING_HOURS"])

# stored values
H(f"{S_STORED} Stored values: historical snapshots and four deliberate caches", 2)
P(f"These {len(SNAP) + len(CACHE)} columns could look like copies of data held elsewhere. They are of two kinds, and each is named here, as "
  "Lecture 6 Guideline 2 asks for any redundancy that is kept.")
P(f"Historical snapshots ({len(SNAP)}).", b=True)
P("The value is frozen at the time of the event. The source can change later, but the event must keep the value it had, so the column depends "
  "on its own row's key and not on the other table: there is no transitive dependency. The course's own model answers do the same (Lab 1: "
  "\"Price at Order Time: snapshot of the product's price when the order was placed\"; \"Total Price: persisted at booking time\").")
table(["Column", "What it records", "Why it depends on its own row's key"], [[f"{t_}.{c_}", w, y] for t_, c_, w, y in SNAP],
      widths=[6.6, 4.8, 5.6], size=8)
P(f"Deliberate caches ({len(CACHE)}): denormalization.", b=True)
P("These four values can be derived from other tables and are stored anyway, for speed, for the printed receipt, or because some rows have no other path. That is a "
  "deliberate denormalization (Assignment 1 Q6.7: when to keep a table below 3NF on purpose). Each is named with its reason, its risk and how the "
  "risk is controlled (a trigger for two of them, the frozen TAX row and the data check r3/build/check_data.py, which the test gates run, for the other two).")
table(["Column", "Derivable from", "Why it is stored", "Risk and control"],
      [[f"{t_}.{c_} ({rid or 'no trigger'})", d, w, r] for t_, c_, rid, d, w, r in CACHE], widths=[5.6, 3.8, 3.8, 3.8], size=8)
P("What this means for 3NF. Two of the four caches are below 3NF inside their own relation, on purpose: in PAYMENT, tax_amount is determined by base_amount, discount_value and tax_id "
  "(the TAX row is frozen by R20), which is a non-key column determined by other non-key columns; in PAYMENT_TRANSACTION, payment_id (a non-key foreign key) determines amount. "
  "We do not claim strict 3NF for these two relations (Assignment 1 Q6.7). The other two caches, PARKING_SPACE.space_status and DEVICE.parking_lot_id, are copies across tables: "
  "inside their own relation no non-key column determines another, so those relations stay in 3NF. The control named in the table keeps each copy consistent.")
P("Other stored values that follow from a rule.", b=True)
P("These columns also repeat a fact that another table or another column holds. They are not in the lists above because each one is either checked by a trigger when the row is written "
  "or describes a single event. They are named here so that every redundancy is stated.")
OTHER = [
    ["CHARGING_SESSION.device_id", "The one EV charger of the parking session's space.", "A charger can be replaced or moved, so the column records which charger served this event.", "R18 checks it at insert."],
    ["PARKING_SESSION.vehicle_id and parking_space_id (a stay for a reservation)", "RESERVATION.vehicle_id and parking_space_id.", "Walk-ins and permit stays have no reservation, so every session needs its own two columns: one shape serves all entries.", "R07 checks that they equal the reservation's at insert; a later edit of the reservation is not re-checked (stated limit)."],
    ["PAYMENT.base_amount of a session payment", "The parking fee plus charging cost, valet fee and lost-ticket penalty (BR-02).", "The receipt shows one frozen total.", "The parts are not meant to change after payment; no trigger enforces it (stated limit)."],
    ["PAYMENT.tax_id", "The tax in force in the country of the item's lot on the payment date.", "The receipt must show which tax was used.", "R21 checks the country and the date; R20 freezes the TAX row."],
    ["PAYMENT.payment_method (a payment at a cash drawer)", "Cash, whenever cash_drawer_session_id is set.", "A drawer takes cash only; the method is needed for every other payment.", "R21."],
    ["DEVICE.device_kind", "Which subclass table holds the device.", "Defining attribute of a disjoint specialization; a device of kind OTHER has no subclass row.", "R16."],
    ["ACCESS_CREDENTIAL.monthly_permit_id (a replacement)", "The permit of the credential it replaces.", "Every credential row names its permit.", "R05."],
]
table(["Column", "What it repeats", "Why it is stored", "Control"], OTHER, widths=[4.6, 4.0, 4.4, 4.0], size=8)

# ---------------------------------------------------------------- per-table check (landscape)
FD = {
    # table: (non-key FDs found, 2NF note for composite candidate keys, note)
    "PARKING_OPERATOR": ("none", "", "Phones moved to OPERATOR_PHONE (1NF)."),
    "OPERATOR_PHONE": ("none (all-key)", "", "Multivalued attribute (step 1). If a number belongs to one operator, phone_number → parking_operator_id; the target is prime, so 3NF holds."),
    "CURRENCY": ("none", "", ""),
    "COUNTRY": ("none", "", "currency_id is held once per country, not repeated in TARIFF or PAYMENT."),
    "EXCHANGE_RATE": ("none", "rate needs the currency pair and the month: one rate per pair on the first day of each month.", "A→B and B→A rows are two facts (inter-row), not an FD."),
    "CITY": ("none: country_id ↛ timezone_name", "timezone_name needs (country_id, city_name): a country can span several time zones, and city names repeat across countries.", ""),
    "DISTRICT": ("none", "demand_level is set per district (FR-05), not per city.", "demand_level is a management input, not computed."),
    "TAX": ("none", "tax_rate and valid_to belong to one version of one tax: the same tax_name has other rates in other periods.", "Rows frozen once used (R20)."),
    "PARKING_LOT": ("none", "operator, address and status describe one lot; a district has many lots.", "address = street part only; city and country come through district_id. Capacity derived."),
    "OPERATING_HOURS": ("none", "open_minute and close_minute need the lot and the weekday.", "Weak entity. The all-day flag was removed (example 5)."),
    "PARKING_LEVEL": ("none", "level_name describes one level of one lot.", "Capacity derived."),
    "PARKING_ZONE": ("none", "zone_name describes one zone of one level.", "Capacity derived."),
    "SPACE_TYPE": ("none", "", ""),
    "PARKING_SPACE": ("none", "space_type_id and space_status describe one space.", f"space_status: deliberate cache (R19, {S_STORED})."),
    "GATE": ("none", "gate_direction describes one gate of one lot.", ""),
    "SPACE_BLOCK": ("none", "", ""),
    "AMENITY": ("none", "", ""),
    "LOT_AMENITY": ("none (all-key)", "", "M:N OFFERS (step 5)."),
    "DEVICE": ("none", "", f"parking_lot_id: deliberate cache (R15, {S_STORED}). device_kind: defining attribute of the specialization (R16)."),
    "CAMERA": ("none", "", "Subclass (8A); PK is the FK to DEVICE."),
    "PAYMENT_KIOSK": ("none", "", "Subclass (8A)."),
    "EV_CHARGER": ("none", "", "Subclass (8A); parking_space_id UNIQUE (1:1)."),
    "SENSOR": ("none", "", "Subclass (8A); parking_space_id UNIQUE (1:1)."),
    "CHARGING_SESSION": ("none: device_id ↛ charging_cost (price per kWh changes). parking_session_id → device_id by R18 only: a charger can be replaced", "", f"charging_cost: snapshot ({S_STORED}). device_id: the charger of that event (R18)."),
    "PLATE_RECOGNITION_EVENT": ("none: device_id ↛ direction (a camera at a BOTH gate reads both ways)", "", "plate_read is the raw camera text, not an FK."),
    "GATE_OVERRIDE": ("none", "", ""),
    "MAINTENANCE_TASK": ("none", "", "task_status is set by staff; a logged visit does not by itself close a task. Arc: device or space."),
    "MAINTENANCE_LOG": ("none", "", "Strong: own key (Lecture 3 p33)."),
    "CUSTOMER": ("none", "", "Composite name flattened to first_name, last_name. Phones in CUSTOMER_PHONE."),
    "CUSTOMER_PHONE": ("none (all-key)", "", "Multivalued attribute (step 1)."),
    "CORPORATE_ACCOUNT": ("none: contact_name ↛ contact_phone", "tax_reg_no and the contact describe one company, not every company of the country.", ""),
    "CORPORATE_ALLOCATION": ("none", "quota, fee, overflow and end_date belong to one period of one account in one lot.", "Quota used is derived (R10)."),
    "EMPLOYEE": ("none: supervisor_id ↛ parking_lot_id (a supervisor can oversee several lots)", "", "One work phone by design."),
    "SHIFT": ("none", "", ""),
    "EMPLOYEE_SHIFT": ("none (every attribute is prime)", "", "History link table with its own id."),
    "BLACKLIST": ("none", "", "Arc: at least one of vehicle, customer. Active while lifted_at IS NULL."),
    "USER_ACCOUNT": ("none", "", "Arc: exactly one of employee, customer."),
    "VEHICLE_TYPE": ("none", "", ""),
    "VEHICLE_MODEL": ("none", "vehicle_type_id and the dimensions need make and model_name: a model name can exist under two makes.", ""),
    "VEHICLE": ("none", "model and color need country_id and plate_number: the same plate can exist in two countries.", "No vehicle_type_id: it would be transitive through the model."),
    "CUSTOMER_VEHICLE": ("none", "end_date belongs to one ownership period.", "History link table."),
    "PARKING_SESSION": ("none", "", f"tariff_id: snapshot of which tariff applied ({S_STORED}; R08). Open/Closed derived."),
    "TICKET": ("none", "", "Lost is derived (a report exists)."),
    "LOST_TICKET_REPORT": ("none", "", "penalty_amount is the penalty charged, entered with the report."),
    "VALET_REQUEST": ("none", "", "valet_fee is an input (no price table)."),
    "SPACE_OCCUPANCY_LOG": ("none: device_id ↛ parking_space_id over time (a sensor can be moved)", "", f"parking_space_id: snapshot of the space at event time ({S_STORED}; R17)."),
    "TARIFF": ("none", "tariff_name, valid_to and daily_max belong to one tariff of the zone.", "No currency column (comes through the zone's country)."),
    "TARIFF_RULE": ("none", "to_minute and price belong to one band of one tariff.", "Weak entity; partial key from_minute."),
    "VEHICLE_TYPE_RATE": ("none", "multiplier needs both: each tariff prices each vehicle type.", "M:N RATES (step 5)."),
    "PEAK_PERIOD": ("none", "", "Strong: own key (Lecture 3 p33)."),
    "HOLIDAY": ("none", "holiday_name and price_factor need country and date: a date is a holiday in some countries only.", "Weak entity; partial key holiday_date."),
    "SPECIAL_EVENT": ("none", "", ""),
    "EVENT_ALLOCATION": ("none", "allocated_spaces and flat_rate are per event AND lot (FR-38): one event uses several lots at different rates.", "M:N ALLOCATED_TO (step 5)."),
    "DISCOUNT": ("none", "", "Arc: percent or amount."),
    "COUPON": ("none", "", "Use count derived."),
    "MERCHANT": ("none", "contact_phone describes one merchant in one lot.", ""),
    "VALIDATION_VOUCHER": ("none", "", "Voucher in the merchant's lot: R03."),
    "RESERVATION": ("none: vehicle_id ↛ customer_id (one car can be booked by different customers)", "",
                    f"quoted_price: snapshot ({S_STORED}). cancel_penalty is the penalty charged at cancellation (input)."),
    "SUBSCRIPTION_PLAN": ("none", "price and limits describe one plan of one lot.", "Full is derived (R12)."),
    "MONTHLY_PERMIT": ("none: start_date ↛ end_date (end_date is set when the permit is sold)", "", "Arc: customer or corporate account. Expired is derived."),
    "PERMIT_VEHICLE": ("none", "is_primary and removed_date belong to one period of one vehicle on one permit.", "History link table; R13, UX_PERMIT_ONE_PRIMARY."),
    "ACCESS_CREDENTIAL": ("none: monthly_permit_id ↛ expiry_date (a permit has several credentials over time)", "", "Recursive 1:1 (replaces)."),
    "WAITLIST": ("none", "waitlist_status belongs to one request.", "Queue position derived."),
    "PAYMENT": ("tax_amount determined by base_amount, discount_value and tax_id (R20 freezes the rate)", "", f"Below 3NF on purpose ({S_STORED}). base_amount, discount_value: snapshots. Total derived. Three arcs."),
    "PAYMENT_TRANSACTION": ("payment_id (not a key here) → amount: an attempt asks for the payment total", "", f"Below 3NF on purpose ({S_STORED}). Strong: own key."),
    "INVOICE": ("none", "", "Total derived (SUM of lines). Arc: customer or corporate account."),
    "INVOICE_LINE": ("none", "description and line_amount belong to one line of one invoice.", f"Weak entity. line_amount: snapshot ({S_STORED}). Arc: exactly one of 4 billed items."),
    "REFUND": ("none", "", "Total refunded ≤ paid: R04."),
    "CASH_DRAWER_SESSION": ("none", "", "Expected balance derived. Two FKs to EMPLOYEE."),
    "CASH_COLLECTION": ("none", "", ""),
    "VIOLATION_TYPE": ("none", "", ""),
    "VIOLATION": ("none: violation_type_id ↛ fine_amount over time", "", f"fine_amount: snapshot ({S_STORED}). Photos in VIOLATION_PHOTO."),
    "VIOLATION_PHOTO": ("none (all-key)", "", "Multivalued attribute (step 1)."),
    "INCIDENT_TYPE": ("none", "", ""),
    "INCIDENT": ("none", "", "Stores the lot, not a session (a session would imply the lot)."),
    "INCIDENT_PHOTO": ("none (all-key)", "", "Multivalued attribute (step 1)."),
    "NOTIFICATION": ("none", "", "No customer_id: the recipient follows from the subject (it would be transitive)."),
    "AUDIT_LOG": ("none: user_account_id ↛ oracle_user (an application user is not tied to one Oracle login)", "",
                  "record_id + record_key2: two atomic columns for a 1- or 2-column key, not one packed string (1NF)."),
}
assert set(FD) == set(ENT), ("FD dict does not cover the model", set(ENT) ^ set(FD))

# landscape section for the 8-column table
lsec = doc.add_section(WD_SECTION.NEW_PAGE); set_page(lsec, landscape=True)
H(f"{S_CHECK} Check of every relation", 2)
P("For each relation: the primary key; the other candidate keys (UNIQUE); the non-key FDs found, i.e. FDs X → A where X is not a superkey and A is "
  "non-prime (the key FDs PK → every attribute and candidate key → every attribute hold in every row and are not repeated); then 1NF, 2NF and "
  "3NF by the definitions in " + S_DEF + ". \"none: X ↛ Y\" names an FD that was examined and does not hold, with the reason. "
  "For a composite key, the note says why each non-prime attribute needs the whole key. \"(nullable)\" marks a UNIQUE column that may be NULL.", i=False)
rows = []
for e in M["entities"]:
    n = e["name"]
    pk = pk_of(n)
    nn = {a["name"]: a["not_null"] for a in e["attributes"]}
    keys = [tuple(u) for u in e["unique"]] + [(a["name"],) for a in e["attributes"] if a["unique"] and not a["pk"]]
    ck_txt = []
    for k in keys:
        t_ = "(" + ", ".join(k) + ")" if len(k) > 1 else k[0]
        if not all(nn[c] for c in k):
            t_ += " (nullable)"
        ck_txt.append(t_)
    prime = set(pk) | {c for k in keys for c in k}
    nonprime = [a["name"] for a in e["attributes"] if a["name"] not in prime]
    composite_keys = [k for k in [tuple(pk)] + keys if len(k) > 1]
    fd, k2, note = FD[n]
    if composite_keys and nonprime:
        assert k2, f"{n}: composite key needs a 2NF reason"
        note2 = "2NF: " + k2 + (" " + note if note else "")
    else:
        assert not k2, f"{n}: 2NF note given but no composite key with non-prime attributes"
        note2 = note
    if not nonprime and not fd.startswith("none ("):
        fd = "none (every attribute is prime)"
    below = n in ("PAYMENT", "PAYMENT_TRANSACTION")                       # the two relations kept below 3NF on purpose (section 6.3)
    rows.append([n, ", ".join(pk), "; ".join(ck_txt) or "none", fd, "Yes", "Yes", "No" if below else "Yes", note2])
table(["Relation", "PK", "Other candidate keys (UNIQUE)", "Non-key FDs found", "1NF", "2NF", "3NF", "Note"], rows,
      widths=[4.3, 3.5, 3.9, 4.6, 0.9, 0.9, 0.9, 6.7], size=7.5)
H(f"{S_NORM}.5 Result", 2)
P(f"{N_REL - 2} of the {N_REL} relations are in 3NF. PAYMENT and PAYMENT_TRANSACTION are below 3NF on purpose (a stored tax amount and a stored attempt amount, section {S_STORED}). "
  "The stored values listed in that section are historical snapshots (they depend on their own row's key), two caches across tables (space_status, DEVICE.parking_lot_id) and these two "
  "caches inside a relation; the control of each is named there.", b=True)
psec = doc.add_section(WD_SECTION.NEW_PAGE); set_page(psec)

# ---------------------------------------------------------------- final relations
H(f"{S_FINAL}. Final relations")
P(f"All {N_REL} relations. Underlined = primary key. Italic = foreign key, with the referenced relation after the arrow.")
for g in M["groups"]:
    H(g, 2)
    for e in M["entities"]:
        if e["group"] == g:
            rel_para(e["name"])

# ---------------------------------------------------------------- TA questions (off by default: Sir removed them, Dec 13; study sheet r1/Makany_R1_TA_questions.docx)
TAQ = os.environ.get("TA_QUESTIONS", "0") == "1"
qa = [
    (f"Why does the ERD show {N_ENT_ER} entity types but the schema has {N_REL} tables?",
     f"The {len(MN)} M:N relationships become tables in step 5 and the {len(MULTI)} multivalued attributes become tables in step 1: {N_ENT_ER} + {len(MN)} + {len(MULTI)}."),
    ("Lab 4 puts a partial 1:N or 1:1 in a third table. Why did you use a nullable FK?",
     f"Lecture 5 p16 and p14 map it with an FK in the table. Both are correct; the third table avoids NULLs (Guideline 3) but costs {len(opt)} more tables and a join each time."),
    ("PAYMENT.tax_amount can be computed from TAX. Is that not a transitive dependency?",
     "Yes, it can be derived from base_amount, discount_value and the TAX rate, so we list it as a deliberate cache (not a snapshot): kept for the legally rounded receipt, with the TAX row frozen (R20) and the data check (check_data.py) recomputing it for every payment."),
    ("Which FKs cascade on delete?", f"The {len(casc)} FKs of weak entities, multivalued tables and DEVICE subclasses. All others restrict, so history is never lost."),
    ("Is the schema in BCNF?", "Not claimed. 3NF is the target; e.g. in OPERATOR_PHONE phone_number → parking_operator_id may hold, which is allowed in 3NF because the target is prime."),
]
if TAQ:
    H("Questions the TA is likely to ask")
    for q, a in qa:
        p = doc.add_paragraph(style="List Number"); r = p.add_run(q + " "); r.bold = True; p.add_run(a)

# ---------------------------------------------------------------- appendix
H("Appendix A: every foreign key, its mapping step and delete action")
rows = []
steps = {}
for r in RELS:
    if r["parent"] == r["child"]:
        step = "7 unary"
    elif r["kind"] == "ISA":
        step = "8A (EER extension)"
    elif r["child"] in MULTI:
        step = "1 multivalued"
    elif r["child"] in MN:
        step = "5 M:N"
    elif r["identifying"]:
        step = "2 weak"
    elif r["kind"] == "1:1":
        step = "3 1:1"
    else:
        step = "4 1:N"
    steps[step] = steps.get(step, 0) + 1
    nn = col(r["child"], r["fk"])["not_null"]
    rows.append([f'{r["child"]}.{r["fk"]}', r["parent"], step, "NOT NULL" if nn else "NULL", r["on_delete"]])
assert steps["4 1:N"] == len(ONEN), (steps, len(ONEN))
assert steps["2 weak"] == len(WEAK) and steps["5 M:N"] == 2 * len(MN) and steps["1 multivalued"] == len(MULTI)
table(["Foreign key", "References", "Step", "Null?", "On delete"], rows, widths=[7.0, 3.6, 2.8, 1.8, 1.8], size=7)
P("Rows per step: " + ", ".join(f"{k}: {v}" for k, v in sorted(steps.items())) + f"; total {len(rows)}.")
doc.save(OUT)
print("saved", OUT, len(rows), "fks; step 4:", len(ONEN), "total", len(tot), "partial", len(opt), "; steps", steps)
