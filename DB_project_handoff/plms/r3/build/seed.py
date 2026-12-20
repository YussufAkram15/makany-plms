"""R3 sample data generator.  Writes r3/sql/05_sample_data.sql (Egyptian data, EGP/SAR, dates around 18 Dec 2026).
Deterministic (fixed random seed). Every row respects the constraints and the 24 trigger rules, and money follows the SRS fee formula (BR-01, BR-13..BR-15).
Run:  .venv/bin/python r3/build/seed.py
"""
import hashlib, json, os, random, datetime as dt
from decimal import Decimal, ROUND_HALF_UP
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
PLMS = os.path.dirname(os.path.dirname(HERE))
M = json.load(open(os.path.join(PLMS, "r2", "model.json")))
T = {e["name"]: e for e in M["entities"]}
rnd = random.Random(20261218)
TODAY = dt.date(2026, 12, 18)
NOW = dt.datetime(2026, 12, 18, 15, 30)      # before the database clock at load time, so no row lies in the future
START = dt.date(2026, 10, 1)

ROWS = defaultdict(list)
_next = defaultdict(lambda: 1)


def pkname(t):
    pk = [a["name"] for a in T[t]["attributes"] if a["pk"]]
    return pk[0] if len(pk) == 1 else None


def add(t, **kw):
    """Insert a row; the surrogate id is assigned automatically and returned."""
    p = pkname(t)
    if p and p not in kw:
        kw[p] = _next[t]
        _next[t] += 1
    ROWS[t].append(kw)
    return kw.get(p) if p else None


def D(x):
    return Decimal(str(x))


def r2(x):
    return D(x).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def ts(x):
    return x.replace(microsecond=0)


def mins(a, b):
    return (b - a).total_seconds() / 60.0


# ------------------------------------------------------------------ reference data
cur = {c: add("CURRENCY", currency_code=c, currency_name=n, symbol=s) for c, n, s in
       [("EGP", "Egyptian Pound", "E£"), ("SAR", "Saudi Riyal", "SR"), ("USD", "US Dollar", "$")]}
ctry = {"EG": add("COUNTRY", country_name="Egypt", iso_code="EG", currency_id=cur["EGP"]),
        "SA": add("COUNTRY", country_name="Saudi Arabia", iso_code="SA", currency_id=cur["SAR"])}
for fr, r0, r1 in (("SAR", 12.45, 13.20), ("USD", 46.70, 49.60)):          # one rate per month of 2026, rising slowly
    for mth in range(1, 13):
        add("EXCHANGE_RATE", from_currency_id=cur[fr], to_currency_id=cur["EGP"], rate_date=dt.date(2026, mth, 1), rate=round(r0 + (r1 - r0) * (mth - 1) / 11, 6))
tax = {"EG": add("TAX", country_id=ctry["EG"], tax_name="VAT", tax_rate=14, valid_from=dt.date(2020, 1, 1), valid_to=None),
       "SA_old": add("TAX", country_id=ctry["SA"], tax_name="VAT", tax_rate=5, valid_from=dt.date(2018, 1, 1), valid_to=dt.date(2020, 7, 1)),
       "SA": add("TAX", country_id=ctry["SA"], tax_name="VAT", tax_rate=15, valid_from=dt.date(2020, 7, 1), valid_to=None)}
TAXRATE = {"EG": D(14), "SA": D(15)}
op_eg = add("PARKING_OPERATOR", operator_name="Masr Parking Co.", tax_reg_no="EG-100-200-300", country_id=ctry["EG"], head_office_id=None, email="info@masrparking.example.com")
op_sa = add("PARKING_OPERATOR", operator_name="Gulf Park KSA", tax_reg_no="SA-3100-455-221", country_id=ctry["SA"], head_office_id=op_eg, email="info@gulfpark.example.com")
for o, ph in ((op_eg, "02 2735 1100"), (op_eg, "010 0123 4567"), (op_sa, "011 465 2200")):
    add("OPERATOR_PHONE", parking_operator_id=o, phone_number=ph)
city = {"Cairo": add("CITY", country_id=ctry["EG"], city_name="Cairo", timezone_name="Africa/Cairo"),
        "Alexandria": add("CITY", country_id=ctry["EG"], city_name="Alexandria", timezone_name="Africa/Cairo"),
        "Riyadh": add("CITY", country_id=ctry["SA"], city_name="Riyadh", timezone_name="Asia/Riyadh")}
dist = {"Nasr City": add("DISTRICT", city_id=city["Cairo"], district_name="Nasr City", demand_level="HIGH"),
        "Heliopolis": add("DISTRICT", city_id=city["Cairo"], district_name="Heliopolis", demand_level="MEDIUM"),
        "Smouha": add("DISTRICT", city_id=city["Alexandria"], district_name="Smouha", demand_level="LOW"),
        "Olaya": add("DISTRICT", city_id=city["Riyadh"], district_name="Olaya", demand_level="HIGH")}
stype = {n: add("SPACE_TYPE", type_name=n, price_multiplier=m) for n, m in
         (("STANDARD", 1.00), ("PREMIUM", 1.50), ("EV", 1.00), ("ACCESSIBLE", 0.80))}
STM = {stype["STANDARD"]: D("1.00"), stype["PREMIUM"]: D("1.50"), stype["EV"]: D("1.00"), stype["ACCESSIBLE"]: D("0.80")}
vtype = {n: add("VEHICLE_TYPE", type_name=n) for n in ("SEDAN", "SUV", "VAN", "MOTORCYCLE", "ELECTRIC")}
VTM = {"SEDAN": D("1.00"), "SUV": D("1.25"), "VAN": D("1.50"), "MOTORCYCLE": D("0.50"), "ELECTRIC": D("1.00")}
models = {}
for t_, make, name in [("SEDAN", "Toyota", "Corolla"), ("SEDAN", "Hyundai", "Elantra"), ("SEDAN", "Nissan", "Sunny"), ("SEDAN", "Chevrolet", "Optra"),
                       ("SEDAN", "Mercedes-Benz", "C200"), ("SUV", "Kia", "Sportage"), ("SUV", "Nissan", "Qashqai"), ("SUV", "Toyota", "RAV4"),
                       ("VAN", "Toyota", "Hiace"), ("MOTORCYCLE", "Honda", "CB150"), ("ELECTRIC", "MG", "ZS EV"), ("ELECTRIC", "Tesla", "Model 3"),
                       ("SEDAN", "Generic", "Unknown SEDAN"), ("SUV", "Generic", "Unknown SUV"), ("VAN", "Generic", "Unknown VAN"),
                       ("MOTORCYCLE", "Generic", "Unknown MOTORCYCLE"), ("ELECTRIC", "Generic", "Unknown ELECTRIC")]:
    models[(make, name)] = (add("VEHICLE_MODEL", vehicle_type_id=vtype[t_], make=make, model_name=name,
                                length_cm=rnd.choice([420, 450, 470, 490]), width_cm=rnd.choice([170, 180, 190]), height_cm=rnd.choice([145, 160, 190])), t_)

# ------------------------------------------------------------------ lots, levels, zones, spaces
LOTS = []
lot_specs = [("City Stars Parking", "Nasr City", op_eg, "EG", "Omar Ibn El-Khattab St, Nasr City, Cairo", True, 12),
             ("Heliopolis Square Parking", "Heliopolis", op_eg, "EG", "El-Merghany St, Heliopolis, Cairo", True, 12),
             ("Smouha Plaza Parking", "Smouha", op_eg, "EG", "Fawzy Moaz St, Smouha, Alexandria", False, 2),
             ("Olaya Tower Parking", "Olaya", op_sa, "SA", "Olaya St, Riyadh", False, 2)]
amen = {n: add("AMENITY", amenity_name=n, description=d) for n, d in
        (("CCTV", "24-hour camera coverage"), ("EV charging", "Electric vehicle chargers"), ("Valet", "Valet parking service"), ("Restrooms", "Public restrooms"), ("Car wash", "Hand wash on request"))}
for name, dn, op, cc, addr, busy, rate in lot_specs:
    lid = add("PARKING_LOT", parking_operator_id=op, district_id=dist[dn], lot_name=name, address=addr, lot_status="ACTIVE")
    lot = dict(id=lid, name=name, cc=cc, busy=busy, rate=rate, zones=[], spaces=[], gates={}, devices={})
    LOTS.append(lot)
    for wd in range(1, 8):
        o, c = (0, 1440) if lid in (1, 4) else (360, 1380)
        if wd == 5 and lid in (2, 3):
            o, c = (480, 1320)
        add("OPERATING_HOURS", parking_lot_id=lid, weekday=wd, open_minute=o, close_minute=c)
    for a in rnd.sample(list(amen), 3):
        add("LOT_AMENITY", parking_lot_id=lid, amenity_id=amen[a])
    for ln in (1, 2):
        lvl = add("PARKING_LEVEL", parking_lot_id=lid, level_number=ln, level_name=f"Level {ln}")
        for zc in "AB":
            z = add("PARKING_ZONE", parking_level_id=lvl, zone_code=f"{zc}{ln}", zone_name=f"Zone {zc}{ln}")
            lot["zones"].append(z)
            for sn in (1, 2):
                if zc == "A" and sn == 1:
                    st = stype["PREMIUM"]
                elif zc == "B" and sn == 2 and ln == 2:
                    st = stype["EV"]
                elif zc == "B" and sn == 1 and ln == 1:
                    st = stype["ACCESSIBLE"]
                else:
                    st = stype["STANDARD"]
                sp = add("PARKING_SPACE", parking_zone_id=z, space_type_id=st, space_number=f"{zc}{ln}-{sn:02d}", space_status="AVAILABLE")
                lot["spaces"].append(dict(id=sp, zone=z, type=st, booked=[]))
    lot["premium"] = [s for s in lot["spaces"] if s["type"] == stype["PREMIUM"]]
    lot["ev"] = [s for s in lot["spaces"] if s["type"] == stype["EV"]]
    lot["plain"] = [s for s in lot["spaces"] if s["type"] in (stype["STANDARD"], stype["ACCESSIBLE"])]
    for gname, gdir in (("Entry A", "ENTRY"), ("Exit A", "EXIT"), ("Main Gate", "BOTH")):
        lot["gates"][gname] = add("GATE", parking_lot_id=lid, gate_name=gname, gate_direction=gdir)
SPACE_LOT = {s["id"]: l for l in LOTS for s in l["spaces"]}
SPACE = {s["id"]: s for l in LOTS for s in l["spaces"]}
# spaces kept out of the session pools: they carry a block or are out of service (so their status is BLOCKED / OUT_OF_SERVICE)
SPECIAL = {"block_today": LOTS[0]["plain"].pop(1), "block_event": LOTS[0]["plain"].pop(1), "block_vip": LOTS[1]["plain"].pop(3), "oos": LOTS[2]["plain"].pop(0)}
for _l in LOTS:
    _l["acc"] = [x for x in _l["plain"] if x["type"] == stype["ACCESSIBLE"]]
    _l["pool"] = [x for x in _l["plain"] if x["type"] != stype["ACCESSIBLE"]] + _l["premium"]     # standard and premium bays (premium when no reservation holds them); accessible bays rarely

# ------------------------------------------------------------------ devices
dev_serial = 1000
for l in LOTS:
    def newdev(kind, status="ACTIVE", manu="Hikvision"):
        global dev_serial
        dev_serial += 1
        return add("DEVICE", parking_lot_id=l["id"], device_kind=kind, serial_number=f"SN-{dev_serial}", manufacturer=manu,
                   install_date=dt.date(2025, rnd.randint(1, 12), rnd.randint(1, 28)), device_status=status)
    c1 = newdev("CAMERA"); add("CAMERA", device_id=c1, gate_id=l["gates"]["Entry A"], camera_purpose="ANPR")
    c2 = newdev("CAMERA"); add("CAMERA", device_id=c2, gate_id=l["gates"]["Exit A"], camera_purpose="ANPR")
    c3 = newdev("CAMERA"); add("CAMERA", device_id=c3, gate_id=None, camera_purpose="CCTV")
    k = newdev("KIOSK", manu="Diebold"); add("PAYMENT_KIOSK", device_id=k, accepts_cash="Y", accepts_card="Y")
    l["kiosk"] = k
    l["cams"] = (c1, c2)
    for ev in l["ev"]:
        e = newdev("EV_CHARGER", manu="ABB"); add("EV_CHARGER", device_id=e, parking_space_id=ev["id"], connector_type="CCS", max_power_kw=22, price_per_kwh=3.5 if l["cc"] == "EG" else 0.8)
        ev["charger"] = e
    l["sensors"] = {}
    for s in l["spaces"][:6]:
        sd = newdev("SENSOR", manu="Bosch"); add("SENSOR", device_id=sd, parking_space_id=s["id"], sensor_tech=rnd.choice(["ULTRASONIC", "MAGNETIC", "INFRARED"]))
        l["sensors"][s["id"]] = sd
    newdev("OTHER", manu="Siemens")

# ------------------------------------------------------------------ people
fn_m = ["Ahmed", "Mohamed", "Mahmoud", "Omar", "Youssef", "Karim", "Hassan", "Ali", "Tarek", "Khaled", "Mostafa", "Amr", "Hossam", "Sherif", "Ibrahim"]
fn_f = ["Fatma", "Mona", "Nour", "Salma", "Heba", "Dina", "Yasmin", "Rania", "Aya", "Mariam", "Hana", "Nadine", "Reem", "Laila", "Sara"]
ln = ["El-Sayed", "Hassan", "Abdelrahman", "Mansour", "Fahmy", "Soliman", "Gaber", "Zaki", "Nasser", "Ragab", "Shawky", "Kamel", "Farouk", "Habib", "Saad", "Ezzat", "Moussa", "Salem"]
sa_m = ["Abdullah", "Faisal", "Khalid", "Fahad", "Saud", "Turki", "Nasser", "Sultan", "Majed", "Bandar"]
sa_f = ["Noura", "Reem", "Sarah", "Lama", "Hessa", "Maha", "Dalal", "Ghada"]
sa_ln = ["Al-Harbi", "Al-Qahtani", "Al-Otaibi", "Al-Dossari", "Al-Ghamdi", "Al-Shehri", "Al-Mutairi", "Al-Zahrani", "Al-Anazi"]
used_nid = set()
GOV = ["01", "02", "03", "04", "11", "12", "13", "14", "15", "16", "17", "18", "19", "21", "22", "23", "24", "25", "26", "27", "28", "29", "31", "32", "33", "34", "35", "88"]


def nid(cc="EG"):
    """Egyptian national ID: century digit (2 = 1900s, 3 = 2000s), YYMMDD, governorate, 4-digit sequence, check digit (14 digits).
    Saudi ID: 10 digits starting with 1 (citizen) or 2 (resident). Values are fictitious."""
    while True:
        if cc == "SA":
            v = str(rnd.choice([1, 1, 1, 2])) + "".join(str(rnd.randint(0, 9)) for _ in range(9))
        else:
            y = rnd.randint(1960, 2003)
            v = f"{2 if y < 2000 else 3}{y % 100:02d}{rnd.randint(1, 12):02d}{rnd.randint(1, 28):02d}{rnd.choice(GOV)}{rnd.randint(0, 9999):04d}{rnd.randint(0, 9)}"
        if v not in used_nid:
            used_nid.add(v)
            return v


def phone(cc="EG"):
    if cc == "SA":
        return f"05{rnd.choice([0, 3, 4, 5, 6, 8, 9])} {rnd.randint(100, 999)} {rnd.randint(1000, 9999)}"
    return f"01{rnd.choice([0, 1, 2, 5])} {rnd.randint(1000, 9999)} {rnd.randint(1000, 9999)}"


def person(cc, i=0):
    if cc == "SA":
        f = rnd.choice(sa_m if i % 2 == 0 else sa_f)
        return f, rnd.choice(sa_ln)
    return rnd.choice(fn_m if i % 2 == 0 else fn_f), rnd.choice(ln)


EMP = []
supervisor = {}
roles = [("MANAGER", 1), ("CASHIER", 2), ("ATTENDANT", 1), ("ENFORCEMENT", 1)]
hq = {}
for role in ("ADMIN", "FINANCE", "ANALYST", "TECHNICIAN"):
    nm = rnd.choice(fn_m + fn_f)
    hq[role] = add("EMPLOYEE", first_name=nm, last_name=rnd.choice(ln), national_id=nid(), job_role=role, phone=phone(), email=f"{nm.lower()}.{role.lower()}@masrparking.example.com",
                   hire_date=dt.date(2024, rnd.randint(1, 12), rnd.randint(1, 28)), supervisor_id=None, parking_lot_id=None)
for l in LOTS:
    l["emp"] = defaultdict(list)
    mg = None
    cc = l["cc"]
    dom = "masrparking" if cc == "EG" else "gulfpark"
    for role, n in roles + [("VALET", 1)]:
        for _ in range(n):
            nm, last = person(cc, rnd.randint(0, 1))
            e = add("EMPLOYEE", first_name=nm, last_name=last, national_id=nid(cc), job_role=role, phone=phone(cc),
                    email=f"{nm.lower()}{rnd.randint(1, 99)}@{dom}.example.com", hire_date=dt.date(2025, rnd.randint(1, 12), rnd.randint(1, 28)),
                    supervisor_id=mg, parking_lot_id=l["id"])
            if role == "MANAGER":
                mg = e
            l["emp"][role].append(e)
    l["manager"] = mg
# a head-office manager (no lot): sees every lot on the live map and the scoped manager views.  The random state is saved and restored, so no other row changes.
_st = rnd.getstate()
HQ_MANAGER = add("EMPLOYEE", first_name="Samir", last_name="Hegazy", national_id=nid(), job_role="MANAGER", phone=phone(), email="samir.manager@masrparking.example.com",
                 hire_date=dt.date(2024, 3, 3), supervisor_id=None, parking_lot_id=None)
rnd.setstate(_st)
sh = {n: add("SHIFT", shift_name=n, start_minute=a, end_minute=b) for n, a, b in (("Morning", 360, 840), ("Evening", 840, 1320), ("Night", 1320, 360))}
for l in LOTS:
    for d in range((TODAY - dt.date(2026, 12, 1)).days + 1):
        day = dt.date(2026, 12, 1) + dt.timedelta(days=d)
        for role in ("CASHIER", "ATTENDANT"):
            for i, e in enumerate(l["emp"][role]):
                add("EMPLOYEE_SHIFT", employee_id=e, shift_id=sh["Morning" if i % 2 == 0 else "Evening"], shift_date=day)

CUST = []
CUST_CC = {}
for i in range(46):
    cc = "SA" if i >= 36 else "EG"
    f, last = person(cc, i)
    c = add("CUSTOMER", first_name=f, last_name=last, national_id=nid(cc), email=f"{f.lower()}.{last.lower().replace('-', '')}{i}@example.com", registered_at=dt.date(2026, rnd.randint(1, 9), rnd.randint(1, 28)))
    CUST.append(c)
    CUST_CC[c] = cc
    for _ in range(rnd.choice([1, 1, 2])):
        add("CUSTOMER_PHONE", customer_id=c, phone_number=phone(cc))
CORP = [add("CORPORATE_ACCOUNT", country_id=ctry["EG"], company_name="Delta Tech Solutions", tax_reg_no="EG-5530-111", contact_name="Hesham Fouad", contact_phone="02 2402 7700"),
        add("CORPORATE_ACCOUNT", country_id=ctry["EG"], company_name="Nile Logistics", tax_reg_no="EG-4410-872", contact_name="Samira Anwar", contact_phone="02 3760 1200"),
        add("CORPORATE_ACCOUNT", country_id=ctry["SA"], company_name="Najd Trading Co.", tax_reg_no="SA-3009-512", contact_name="Faisal Al-Harbi", contact_phone="011 205 9000")]

# vehicles: 56 Egyptian and 14 Saudi; each keeps its home country
EG_LETTERS = "ABDEFGHKLMNRSTWXYZ"
SA_LETTERS = "ABJDRSXTEGKLZNHUV"            # letters used on Saudi plates
used_plate = set()


def plate(cc):
    L = SA_LETTERS if cc == "SA" else EG_LETTERS
    while True:
        p = "".join(rnd.choice(L) for _ in range(3)) + " " + str(rnd.randint(1000, 9999))
        if (cc, p) not in used_plate:
            used_plate.add((cc, p))
            return p


VEH = []
mlist = [k for k in models if k[0] != "Generic"]
for i in range(70):
    key = mlist[i % len(mlist)] if i < len(mlist) * 2 else rnd.choice(mlist)
    if i in (57, 58):
        key = ("MG", "ZS EV") if i == 57 else ("Tesla", "Model 3")        # electric cars that visit the Riyadh chargers
    mid, tname = models[key]
    cc = "SA" if i >= 56 else "EG"
    v = add("VEHICLE", vehicle_model_id=mid, country_id=ctry[cc], plate_number=plate(cc), color=rnd.choice(["White", "Black", "Silver", "Grey", "Blue", "Red"]))
    VEH.append(dict(id=v, type=tname, owner=None, cc=cc))
# owners: each Egyptian customer owns 1-2 Egyptian vehicles, each Saudi customer one Saudi vehicle; the rest are visitors' vehicles
eg_v = [v for v in VEH if v["cc"] == "EG"]
sa_v = [v for v in VEH if v["cc"] == "SA"]
vi = 0
for c in CUST:
    if CUST_CC[c] == "SA":
        continue
    for k in range(rnd.choice([1, 1, 2])):
        if vi >= 44:
            break
        eg_v[vi]["owner"] = c
        add("CUSTOMER_VEHICLE", customer_id=c, vehicle_id=eg_v[vi]["id"], start_date=dt.date(2026, rnd.randint(1, 8), rnd.randint(1, 28)), end_date=None)
        vi += 1
for c, v in zip([c for c in CUST if CUST_CC[c] == "SA"], sa_v):
    v["owner"] = c
    add("CUSTOMER_VEHICLE", customer_id=c, vehicle_id=v["id"], start_date=dt.date(2026, rnd.randint(1, 8), rnd.randint(1, 28)), end_date=None)
NEVER = eg_v[-5:] + sa_v[-1:]            # registered but never parked (report 9): 5 Egyptian + 1 Saudi, none of them owned
never_ids = {v["id"] for v in NEVER}
assert all(v["owner"] is None for v in NEVER)
EVV = [v for v in VEH if v["type"] == "ELECTRIC" and v["id"] not in never_ids]
POOL = [v for v in VEH if v["id"] not in never_ids and v["type"] != "ELECTRIC"]
POOL_CC = {c: [v for v in POOL if v["cc"] == c] for c in ("EG", "SA")}
EV_CC = {c: [v for v in EVV if v["cc"] == c] for c in ("EG", "SA")}
for c in ("EG", "SA"):
    assert EV_CC[c], f"no electric vehicle for {c}"

# ------------------------------------------------------------------ pricing
BANDS = {"EG": [(0, 60, 20), (60, 180, 40), (180, 480, 70), (480, 1440, 100)], "SA": [(0, 60, 5), (60, 180, 10), (180, 480, 18), (480, 1440, 30)]}
DAILYMAX = {"EG": 120, "SA": 40}
TARIFFS = {}
for l in LOTS:
    lm = D("1.20") if l["id"] == 1 else D("1.00")
    for z in l["zones"]:
        if z % 5 == 0 and l["cc"] == "EG":                      # an older tariff, closed on 1 Jan 2026 (versioning example)
            old_t = add("TARIFF", parking_zone_id=z, tariff_name="2025 standard", valid_from=dt.date(2025, 1, 1), valid_to=dt.date(2026, 1, 1), daily_max=DAILYMAX[l["cc"]])
            for a, b, p in BANDS[l["cc"]]:
                add("TARIFF_RULE", tariff_id=old_t, from_minute=a, to_minute=b, price=round(float(D(p) * lm * D("0.9")), 2))
        tid = add("TARIFF", parking_zone_id=z, tariff_name="2026 standard", valid_from=dt.date(2026, 1, 1), valid_to=None, daily_max=DAILYMAX[l["cc"]])
        bands = [(a, b, float(D(p) * lm)) for a, b, p in BANDS[l["cc"]]]
        for a, b, p in bands:
            add("TARIFF_RULE", tariff_id=tid, from_minute=a, to_minute=b, price=p)
        for vn, vt in vtype.items():
            add("VEHICLE_TYPE_RATE", tariff_id=tid, vehicle_type_id=vt, multiplier=VTM[vn])
        peaks = []
        for wd in (7, 1, 2, 3, 4):          # Sunday to Thursday: Friday and Saturday are the weekend in Egypt and Saudi Arabia
            for a, b, pct in ((420, 600, 15), (960, 1140, 20)):
                add("PEAK_PERIOD", tariff_id=tid, weekday=wd, start_minute=a, end_minute=b, surcharge_pct=pct)
                peaks.append((wd, a, b, D(pct)))
        TARIFFS[z] = dict(id=tid, bands=bands, dmax=D(DAILYMAX[l["cc"]]), peaks=peaks)
HOL = {"EG": {dt.date(2026, 10, 6): D("1.25")}, "SA": {}}
add("HOLIDAY", country_id=ctry["EG"], holiday_date=dt.date(2026, 10, 6), holiday_name="Armed Forces Day", price_factor=1.25)
add("HOLIDAY", country_id=ctry["EG"], holiday_date=dt.date(2027, 1, 7), holiday_name="Coptic Christmas", price_factor=1.20)
add("HOLIDAY", country_id=ctry["SA"], holiday_date=dt.date(2026, 9, 23), holiday_name="Saudi National Day", price_factor=1.30)
EVENTS = {}
ev1 = add("SPECIAL_EVENT", event_name="Cairo Auto Expo 2026", start_time=dt.datetime(2026, 11, 20, 10, 0), end_time=dt.datetime(2026, 11, 22, 22, 0), organizer="Expo Events Egypt")
ev2 = add("SPECIAL_EVENT", event_name="Riyadh Season Concert", start_time=dt.datetime(2026, 12, 5, 18, 0), end_time=dt.datetime(2026, 12, 5, 23, 59), organizer="Riyadh Entertainment")
add("EVENT_ALLOCATION", special_event_id=ev1, parking_lot_id=1, allocated_spaces=4, flat_rate=150)
add("EVENT_ALLOCATION", special_event_id=ev2, parking_lot_id=4, allocated_spaces=4, flat_rate=60)
EVENTS = [(1, dt.datetime(2026, 11, 20, 10, 0), dt.datetime(2026, 11, 22, 22, 0), D(150)), (4, dt.datetime(2026, 12, 5, 18, 0), dt.datetime(2026, 12, 5, 23, 59), D(60))]
d1 = add("DISCOUNT", discount_name="Student 10%", discount_percent=10, discount_amount=None, valid_from=dt.date(2026, 9, 1), valid_to=None)
d2 = add("DISCOUNT", discount_name="Winter 15 EGP off", discount_percent=None, discount_amount=15, valid_from=dt.date(2026, 11, 1), valid_to=dt.date(2027, 3, 1))
d3 = add("DISCOUNT", discount_name="Loyalty 5%", discount_percent=5, discount_amount=None, valid_from=dt.date(2026, 1, 1), valid_to=None)
cp1 = add("COUPON", discount_id=d1, coupon_code="STUDENT10", max_uses=50, expiry_date=dt.date(2027, 6, 30))
cp2 = add("COUPON", discount_id=d2, coupon_code="WINTER15", max_uses=20, expiry_date=dt.date(2027, 2, 28))
MERCH = [add("MERCHANT", parking_lot_id=1, merchant_name="Carrefour City Stars", contact_phone="02 2480 1000"), add("MERCHANT", parking_lot_id=1, merchant_name="Cinema Galaxy", contact_phone="02 2480 2000"),
         add("MERCHANT", parking_lot_id=2, merchant_name="Heliopolis Pharmacy", contact_phone="02 2417 3000"), add("MERCHANT", parking_lot_id=4, merchant_name="Panda Olaya", contact_phone="011 462 1000")]
MERCH_LOT = {MERCH[0]: 1, MERCH[1]: 1, MERCH[2]: 2, MERCH[3]: 4}


def block_price(l, z, vt, st, bstart, bend, country, band=None):
    """band: the minutes the band price is taken for (the total of a two-part stay); this block then carries its share dur/band of price and daily maximum."""
    t = TARIFFS[z]
    dur = mins(bstart, bend)
    bd = dur if band is None else band
    price = D(0)
    for a, b, p in t["bands"]:
        if a < bd <= b:
            price = D(p)
            break
    share = D(dur) / D(bd)
    price = price * VTM[vt] * STM[st] * share
    f = HOL[country].get(bstart.date(), D(1))
    price = price * f
    sur = D(0)
    day = bstart.replace(hour=0, minute=0, second=0)
    while day < bend:
        wd = day.weekday() + 1
        for w, a, b, pct in t["peaks"]:
            if w == wd:
                ps, pe = day + dt.timedelta(minutes=a), day + dt.timedelta(minutes=b)
                ov = max(0.0, mins(max(ps, bstart), min(pe, bend)))
                if ov > 0:
                    sur += price * pct / 100 * D(ov) / D(dur)
        day += dt.timedelta(days=1)
    return min(price + sur, t["dmax"] * share)


def outside_fee(l, z, vt, st, entry, rs, re_, ex, country):
    """BR-15: early arrival [entry, rs) and overstay [re, exit) are ONE stay: the band follows their total minutes, holiday/peak/event follow the real time of each part."""
    parts = []
    if min(rs, ex) > entry:
        parts.append((entry, min(rs, ex)))
    if ex > max(re_, entry):
        parts.append((max(re_, entry), ex))
    total_min = sum(mins(a, b) for a, b in parts)
    if total_min <= 0:
        return D(0)
    for lid, es, ee, flat in EVENTS:
        if lid == l["id"] and any(a < ee and b > es for a, b in parts):
            return flat
    if total_min > 1440:
        return stay_fee(l, z, vt, st, entry, entry + dt.timedelta(minutes=total_min), country)
    return sum((block_price(l, z, vt, st, a, b, country, band=total_min) for a, b in parts), D(0))


def stay_fee(l, z, vt, st, entry, exit_, country, minutes_only=None):
    """BR-01 / BR-13 / BR-14: event flat rate once, else 24-hour blocks."""
    for lid, es, ee, flat in EVENTS:
        if lid == l["id"] and entry < ee and exit_ > es:
            return flat
    total, bs = D(0), entry
    while bs < exit_:
        be = min(bs + dt.timedelta(hours=24), exit_)
        total += block_price(l, z, vt, st, bs, be, country)
        bs = be
    return total


# ------------------------------------------------------------------ permits, reservations, sessions
PLANS = {}
for l in LOTS:
    for nm, price, maxp, maxv in (("Monthly Single", 1200 if l["cc"] == "EG" else 300, 6, 1), ("Monthly Family", 1800 if l["cc"] == "EG" else 450, 4, 2)):
        PLANS[(l["id"], nm)] = add("SUBSCRIPTION_PLAN", parking_lot_id=l["id"], plan_name=nm, monthly_price=price, max_permits=maxp, max_vehicles=maxv)
ALLOC = {}
for acc, lot, quota, fee, ov, sd in ((CORP[0], 1, 3, 3500, "N", dt.date(2026, 6, 1)), (CORP[1], 2, 2, 2400, "Y", dt.date(2026, 8, 1)), (CORP[2], 4, 2, 900, "N", dt.date(2026, 9, 1))):
    ALLOC[acc] = add("CORPORATE_ALLOCATION", corporate_account_id=acc, parking_lot_id=lot, space_quota=quota, monthly_fee=fee, overflow_allowed=ov, start_date=sd, end_date=None)
ACC_LOT = {CORP[0]: 1, CORP[1]: 2, CORP[2]: 4}

PERMITS = []     # dict(id, lot, vehicles[], customer, corp, start, end)
LOTCC = {l["id"]: l["cc"] for l in LOTS}
USED_PV = set()  # vehicle ids already on a permit (a vehicle is on one current permit at a time, R13)
perm_veh = {c: [v for v in POOL if v["owner"] and v["cc"] == c] for c in ("EG", "SA")}
for c in perm_veh:
    rnd.shuffle(perm_veh[c])
permit_plan = [(1, "Monthly Single"), (1, "Monthly Family"), (2, "Monthly Single"), (2, "Monthly Single"), (3, "Monthly Single"), (4, "Monthly Single"), (1, "Monthly Single"), (2, "Monthly Family"),
               (3, "Monthly Family"), (4, "Monthly Single")]
used_cust_permit = set()
for lid, pn in permit_plan:
    cc = LOTCC[lid]
    v = next(x for x in perm_veh[cc] if x["owner"] not in used_cust_permit and x["id"] not in USED_PV)
    used_cust_permit.add(v["owner"])
    USED_PV.add(v["id"])
    start = dt.date(2026, rnd.choice([9, 10, 11, 12]), rnd.randint(1, 20))
    if len(PERMITS) in (1, 4, 6):                                      # expiring within 30 days (report 12)
        end = TODAY + dt.timedelta(days=rnd.randint(3, 25))
        start = end - dt.timedelta(days=30)
    else:
        end = max(start + dt.timedelta(days=rnd.choice([30, 90, 180])), TODAY + dt.timedelta(days=45))     # still valid today
    pid = add("MONTHLY_PERMIT", subscription_plan_id=PLANS[(lid, pn)], customer_id=v["owner"], corporate_account_id=None, start_date=start, end_date=end, permit_status="ACTIVE")
    vs = [v]
    if pn == "Monthly Family":
        o = next((x for x in perm_veh[cc] if x["owner"] == v["owner"] and x["id"] not in USED_PV), None) or next(x for x in POOL if x["cc"] == cc and x["id"] not in USED_PV and x["id"] not in {y["id"] for y in perm_veh[cc]})
        USED_PV.add(o["id"])
        vs.append(o)
    PERMITS.append(dict(id=pid, lot=lid, vehicles=vs, customer=v["owner"], corp=None, start=start, end=end))
# corporate permits (vehicles not on any other permit)
for acc, n in ((CORP[0], 3), (CORP[1], 2), (CORP[2], 2)):
    lid = ACC_LOT[acc]
    cc = LOTCC[lid]
    for k in range(n):
        v = rnd.choice([x for x in POOL if x["cc"] == cc and x["id"] not in USED_PV])
        USED_PV.add(v["id"])
        start, end = dt.date(2026, 10, 1), dt.date(2027, 3, 31)
        pid = add("MONTHLY_PERMIT", subscription_plan_id=PLANS[(lid, "Monthly Single")], customer_id=None, corporate_account_id=acc, start_date=start, end_date=end, permit_status="ACTIVE")
        PERMITS.append(dict(id=pid, lot=lid, vehicles=[v], customer=None, corp=acc, start=start, end=end))
# two cancelled permits (history, vehicles removed at the end date)
for lid in (3, 4):
    cc = LOTCC[lid]
    v = rnd.choice([x for x in POOL if x["cc"] == cc and x["id"] not in USED_PV])
    USED_PV.add(v["id"])
    cust = rnd.choice([c for c in CUST if CUST_CC[c] == cc])
    reg = next(c["registered_at"] for c in ROWS["CUSTOMER"] if c["customer_id"] == cust)
    pstart = max(dt.date(2026, 5, 1), reg + dt.timedelta(days=1))                       # never before the customer exists (review C-16)
    pid = add("MONTHLY_PERMIT", subscription_plan_id=PLANS[(lid, "Monthly Single")], customer_id=cust, corporate_account_id=None, start_date=pstart, end_date=dt.date(2026, 8, 31), permit_status="CANCELLED")
    PERMITS.append(dict(id=pid, lot=lid, vehicles=[v], customer=cust, corp=None, start=pstart, end=dt.date(2026, 8, 31), dead=True))
for p in PERMITS:
    for i, v in enumerate(p["vehicles"]):
        add("PERMIT_VEHICLE", monthly_permit_id=p["id"], vehicle_id=v["id"], is_primary="Y" if i == 0 else "N", added_date=p["start"], removed_date=p["end"] if p.get("dead") else None)
    cred = add("ACCESS_CREDENTIAL", monthly_permit_id=p["id"], replaces_credential_id=None, credential_type=rnd.choice(["RFID", "CARD", "QR"]), serial_number=f"CR-{p['id']:04d}-A",
               issued_date=p["start"], expiry_date=p["end"] + dt.timedelta(days=30), credential_status="LOST" if p["id"] % 4 == 0 else "ACTIVE")
    if p["id"] % 4 == 0:
        add("ACCESS_CREDENTIAL", monthly_permit_id=p["id"], replaces_credential_id=cred, credential_type="RFID", serial_number=f"CR-{p['id']:04d}-B",
            issued_date=min(p["start"] + dt.timedelta(days=20), TODAY), expiry_date=p["end"] + dt.timedelta(days=30), credential_status="ACTIVE")
# a waiting list exists only when a plan is full (R12): the three waitlisted plans get max_permits equal to their current active permits
sa_c = [c for c in CUST if CUST_CC[c] == "SA"]
wait_plans = []
for lid, pn, cust, when in ((1, "Monthly Single", CUST[5], dt.datetime(2026, 11, 2, 10, 0)), (4, "Monthly Single", sa_c[3], dt.datetime(2026, 11, 20, 9, 30)), (2, "Monthly Family", CUST[12], dt.datetime(2026, 12, 1, 14, 0))):
    add("WAITLIST", subscription_plan_id=PLANS[(lid, pn)], customer_id=cust, requested_at=when, waitlist_status="WAITING")
    wait_plans.append(PLANS[(lid, pn)])
for pr in ROWS["SUBSCRIPTION_PLAN"]:
    if pr["subscription_plan_id"] in wait_plans:
        active = [p for p in PERMITS if not p.get("dead") and next(m for m in ROWS["MONTHLY_PERMIT"] if m["monthly_permit_id"] == p["id"])["subscription_plan_id"] == pr["subscription_plan_id"] and p["end"] >= TODAY]
        pr["max_permits"] = max(1, len(active))

SESS = []        # dicts for every parking session
VBOOK = defaultdict(list)     # vehicle id -> [(entry, exit)]: a vehicle is in one place at a time (R25)
PBOOK = defaultdict(list)     # permit id -> [(entry, exit)]: one vehicle of a permit inside at a time (R24)
BIG = dt.timedelta(days=1)
LOTHOURS = {(r["parking_lot_id"], r["weekday"]): (r["open_minute"], r["close_minute"]) for r in ROWS["OPERATING_HOURS"]}


def free_in(booked, entry, exit_):
    gap = dt.timedelta(minutes=5)
    return all(exit_ + gap <= a or entry >= b + gap for a, b in booked)


def pick_space(pool, entry, exit_):
    """A space with no booking that overlaps [entry, exit_] (5 minutes apart)."""
    cand = [s for s in pool if free_in(s["booked"], entry, exit_)]
    if not cand:
        return None
    s = rnd.choice(cand)
    s["booked"].append((entry, exit_))
    return s


def pick_vehicle(lot, entry, exit_, kind="ord"):
    """A vehicle of the lot's country (5% cross-border) that is free in [entry, exit_]."""
    other = "SA" if lot["cc"] == "EG" else "EG"
    cc = lot["cc"] if rnd.random() < 0.95 else other
    src = EV_CC[cc] if kind == "ev" else POOL_CC[cc]
    cand = [v for v in src if free_in(VBOOK[v["id"]], entry, exit_)]
    if not cand:
        return None
    v = rnd.choice(cand)
    VBOOK[v["id"]].append((entry, exit_))
    return v


def rand_entry(lot, day, lo_h=5, hi_h=20):
    """An entry time inside the lot's operating hours for that weekday."""
    o, c = LOTHOURS[(lot["id"], day.weekday() + 1)]
    if c - o >= 1440:                                                    # open 24 hours: some night arrivals too
        h = rnd.choice(list(range(lo_h, hi_h + 1)) * 3 + list(range(hi_h + 1, 24)) + list(range(0, lo_h)))
        return dt.datetime.combine(day, dt.time(h, rnd.randint(0, 59)))
    m = rnd.randint(max(o, lo_h * 60), max(o + 1, min(c - 120, hi_h * 60)))
    return dt.datetime.combine(day, dt.time(m // 60, m % 60))


def cap_exit(lot, day, entry, exit_):
    """Non-24-hour lots close: shorten the stay so that the car leaves before closing time."""
    o, c = LOTHOURS[(lot["id"], day.weekday() + 1)]
    if c - o >= 1440 or exit_ is None:
        return exit_
    close = dt.datetime.combine(day, dt.time(0, 0)) + dt.timedelta(minutes=c)
    if exit_ > close:
        exit_ = close - dt.timedelta(minutes=5)
    return exit_ if exit_ > entry + dt.timedelta(minutes=15) else None


def tariff_for(z):
    return TARIFFS[z]


def new_session(lot, space, veh, entry, exit_, **kw):
    s = dict(lot=lot, space=space, veh=veh, entry=ts(entry), exit=ts(exit_) if exit_ else None, res=None, permit=None, extra=D(0), voucher=None, charging=None, valet=None, lost=None, **kw)
    SESS.append(s)
    return s


# reservations (premium spaces; a customer books for a vehicle of the lot's country)
RES = []
cust_cc = {c: [x for x in CUST if CUST_CC[x] == c and any(v["owner"] == x for v in POOL)] for c in ("EG", "SA")}
for c in cust_cc:
    rnd.shuffle(cust_cc[c])
for i in range(18):
    lot = LOTS[i % 4]
    cc = lot["cc"]
    c = cust_cc[cc].pop() if cust_cc[cc] else rnd.choice([x for x in CUST if CUST_CC[x] == cc])
    sp = lot["premium"][i % len(lot["premium"])]
    kind = ["used", "used", "used", "used", "cancelled", "noshow", "future", "future", "used"][i % 9]
    veh = next((v for v in POOL if v["owner"] == c), None) or rnd.choice(POOL_CC[cc])
    if kind == "future":
        st = dt.datetime.combine(TODAY + dt.timedelta(days=rnd.randint(1, 6)), dt.time(rnd.choice([9, 10, 14, 18]), 0))
    else:
        st = dt.datetime.combine(START + dt.timedelta(days=rnd.randint(5, 74)), dt.time(rnd.choice([9, 10, 13, 17]), 0))
    en = st + dt.timedelta(hours=rnd.choice([2, 3, 4]))
    if any(r["space"] is sp and r["kind"] != "cancelled" and kind != "cancelled" and st < r["end"] + dt.timedelta(minutes=90) and en + dt.timedelta(minutes=90) > r["start"] for r in RES):
        st += dt.timedelta(days=1); en += dt.timedelta(days=1)
    price = r2(stay_fee(lot, sp["zone"], veh["type"], sp["type"], st, en, cc))
    RES.append(dict(cust=c, veh=veh, space=sp, lot=lot, start=st, end=en, price=price, kind=kind))
for r in RES:
    booked = ts(r["start"] - dt.timedelta(days=rnd.randint(2, 12), hours=rnd.randint(0, 5)))
    kw = {}
    if r["kind"] == "cancelled":
        pen = r2(r["price"] * D("0.20"))
        kw = dict(cancelled_at=ts(r["start"] - dt.timedelta(days=1)), cancel_reason="Customer changed plans", cancel_penalty=pen)
        r["pen"] = pen
    r["id"] = add("RESERVATION", customer_id=r["cust"], vehicle_id=r["veh"]["id"], parking_space_id=r["space"]["id"], start_time=r["start"], end_time=r["end"],
                  quoted_price=r["price"], booked_at=booked, cancelled_at=kw.get("cancelled_at"), cancel_reason=kw.get("cancel_reason"), cancel_penalty=kw.get("cancel_penalty"))
    r["booked"] = booked
for r in RES:
    if r["kind"] != "cancelled":
        r["space"]["booked"].append((r["start"] - dt.timedelta(minutes=10), r["end"] + dt.timedelta(minutes=80)))
for r in RES:
    if r["kind"] == "used":
        entry = r["start"] + dt.timedelta(minutes=rnd.randint(-5, 12))
        exit_ = r["end"] + dt.timedelta(minutes=rnd.choice([0, 0, -10, 25, 70]))
        if not free_in(VBOOK[r["veh"]["id"]], entry, exit_):
            r["kind"] = "noshow"             # the vehicle was elsewhere: the booking was not used
            continue
        VBOOK[r["veh"]["id"]].append((entry, exit_))
        s = new_session(r["lot"], r["space"], r["veh"], entry, exit_, resv=r)
        s["res"] = r
        r["session"] = s

# permit sessions (covered stays) on weekdays, only while the permit is ACTIVE and inside its dates (R06)
for p in PERMITS:
    if p.get("dead"):
        continue
    lot = next(l for l in LOTS if l["id"] == p["lot"])
    day = max(p["start"], START)
    while day <= min(p["end"], TODAY):
        if day.weekday() < 5 and rnd.random() < 0.5:
            v = rnd.choice(p["vehicles"])
            entry = rand_entry(lot, day, 7, 9)
            exit_ = cap_exit(lot, day, entry, entry + dt.timedelta(hours=rnd.randint(7, 10)))
            if exit_ is not None and exit_ > NOW:
                exit_ = None if (day == TODAY and entry <= NOW) else False
            if exit_ is not False and entry <= NOW and (exit_ is not None or day == TODAY):
                end_ = exit_ or entry + BIG
                if free_in(VBOOK[v["id"]], entry, end_) and free_in(PBOOK[p["id"]], entry, end_) and not (exit_ is None and any(x["permit"] is p and x["exit"] is None for x in SESS)):
                    sp = pick_space(lot["pool"], entry, end_)
                    if sp:
                        VBOOK[v["id"]].append((entry, end_))
                        PBOOK[p["id"]].append((entry, end_))
                        s = new_session(lot, sp, v, entry, exit_)
                        s["permit"] = p
        day += dt.timedelta(days=1)

# ordinary sessions
for lot in LOTS:
    day = START
    while day <= TODAY:
        recent = (TODAY - day).days < 30
        if lot["id"] == 1 and recent:
            n = rnd.randint(11, 14); durs = [480, 600, 720, 900, 1080]
        elif lot["busy"] and recent:
            n = rnd.randint(6, 9); durs = [180, 300, 480, 600, 720]
        elif lot["busy"]:
            n = rnd.randint(1, 3); durs = [40, 75, 120, 180, 240, 300]
        else:
            n = rnd.choice([0, 1, 2, 2, 3] if recent else [0, 1, 1, 2]); durs = [40, 75, 120, 180, 240, 300]
        placed, tries = 0, 0
        while placed < n and tries < n * 6:
            tries += 1
            entry = rand_entry(lot, day)
            if entry > NOW:
                continue
            dur = rnd.choice(durs)
            o_, c_ = LOTHOURS[(lot["id"], day.weekday() + 1)]
            if c_ - o_ >= 1440 and rnd.random() < 0.012:
                dur = rnd.choice([1600, 3000])
            exit_ = cap_exit(lot, day, entry, entry + dt.timedelta(minutes=dur + rnd.randint(0, 30)))
            if exit_ is None:
                continue
            if exit_ > NOW:
                if day == TODAY and rnd.random() < 0.7:
                    exit_ = None
                else:
                    continue
            end_ = exit_ or entry + BIG
            pool = lot["pool"] + (lot["acc"] if rnd.random() < 0.08 else [])
            sp = pick_space(pool, entry, end_)
            if not sp:
                continue
            veh = pick_vehicle(lot, entry, end_)
            if veh is None:
                sp["booked"].pop()
                continue
            new_session(lot, sp, veh, entry, exit_)
            placed += 1
        day += dt.timedelta(days=1)
# EV sessions with charging
for lot in LOTS:
    for k in range(6):
        ev = lot["ev"][0]
        day = TODAY - dt.timedelta(days=rnd.randint(1, 55))
        entry = rand_entry(lot, day, 8, 18)
        exit_ = cap_exit(lot, day, entry, entry + dt.timedelta(minutes=rnd.choice([120, 180, 240])))
        if exit_ is None or entry > NOW or exit_ > NOW:
            continue
        sp = pick_space([ev], entry, exit_)
        if not sp:
            continue
        veh = pick_vehicle(lot, entry, exit_, "ev")
        if veh is None:
            sp["booked"].pop()
            continue
        s = new_session(lot, ev, veh, entry, exit_)
        kwh = D(rnd.randint(80, 300)) / 10
        price_kwh = D("3.5") if lot["cc"] == "EG" else D("0.8")
        s["charging"] = dict(start=entry + dt.timedelta(minutes=5), end=exit_ - dt.timedelta(minutes=10), kwh=kwh, cost=r2(kwh * price_kwh), charger=ev["charger"])
        s["extra"] += s["charging"]["cost"]
SESS.sort(key=lambda s: s["entry"])
# per-session extras
open_sessions = [s for s in SESS if s["exit"] is None]
closed = [s for s in SESS if s["exit"] is not None]
for s in rnd.sample([x for x in closed if not x["permit"] and not x["res"]], 8):
    s["valet"] = dict(fee=r2(D(40) if s["lot"]["cc"] == "EG" else D(10)))
    s["extra"] += s["valet"]["fee"]
for s in rnd.sample([x for x in closed if not x["permit"] and not x["res"]], 4):
    s["lost"] = dict(pen=r2(D(100) if s["lot"]["cc"] == "EG" else D(25)))
    s["extra"] += s["lost"]["pen"]
for s in SESS:
    s["tariff"] = TARIFFS[s["space"]["zone"]]
vouch_sessions = [s for s in closed if s["lot"]["id"] in MERCH_LOT.values() and not s["permit"] and not s["res"]][:10]
for s in vouch_sessions:
    ms = [m for m, lo in MERCH_LOT.items() if lo == s["lot"]["id"]]
    s["voucher"] = dict(merchant=rnd.choice(ms), minutes=rnd.choice([30, 60, 120]))

# write sessions, tickets, logs, plate events
SID = {}
for s in SESS:
    s["id"] = add("PARKING_SESSION", vehicle_id=s["veh"]["id"], parking_space_id=s["space"]["id"], tariff_id=s["tariff"]["id"], reservation_id=s["res"]["id"] if s["res"] else None,
                  monthly_permit_id=s["permit"]["id"] if s["permit"] else None, entry_time=s["entry"], exit_time=s["exit"])
    s["ticket"] = add("TICKET", parking_session_id=s["id"], ticket_number=f"TK-{s['id']:06d}", ticket_status="ACTIVE")
    sensor = s["lot"]["sensors"].get(s["space"]["id"])
    add("SPACE_OCCUPANCY_LOG", parking_space_id=s["space"]["id"], device_id=sensor, changed_at=s["entry"], new_status="OCCUPIED")
    if s["exit"]:
        add("SPACE_OCCUPANCY_LOG", parking_space_id=s["space"]["id"], device_id=sensor, changed_at=s["exit"], new_status="AVAILABLE")
    c1, c2 = s["lot"]["cams"]
    if s["charging"]:
        c = s["charging"]
        add("CHARGING_SESSION", parking_session_id=s["id"], device_id=c["charger"], start_time=ts(c["start"]), end_time=ts(c["end"]), energy_kwh=c["kwh"], charging_cost=c["cost"])
VPLATE = {}
for v in VEH:
    VPLATE[v["id"]] = None
plates = {r["vehicle_id"]: r["plate_number"] for r in ROWS["VEHICLE"]}
for s in SESS:
    if rnd.random() < 0.3:
        c1, c2 = s["lot"]["cams"]
        add("PLATE_RECOGNITION_EVENT", device_id=c1, parking_session_id=s["id"], event_time=s["entry"] - dt.timedelta(seconds=15), plate_read=plates[s["veh"]["id"]], direction="IN", confidence=round(rnd.uniform(86, 99.5), 2))
        if s["exit"]:   # the model links one plate read per session (the entry read, UNIQUE); the exit read is stored unlinked
            add("PLATE_RECOGNITION_EVENT", device_id=c2, parking_session_id=None, event_time=s["exit"] + dt.timedelta(seconds=10), plate_read=plates[s["veh"]["id"]], direction="OUT", confidence=round(rnd.uniform(86, 99.5), 2))
for s in SESS:
    if s["valet"]:
        vemp = s["lot"]["emp"]["VALET"][0]
        add("VALET_REQUEST", parking_session_id=s["id"], employee_id=vemp, key_tag_no=f"K-{s['id']:04d}", requested_at=s["exit"] - dt.timedelta(minutes=12), returned_at=s["exit"] - dt.timedelta(minutes=3), valet_fee=s["valet"]["fee"])
    if s["lost"]:
        t = add("LOST_TICKET_REPORT", ticket_id=s["ticket"], employee_id=s["lot"]["emp"]["ATTENDANT"][0], reported_at=s["exit"] - dt.timedelta(minutes=8), penalty_amount=s["lost"]["pen"], verification_note="Plate and ID checked at exit")
    if s["voucher"]:
        v_ = s["voucher"]
        add("VALIDATION_VOUCHER", merchant_id=v_["merchant"], parking_session_id=s["id"], voucher_code=f"VCH-{s['id']:05d}", free_minutes=v_["minutes"], issued_at=s["entry"] + dt.timedelta(minutes=30))
for m_ in MERCH:           # some unredeemed vouchers
    for k in range(2):
        add("VALIDATION_VOUCHER", merchant_id=m_, parking_session_id=None, voucher_code=f"UNUSED-{m_}-{k}", free_minutes=60, issued_at=NOW - dt.timedelta(days=k + 1))

# ------------------------------------------------------------------ cash drawers
DRAWER = {}       # (lot id, date) -> id
for lot in LOTS:
    for d in range(45):
        day = TODAY - dt.timedelta(days=d)
        o = dt.datetime.combine(day, dt.time(6, 0))
        cl = dt.datetime.combine(day, dt.time(23, 0)) if day < TODAY else None
        DRAWER[(lot["id"], day)] = dict(id=add("CASH_DRAWER_SESSION", gate_id=lot["gates"]["Exit A"], cashier_id=lot["emp"]["CASHIER"][d % 2], reconciled_by_id=lot["manager"] if cl else None,
                                               opened_at=o, closed_at=cl, opening_balance=500, counted_balance=None), cash=D(0), lot=lot["id"], day=day)
# ------------------------------------------------------------------ payments
PAY = []


def make_payment(**kw):
    pid = add("PAYMENT", **kw)
    total = r2(D(kw["base_amount"]) - D(kw["discount_value"]) + D(kw["tax_amount"]))
    if kw["payment_method"] == "CARD" and rnd.random() < 0.12:
        add("PAYMENT_TRANSACTION", payment_id=pid, attempt_time=kw["created_at"] - dt.timedelta(seconds=40), txn_status="DECLINED", amount=total if total > 0 else 1, gateway_ref=f"GW{pid:07d}D", decline_reason="Insufficient funds")
    add("PAYMENT_TRANSACTION", payment_id=pid, attempt_time=kw["created_at"], txn_status="APPROVED", amount=total if total > 0 else 1, gateway_ref=f"GW{pid:07d}")
    PAY.append(dict(id=pid, total=total, method=kw["payment_method"], drawer=kw.get("cash_drawer_session_id"), **{k: kw.get(k) for k in ("reservation_id", "parking_session_id")}))
    return pid


used_coupons = defaultdict(int)
for s in closed:
    if s["permit"]:
        continue
    lot, z, vt, st = s["lot"], s["space"]["zone"], s["veh"]["type"], s["space"]["type"]
    cc = lot["cc"]
    entry, ex = s["entry"], s["exit"]
    if s["res"]:
        r = s["res"]
        fee = outside_fee(lot, z, vt, st, entry, r["start"], r["end"], ex, cc)      # early arrival + overstay: one stay, judged at the real times (BR-15)
    else:
        fee = stay_fee(lot, z, vt, st, entry, ex, cc)
    base = r2(fee + s["extra"])
    if base == 0:
        continue
    disc = D(0)
    kw = {}
    if s["voucher"]:
        free = block_price(lot, z, vt, st, entry, entry + dt.timedelta(minutes=s["voucher"]["minutes"]), cc)
        disc = min(r2(free), r2(fee))
    elif rnd.random() < 0.08 and used_coupons[cp1] < 50 and cc == "EG":
        used_coupons[cp1] += 1
        disc = r2(fee * D("0.10"))
        kw["coupon_id"] = cp1
    elif rnd.random() < 0.05:
        disc = r2(fee * D("0.05"))
        kw["discount_id"] = d3
    taxable = base - disc
    rate = TAXRATE[cc]
    tx = r2(taxable * rate / 100)
    if base - disc + tx <= 0:
        continue                                  # BR-15: a session that owes nothing has no payment
    exit_day = ex.date()
    method = rnd.choice(["CASH", "CARD", "CARD", "WALLET"])
    minute = ex.hour * 60 + ex.minute
    dev = drawer = None
    if method == "CASH":
        if 360 <= minute < 1380 and (lot["id"], exit_day) in DRAWER:
            drawer = DRAWER[(lot["id"], exit_day)]
        else:
            dev = lot["kiosk"]
    elif rnd.random() < 0.3:
        dev = lot["kiosk"]
    pid = make_payment(parking_session_id=s["id"], reservation_id=None, monthly_permit_id=None, violation_id=None, tax_id=tax["EG"] if cc == "EG" else tax["SA"], coupon_id=kw.get("coupon_id"),
                       discount_id=kw.get("discount_id"), device_id=dev, cash_drawer_session_id=drawer["id"] if drawer else None, payment_method=method, base_amount=base, discount_value=disc,
                       tax_amount=tx, created_at=ex - dt.timedelta(minutes=min(1 + (s["id"] * 7) % 5, max(1, int(mins(entry, ex)) - 1))))   # pay first, then drive out: 1 to 5 minutes before the exit (review C-01, F-09)
    if drawer:
        drawer["cash"] += r2(base - disc + tx)
# reservation payments at booking + refunds
for r in RES:
    lot = r["lot"]; cc = lot["cc"]
    tx = r2(r["price"] * TAXRATE[cc] / 100)
    method = rnd.choice(["CARD", "CARD", "WALLET"])
    pid = make_payment(parking_session_id=None, reservation_id=r["id"], monthly_permit_id=None, violation_id=None, tax_id=tax["EG"] if cc == "EG" else tax["SA"], coupon_id=None, discount_id=None,
                       device_id=None, cash_drawer_session_id=None, payment_method=method, base_amount=r["price"], discount_value=0, tax_amount=tx, created_at=r["booked"])
    r["pay"] = pid
    if r["kind"] == "cancelled":
        total = r2(r["price"] + tx)
        add("REFUND", payment_id=pid, employee_id=lot["emp"]["CASHIER"][0], refund_amount=r2(total - r["pen"]), reason="Reservation cancelled before start (price minus penalty)", refunded_at=r["start"] - dt.timedelta(days=1) + dt.timedelta(minutes=5))
# permit payments (first month of each customer permit)
for p in PERMITS:
    if p["customer"] and not p.get("dead"):
        lot = next(l for l in LOTS if l["id"] == p["lot"]); cc = lot["cc"]
        plan = next(x for x in ROWS["SUBSCRIPTION_PLAN"] if x["subscription_plan_id"] == next(m["subscription_plan_id"] for m in ROWS["MONTHLY_PERMIT"] if m["monthly_permit_id"] == p["id"]))
        base = r2(plan["monthly_price"] * max(1, round((p["end"] - p["start"]).days / 30))); tx = r2(base * TAXRATE[cc] / 100)
        make_payment(parking_session_id=None, reservation_id=None, monthly_permit_id=p["id"], violation_id=None, tax_id=tax["EG"] if cc == "EG" else tax["SA"], coupon_id=None, discount_id=None,
                     device_id=None, cash_drawer_session_id=None, payment_method=rnd.choice(["CARD", "WALLET"]), base_amount=base, discount_value=0, tax_amount=tx,
                     created_at=dt.datetime.combine(p["start"], dt.time(10, 0)))
# a few refunds on session payments (service failure)
sess_pays = [p for p in PAY if p["parking_session_id"] and p["total"] > 20]
for p in rnd.sample(sess_pays, 6):
    sess = next(s for s in SESS if s["id"] == p["parking_session_id"])
    amt = r2(p["total"] * D("0.5"))
    add("REFUND", payment_id=p["id"], employee_id=sess["lot"]["emp"]["CASHIER"][1], refund_amount=amt, reason=rnd.choice(["Gate fault, goodwill refund", "Overcharged after sensor error", "Customer complaint resolved"]),
        refunded_at=sess["exit"] + dt.timedelta(hours=3))
    p["refund"] = amt
# drawers: counted balance = expected (opening + cash payments - cash refunds) +/- small variance
refund_by_pay = defaultdict(Decimal)
for r_ in ROWS["REFUND"]:
    refund_by_pay[r_["payment_id"]] += D(r_["refund_amount"])
for d in DRAWER.values():
    cash_ref = sum((refund_by_pay[p["id"]] for p in PAY if p["drawer"] == d["id"]), D(0))
    row = next(x for x in ROWS["CASH_DRAWER_SESSION"] if x["cash_drawer_session_id"] == d["id"])
    if row["closed_at"] is not None:
        expected = D(row["opening_balance"]) + d["cash"] - cash_ref
        row["counted_balance"] = max(D(0), r2(expected + D(rnd.choice([0] * 12 + [-5, -10, 2, 5, -20]))))
# kiosk cash collections
for lot in LOTS:
    for w in range(7):
        add("CASH_COLLECTION", device_id=lot["kiosk"], employee_id=lot["emp"]["CASHIER"][0], collected_at=dt.datetime.combine(TODAY - dt.timedelta(days=w * 7 + 1), dt.time(22, 30)),
            canister_no=f"CAN-{lot['id']}{w:02d}", coins_amount=rnd.randint(20, 150), bills_amount=rnd.randint(400, 3000))

# ------------------------------------------------------------------ invoices
inv_no = 1
for acc in CORP:
    alloc = ALLOC[acc]
    for month in (dt.date(2026, 10, 1), dt.date(2026, 11, 1), dt.date(2026, 12, 1)):
        inv = add("INVOICE", invoice_number=f"INV-2026-{inv_no:04d}", customer_id=None, corporate_account_id=acc, issue_date=month, due_date=month + dt.timedelta(days=30))
        inv_no += 1
        fee = next(a["monthly_fee"] for a in ROWS["CORPORATE_ALLOCATION"] if a["corporate_allocation_id"] == alloc)
        add("INVOICE_LINE", invoice_id=inv, line_no=1, parking_session_id=None, reservation_id=None, monthly_permit_id=None, corporate_allocation_id=alloc, description=f"Monthly space allocation {month:%B %Y}", line_amount=fee)
        for k, p in enumerate([x for x in PERMITS if x["corp"] == acc], 2):
            plan_price = next(pl["monthly_price"] for pl in ROWS["SUBSCRIPTION_PLAN"] if pl["subscription_plan_id"] == next(m["subscription_plan_id"] for m in ROWS["MONTHLY_PERMIT"] if m["monthly_permit_id"] == p["id"]))
            add("INVOICE_LINE", invoice_id=inv, line_no=k, parking_session_id=None, reservation_id=None, monthly_permit_id=p["id"], corporate_allocation_id=None, description=f"Permit {month:%B %Y}", line_amount=r2(plan_price))
for r in [x for x in RES if x["kind"] == "used"][:5]:
    inv = add("INVOICE", invoice_number=f"INV-2026-{inv_no:04d}", customer_id=r["cust"], corporate_account_id=None, issue_date=r["start"].date(), due_date=r["start"].date() + dt.timedelta(days=14))
    inv_no += 1
    add("INVOICE_LINE", invoice_id=inv, line_no=1, parking_session_id=None, reservation_id=r["id"], monthly_permit_id=None, corporate_allocation_id=None, description="Reserved space", line_amount=r["price"])
    own = [s for s in closed if s["veh"]["owner"] == r["cust"] and not s["permit"] and not s["res"]][:2]
    for k, s in enumerate(own, 2):
        pay = next((p for p in PAY if p["parking_session_id"] == s["id"]), None)
        add("INVOICE_LINE", invoice_id=inv, line_no=k, parking_session_id=s["id"], reservation_id=None, monthly_permit_id=None, corporate_allocation_id=None,
            description=f"Parking session {s['entry']:%d %b %Y}", line_amount=pay["total"] if pay else 0)

# ------------------------------------------------------------------ violations, incidents, blacklist, maintenance, notifications, accounts, audit
vt_ = {n: add("VIOLATION_TYPE", type_name=n, default_fine=f) for n, f in (("Overstay beyond ticket", 100), ("Parking in a reserved space", 200), ("Blocking an exit", 300), ("No valid ticket", 150), ("Wrong zone", 80))}
VIOL = []
for i in range(22):
    lot = rnd.choice(LOTS)
    vt = rnd.choice(list(vt_))
    fine = dict((n, f) for n, f in (("Overstay beyond ticket", 100), ("Parking in a reserved space", 200), ("Blocking an exit", 300), ("No valid ticket", 150), ("Wrong zone", 80)))[vt]
    if lot["cc"] == "SA":
        fine = fine // 4
    v = rnd.choice(POOL_CC[lot["cc"]])
    at = dt.datetime.combine(TODAY - dt.timedelta(days=rnd.randint(1, 60)), dt.time(rnd.randint(8, 20), rnd.randint(0, 59)))
    vid = add("VIOLATION", violation_type_id=vt_[vt], vehicle_id=v["id"], parking_lot_id=lot["id"], employee_id=lot["emp"]["ENFORCEMENT"][0], issued_at=at, fine_amount=fine, location_note=f"Level {rnd.randint(1, 2)}")
    VIOL.append(dict(id=vid, lot=lot, fine=D(fine), at=at, veh=v))
    add("VIOLATION_PHOTO", violation_id=vid, photo_url=f"https://photos.example.com/violations/{vid}/1.jpg")
    if rnd.random() < 0.4:
        add("VIOLATION_PHOTO", violation_id=vid, photo_url=f"https://photos.example.com/violations/{vid}/2.jpg")
for v in VIOL[:13]:                          # 13 paid, the rest unpaid (report 13)
    cc = v["lot"]["cc"]
    tx = r2(v["fine"] * 0)   # fines carry no VAT
    make_payment(parking_session_id=None, reservation_id=None, monthly_permit_id=None, violation_id=v["id"], tax_id=None, coupon_id=None, discount_id=None, device_id=None,
                 cash_drawer_session_id=None, payment_method=rnd.choice(["CARD", "CASH", "WALLET"]), base_amount=v["fine"], discount_value=0, tax_amount=0, created_at=min(v["at"] + dt.timedelta(days=rnd.randint(1, 6)), NOW - dt.timedelta(hours=1)))
itypes = {}
for n, d in (("Vehicle damage", "Scratch or dent reported"), ("Theft", "Item or vehicle theft"), ("Barrier fault", "Gate barrier failed"), ("Fire alarm", "Alarm triggered")):
    itypes[n] = add("INCIDENT_TYPE", type_name=n, description=d)
for i in range(8):
    lot = rnd.choice(LOTS)
    iid = add("INCIDENT", incident_type_id=rnd.choice(list(itypes.values())), parking_lot_id=lot["id"], employee_id=lot["emp"]["MANAGER"][0] if False else lot["manager"],
              vehicle_id=rnd.choice(POOL_CC[lot["cc"]])["id"] if i % 2 == 0 else None, occurred_at=dt.datetime.combine(TODAY - dt.timedelta(days=rnd.randint(1, 50)), dt.time(rnd.randint(8, 22), 15)),
              severity=rnd.choice(["LOW", "MEDIUM", "HIGH"]), description="Reported by the lot manager and logged for follow-up.", incident_status="RESOLVED" if i % 3 else "OPEN")
    add("INCIDENT_PHOTO", incident_id=iid, photo_url=f"https://photos.example.com/incidents/{iid}/1.jpg")
# maintenance
mt = []
for lot in LOTS:
    sd = list(lot["sensors"].values())[0]
    next(d for d in ROWS["DEVICE"] if d["device_id"] == sd)["device_status"] = "FAULTY"     # the task below is about this sensor (review C-13)
    t1 = add("MAINTENANCE_TASK", device_id=sd, parking_space_id=None, description="Sensor not reporting; replace unit", priority="HIGH", reported_at=NOW - dt.timedelta(days=3), task_status="IN_PROGRESS")
    t2 = add("MAINTENANCE_TASK", device_id=None, parking_space_id=lot["plain"][0]["id"], description="Repaint space markings", priority="LOW", reported_at=NOW - dt.timedelta(days=20), task_status="DONE")
    for t in (t1, t2):
        add("MAINTENANCE_LOG", maintenance_task_id=t, employee_id=hq["TECHNICIAN"], visit_time=NOW - dt.timedelta(days=2 if t == t1 else 18), work_done="Inspected and carried out the repair" if t == t2 else "Diagnosed power fault, part ordered", cost=rnd.choice([0, 150, 320]))
# blocks and out-of-service
lot1 = LOTS[0]
add("SPACE_BLOCK", parking_space_id=SPECIAL["block_today"]["id"], block_reason="MAINTENANCE", start_time=dt.datetime.combine(TODAY, dt.time(0, 0)), end_time=dt.datetime.combine(TODAY, dt.time(23, 59)), notes="Floor repair")
add("SPACE_BLOCK", parking_space_id=SPECIAL["block_event"]["id"], block_reason="EVENT", start_time=dt.datetime(2026, 11, 20, 8, 0), end_time=dt.datetime(2026, 11, 22, 23, 0), notes="Auto Expo")
add("SPACE_BLOCK", parking_space_id=SPECIAL["block_vip"]["id"], block_reason="VIP", start_time=dt.datetime.combine(TODAY + dt.timedelta(days=2), dt.time(8, 0)), end_time=dt.datetime.combine(TODAY + dt.timedelta(days=2), dt.time(20, 0)), notes="VIP guests")
oos = SPECIAL["oos"]
add("SPACE_OCCUPANCY_LOG", parking_space_id=oos["id"], device_id=None, changed_at=NOW - dt.timedelta(days=1), new_status="OUT_OF_SERVICE")
add("MAINTENANCE_TASK", device_id=None, parking_space_id=oos["id"], description="Water leak under the space, closed until repaired", priority="HIGH", reported_at=NOW - dt.timedelta(days=1), task_status="OPEN")
# gate overrides
for lot in LOTS[:3]:
    paid_sessions = {x["parking_session_id"] for x in ROWS["PAYMENT"] if x.get("parking_session_id")}
    ss = [s for s in closed if s["lot"] is lot and s["id"] not in paid_sessions][:2]     # a free exit is never on a stay that was paid (review C-12)
    for s in ss:
        add("GATE_OVERRIDE", gate_id=lot["gates"]["Exit A"], employee_id=lot["emp"]["ATTENDANT"][0], parking_session_id=s["id"], override_time=s["exit"] - dt.timedelta(minutes=1), override_type="FREE_EXIT", reason="Barrier did not read the ticket")
add("GATE_OVERRIDE", gate_id=LOTS[3]["gates"]["Entry A"], employee_id=LOTS[3]["emp"]["ATTENDANT"][0], parking_session_id=None, override_time=NOW - dt.timedelta(days=4), override_type="EMERGENCY", reason="Fire drill, all gates opened")
# notifications
for r in RES[:6]:
    add("NOTIFICATION", reservation_id=r["id"], monthly_permit_id=None, violation_id=None, channel=rnd.choice(["SMS", "EMAIL", "PUSH"]), message="Your reservation is confirmed. Please arrive within 30 minutes of the start time.", sent_at=r["booked"] + dt.timedelta(minutes=1))
for p in [x for x in PERMITS if x["end"] <= TODAY + dt.timedelta(days=30) and not x.get("dead")]:
    add("NOTIFICATION", reservation_id=None, monthly_permit_id=p["id"], violation_id=None, channel="EMAIL", message="Your monthly permit expires soon. Renew to keep your space.", sent_at=dt.datetime.combine(TODAY - dt.timedelta(days=1), dt.time(9, 0)))
for v in VIOL[:5]:
    add("NOTIFICATION", reservation_id=None, monthly_permit_id=None, violation_id=v["id"], channel="SMS", message="A parking violation was recorded for your vehicle. Please pay the fine.", sent_at=v["at"] + dt.timedelta(hours=2))
# accounts
UA = []
for k, e in enumerate([x["employee_id"] for x in ROWS["EMPLOYEE"]][:10]):
    UA.append(add("USER_ACCOUNT", username=f"emp{e:03d}", password_hash=hashlib.sha256((f"emp{e:03d}:Demo#2026").encode()).hexdigest(), employee_id=e, customer_id=None, account_status="ACTIVE", created_at=dt.datetime(2026, 9, 1, 9, 0), last_login_at=NOW - dt.timedelta(hours=k * 5)))
for c in CUST[:12]:
    UA.append(add("USER_ACCOUNT", username=f"cust{c:03d}", password_hash=hashlib.sha256((f"cust{c:03d}:Demo#2026").encode()).hexdigest(), employee_id=None, customer_id=c, account_status="ACTIVE", created_at=dt.datetime(2026, 9, 5, 11, 0), last_login_at=NOW - dt.timedelta(days=c % 9)))
# sign-in accounts for the managers of the other lots and for the head-office manager (the first manager already has one among the first ten employees); added after the customer accounts so the existing ids stay the same
_with_account = [x["employee_id"] for x in ROWS["EMPLOYEE"]][:10]
for e in [l["manager"] for l in LOTS] + [HQ_MANAGER]:
    if e not in _with_account:
        UA.append(add("USER_ACCOUNT", username=f"emp{e:03d}", password_hash=hashlib.sha256((f"emp{e:03d}:Demo#2026").encode()).hexdigest(), employee_id=e, customer_id=None, account_status="ACTIVE", created_at=dt.datetime(2026, 9, 1, 9, 0), last_login_at=NOW - dt.timedelta(hours=50 + e)))
# the audit log starts empty: only real changes (and the back-filled refunds of 06_audit.sql) are in it, no invented history
# blacklist LAST. R09 is time-aware: an entry blocks sessions that start after added_at, so every entry is dated after the last session
# of the vehicle (and, for a customer-level entry, of all the customer's vehicles), at least 3 days before "now".
def last_exit(vid):
    xs = [x for x in SESS if x["veh"]["id"] == vid]
    if not xs or any(x["exit"] is None for x in xs):
        return None
    return max(x["exit"] for x in xs)


def owner_last(c):
    ls = [last_exit(v["id"]) for v in VEH if v["owner"] == c]
    ls = [x for x in ls if x is not None]
    return max(ls) if ls and all(last_exit(v["id"]) is not None or not any(x["veh"]["id"] == v["id"] for x in SESS) for v in VEH if v["owner"] == c) else None


cands = [v for v in POOL if last_exit(v["id"]) and last_exit(v["id"]) < NOW - dt.timedelta(days=4)]
rnd.shuffle(cands)
picked = []
for v in cands:
    if len(picked) == 3:
        break
    if not picked and v["owner"] is not None and owner_last(v["owner"]) and owner_last(v["owner"]) < NOW - dt.timedelta(days=4):
        picked.append((v, True))
    elif picked:
        picked.append((v, False))
for k, (v, cust_level) in enumerate(picked):
    last = owner_last(v["owner"]) if cust_level else last_exit(v["id"])
    add("BLACKLIST", vehicle_id=v["id"], customer_id=v["owner"] if cust_level else None, employee_id=hq["ADMIN"], reason=["Repeated unpaid fines", "Gate damage", "Fake ticket"][k],
        added_at=last + dt.timedelta(days=1), lifted_at=(last + dt.timedelta(days=1, hours=6)) if k == 2 else None)

# ------------------------------------------------------------------ emit
FKORDER = {n: [a["fk"] for a in T[n]["attributes"] if a["fk"] and a["fk"] != n] for n in T}
EXTRA = {"PARKING_SESSION": ["PERMIT_VEHICLE", "CUSTOMER_VEHICLE"], "MONTHLY_PERMIT": ["CORPORATE_ALLOCATION"], "BLACKLIST": ["PARKING_SESSION"], "INVOICE_LINE": ["CUSTOMER_VEHICLE", "PERMIT_VEHICLE"],
         "SPACE_OCCUPANCY_LOG": ["SPACE_BLOCK", "RESERVATION"], "PAYMENT": ["SUBSCRIPTION_PLAN"]}
for _n in ("PAYMENT", "PAYMENT_TRANSACTION"):
    FKORDER[_n + "#A"] = []
FKORDER["PAYMENT#A"] = ["TAX", "COUPON", "DISCOUNT", "RESERVATION", "MONTHLY_PERMIT", "VIOLATION"]
FKORDER["PAYMENT_TRANSACTION#A"] = ["PAYMENT#A"]
_pa = {r["payment_id"] for r in ROWS["PAYMENT"] if r["parking_session_id"] is None}
ROWS["PAYMENT#A"] = [r for r in ROWS["PAYMENT"] if r["payment_id"] in _pa]
ROWS["PAYMENT"] = [r for r in ROWS["PAYMENT"] if r["payment_id"] not in _pa]
ROWS["PAYMENT_TRANSACTION#A"] = [r for r in ROWS["PAYMENT_TRANSACTION"] if r["payment_id"] in _pa]
ROWS["PAYMENT_TRANSACTION"] = [r for r in ROWS["PAYMENT_TRANSACTION"] if r["payment_id"] not in _pa]
EXTRA["PARKING_SESSION"] = EXTRA["PARKING_SESSION"] + ["PAYMENT_TRANSACTION#A"]
order, seen = [], set()


def visit(n):
    if n in seen:
        return
    seen.add(n)
    for p in FKORDER[n] + EXTRA.get(n, []):
        visit(p)
    order.append(n)


for n in T:
    visit(n)


def lit(v, typ):
    if v is None:
        return "NULL"
    if isinstance(v, (dt.datetime,)):
        return f"TIMESTAMP '{v:%Y-%m-%d %H:%M:%S}'"
    if isinstance(v, dt.date):
        return f"DATE '{v:%Y-%m-%d}'"
    if isinstance(v, (int, float, Decimal)):
        return str(v)
    return "'" + str(v).replace("'", "''") + "'"


out = ["-- PLMS 05_sample_data.sql: Egyptian and Saudi sample data (EGP / SAR). Generated by r3/build/seed.py; deterministic.\n",
       "-- Run as PARKING after 01-04. Dates are around 18 Dec 2026. Loading order respects every FK and the trigger rules R01-R27.\n",
       "SET DEFINE OFF\n"]
counts = {}
for n in order:
    real = n.split("#")[0]            # PAYMENT#A = payments of reservations, permits and fines, loaded before the sessions
    rows = ROWS.get(n, [])
    counts[n] = len(rows)
    if not rows:
        continue
    out.append(f"\n-- {real} ({len(rows)} rows){' (before the sessions: booking, permit and fine payments)' if '#' in n else ''}\n")
    cols = [a["name"] for a in T[real]["attributes"]]
    types = {a["name"]: a["type"] for a in T[real]["attributes"]}
    if real == "PARKING_SESSION":
        # R25 says an open stay holds its space "until now".  The data is as of 18 Dec, so on a later day an open stay would clash with a booking of 19-21 Dec and the load would fail.
        # The clock-free part of R25 (no two stays on one vehicle or space at the same time) is checked on the loaded data by check_data.py (P-01).
        out.append("ALTER TRIGGER trg_session_overlap DISABLE;\n")
    for r in rows:
        missing = [c for c in r if c not in cols]
        assert not missing, (n, missing)
        cs = [c for c in cols if c in r]
        out.append(f"INSERT INTO {real} ({', '.join(cs)}) VALUES ({', '.join(lit(r[c], types[c]) for c in cs)});\n")
    if real == "PARKING_SESSION":
        out.append("ALTER TRIGGER trg_session_overlap ENABLE;\n")
out.append("\nCOMMIT;\n\n-- Surrogate keys were inserted explicitly: move every identity column past the highest value so the GUI's next insert does not collide.\n")
for e in M["entities"]:
    pk = [a for a in e["attributes"] if a["pk"]]
    if len(pk) == 1 and not pk[0]["fk"] and pk[0]["type"].startswith("NUMBER"):
        out.append(f"ALTER TABLE {e['name']} MODIFY {pk[0]['name']} GENERATED BY DEFAULT AS IDENTITY (START WITH LIMIT VALUE);\n")
out.append("\n-- the ALTER TABLE statements above mark dependent triggers for recompilation; compile them now so any real error shows\nBEGIN DBMS_UTILITY.COMPILE_SCHEMA(USER, FALSE); END;\n/\nBEGIN proc_refresh_space_status; END;\n/\n")
open(os.path.join(PLMS, "r3", "sql", "05_sample_data.sql"), "w").write("".join(out))
json.dump(counts, open(os.path.join(PLMS, "r3", "build", "seed_counts.json"), "w"), indent=1)
empty = [n for n in T if counts.get(n, 0) + counts.get(n + '#A', 0) == 0]
print("rows", sum(counts.values()), "tables with no rows:", empty)
print("sessions", len(SESS), "open", len(open_sessions), "payments", len(PAY), "reservations", len(RES))
