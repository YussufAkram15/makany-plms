"""Column descriptions shared by the DDL generator (COMMENT ON) and the data dictionary."""
import re

SNAP = {("PAYMENT", "base_amount"), ("PAYMENT", "discount_value"), ("VIOLATION", "fine_amount"), ("INVOICE_LINE", "line_amount"),
        ("RESERVATION", "quoted_price"), ("CHARGING_SESSION", "charging_cost"), ("PARKING_SESSION", "tariff_id"),
        ("SPACE_OCCUPANCY_LOG", "parking_space_id")}
CACHE = {("PARKING_SPACE", "space_status"), ("DEVICE", "parking_lot_id"), ("PAYMENT", "tax_amount"), ("PAYMENT_TRANSACTION", "amount")}
assert len(SNAP) == 8 and len(CACHE) == 4

SPECIAL = {
    ("PARKING_SESSION", "tariff_id"): "The tariff valid at entry time; fixed for the whole stay (BR-14). Snapshot.",
    ("PARKING_SESSION", "exit_time"): "NULL while the vehicle is inside: the session is Open. Closed = not NULL (derived, not stored).",
    ("PAYMENT", "base_amount"): "Parking fee and extras before discount and tax, as calculated at payment time. Snapshot (BR-04).",
    ("PAYMENT", "discount_value"): "Value of the coupon, discount or voucher applied. Snapshot (BR-04).",
    ("PAYMENT", "tax_amount"): "Tax printed on the receipt, rounded at the rate of the TAX row used. Deliberate stored copy (BR-04). Total = base - discount + tax (derived).",
    ("PAYMENT", "device_id"): "Kiosk that took the payment. NULL for cashier or online payments. Not together with a cash drawer.",
    ("PAYMENT", "cash_drawer_session_id"): "Cash drawer session that took the cash. NULL for kiosk or online payments.",
    ("PAYMENT_TRANSACTION", "amount"): "Amount sent to the payment gateway for this attempt; equals the payment total. Deliberate stored copy (BR-04).",
    ("RESERVATION", "quoted_price"): "Price quoted and paid at booking. Snapshot (BR-04).",
    ("RESERVATION", "cancelled_at"): "NULL = Booked. Filled with cancel_reason (and an optional penalty) when cancelled.",
    ("VIOLATION", "fine_amount"): "Fine as issued; the violation type's default fine may change later. Snapshot (BR-04).",
    ("INVOICE_LINE", "line_amount"): "Amount billed on this line. Snapshot (BR-04). Invoice total = sum of its lines (derived).",
    ("CHARGING_SESSION", "charging_cost"): "Energy cost at the charger price of that day. Snapshot (BR-04).",
    ("SPACE_OCCUPANCY_LOG", "parking_space_id"): "The space at the time of the event; a sensor can be moved later. Snapshot (BR-20).",
    ("SPACE_OCCUPANCY_LOG", "device_id"): "The sensor that reported the change. NULL = manual change by staff.",
    ("PARKING_SPACE", "space_status"): "Current status, kept in step with the occupancy log, blocks and reservations by triggers and a one-minute job. Cache (BR-05).",
    ("DEVICE", "parking_lot_id"): "Lot of the device, copied from its space or gate for sensors, chargers and cameras. Cache (BR-05); checked by trigger R15.",
    ("AUDIT_LOG", "record_id"): "Key of the changed row (first key column).",
    ("AUDIT_LOG", "record_key2"): "Second key column of the changed row for composite keys (minute, date, ...); NULL otherwise.",
    ("PLATE_RECOGNITION_EVENT", "plate_read"): "Raw text read by the camera; not a foreign key, so unknown or misread plates are still logged.",
    ("PLATE_RECOGNITION_EVENT", "parking_session_id"): "The session this read opened (one read per session, UNIQUE). Exit reads are stored without a session.",
    ("OPERATING_HOURS", "open_minute"): "Opening time as minutes after midnight (0 to 1440). A 24-hour day is 0 to 1440.",
    ("OPERATING_HOURS", "close_minute"): "Closing time as minutes after midnight (0 to 1440).",
    ("TARIFF_RULE", "from_minute"): "Start of the duration band in minutes. A stay belongs to the band when from_minute < duration <= to_minute (an exact 60-minute stay is in the first band).",
    ("TARIFF_RULE", "to_minute"): "End of the duration band in minutes (at most 1440, one 24-hour block).",
    ("PEAK_PERIOD", "weekday"): "Day of the week, 1 = Monday to 7 = Sunday.",
    ("OPERATING_HOURS", "weekday"): "Day of the week, 1 = Monday to 7 = Sunday (part of the primary key).",
    ("HOLIDAY", "price_factor"): "Multiplier applied to the block price on this public holiday (1 or more).",
    ("MONTHLY_PERMIT", "permit_status"): "Stored status. Expired is derived from end_date, not stored.",
    ("PERMIT_VEHICLE", "removed_date"): "NULL = the vehicle is currently on the permit.",
    ("BLACKLIST", "lifted_at"): "NULL = entry still active (FR-44).",
    ("EXCHANGE_RATE", "rate"): "Units of the 'to' currency for one unit of the 'from' currency on rate_date.",
    ("TAX", "tax_rate"): "Tax percentage, 0 to 100.",
    ("PEAK_PERIOD", "surcharge_pct"): "Surcharge in percent added to the block price for the minutes inside the peak period (BR-13).",
    ("SPACE_TYPE", "price_multiplier"): "Multiplier applied to the price for this type of space (BR-01 step 3).",
    ("VEHICLE_TYPE_RATE", "multiplier"): "Multiplier applied to the price for this vehicle type on this tariff (BR-01 step 3).",
    ("TARIFF", "daily_max"): "Maximum price of one 24-hour block (BR-01 step 6), in the lot's currency.",
    ("TARIFF_RULE", "price"): "Price for a stay whose duration falls in the band, in the lot's currency.",
    ("CORPORATE_ALLOCATION", "space_quota"): "Number of monthly permits the company may hold in the lot (BR-12).",
    ("CORPORATE_ALLOCATION", "overflow_allowed"): "Y if the company may exceed its quota (BR-12).",
    ("CORPORATE_ALLOCATION", "monthly_fee"): "Fee billed each month as an invoice line (BR-12).",
    ("SUBSCRIPTION_PLAN", "max_permits"): "Maximum active permits of the plan; after that customers join the waitlist (R12).",
    ("SUBSCRIPTION_PLAN", "max_vehicles"): "Vehicles one permit may cover, 1 to 3 (R13).",
    ("COUPON", "max_uses"): "How many payments may use the coupon (R14).",
    ("COUPON", "expiry_date"): "Last day the coupon can be used (R14).",
    ("PLATE_RECOGNITION_EVENT", "confidence"): "Camera confidence in the read, in percent.",
    ("EV_CHARGER", "price_per_kwh"): "Price of one kWh at this charger, in the lot's currency.",
    ("DISCOUNT", "discount_percent"): "Percentage discount; NULL when the discount is a fixed amount (never both, BR-11).",
    ("DISCOUNT", "discount_amount"): "Fixed discount amount; NULL when the discount is a percentage (never both, BR-11).",
    ("CASH_DRAWER_SESSION", "opening_balance"): "Cash placed in the drawer when the session opened.",
    ("CASH_DRAWER_SESSION", "counted_balance"): "Cash counted at closing; NULL while the drawer is open. Compared with the expected balance (derived).",
    ("PARKING_LOT", "lot_status"): "Operating status of the lot. One of: ACTIVE, CLOSED, MAINTENANCE.",
    ("RESERVATION", "cancel_penalty"): "Penalty kept when the reservation is cancelled before its start; NULL if not cancelled.",
    ("SPECIAL_EVENT", "organizer"): "Who organizes the event.",
    ("EVENT_ALLOCATION", "flat_rate"): "Flat fee charged once per stay that overlaps the event (BR-14).",
    ("CUSTOMER", "national_id"): "National ID number: 14 digits for an Egyptian customer, 10 digits for a Saudi customer (sample values are fictitious). Optional, so foreigners can register.",
    ("VEHICLE", "plate_number"): "Licence plate text; unique within the registration country.",
    ("TICKET", "ticket_status"): "ACTIVE or VOID. A lost ticket is derived from a LOST_TICKET_REPORT, not stored.",
    ("USER_ACCOUNT", "password_hash"): "Hash of the password; the password itself is never stored.",
}
ACRONYM = {"id": "ID", "kwh": "kWh", "kw": "kW", "ip": "IP", "url": "URL", "pct": "percent", "no": "number", "gw": "gateway"}


def human(col):
    ws = col.split("_")
    out = []
    for w in ws:
        out.append(ACRONYM.get(w, w))
    s = " ".join(out)
    return s[0].upper() + s[1:]


def parse_in(check, col):
    m = re.search(rf"\b{col}\s+IN\s*\(([^)]*)\)", check, re.I)
    return [x.strip().strip("'") for x in m.group(1).split(",")] if m else None


def col_checks(e, col):
    return [c for c in e["checks"] if re.search(rf"\b{col}\b", c) and "CASE WHEN" not in c]


def describe(e, a):
    k = (e["name"], a["name"])
    if k in SPECIAL:
        return SPECIAL[k]
    n = a["name"]
    pk = a["pk"]
    if a["fk"]:
        tgt = a["fk"]
        if n == "head_office_id":
            return "Head office of this operating company (recursive link); NULL for the head office itself."
        if n == "supervisor_id":
            return "The employee's supervisor (recursive link); NULL for top managers."
        if n == "replaces_credential_id":
            return "The lost credential this one replaces; NULL for an original credential."
        if n == "reconciled_by_id":
            return "Employee who reconciled the drawer; NULL until reconciled."
        if n == "cashier_id":
            return "Cashier who ran the drawer."
        base = f"{human(n.replace('_id', ''))}: refers to {tgt}"
        if pk:
            return base + " (part of the primary key)."
        return base + ("." if a["not_null"] else "; optional.")
    if pk and len([x for x in e["attributes"] if x["pk"]]) == 1:
        return "Primary key, a system-generated number (identity column)."
    if pk:
        return human(n) + " (part of the primary key)."
    ins = None
    for c in e["checks"]:
        ins = ins or parse_in(c, n)
    h = human(n)
    if ins:
        return f"{h}. One of: {', '.join(ins)}."
    if a["type"].startswith("CHAR(1)"):
        return f"{h} (Y or N)."
    if n.endswith("_date"):
        return f"{h} (date)."
    if n.endswith(("_time", "_at")):
        return f"{h} (date and time)."
    if n.endswith("_minute"):
        return f"{h}, minutes after midnight (0 to 1440)."
    if "amount" in n or n.endswith(("_fee", "_price", "_cost", "_fine")) or n in ("price", "cost"):
        return f"{h} (money, in the lot's currency)."
    return h + "."


def source(e, a):
    k = (e["name"], a["name"])
    if k in SNAP:
        return "snapshot"
    if k in CACHE:
        return "cache"
    if a["pk"] and a["fk"]:
        return "key, FK"
    if a["pk"]:
        return "key"
    if a["fk"]:
        return "FK"
    return "input"


def dtype(a):
    return a["type"]


def constraint_text(e, a):
    parts = []
    if a["pk"]:
        parts.append("PK")
    if a["unique"] and not a["pk"]:
        parts.append("UNIQUE")
    for c in e["unique"]:
        if a["name"] in c and len(c) > 1:
            parts.append("UNIQUE with " + ", ".join(x for x in c if x != a["name"]))
    if a["fk"]:
        parts.append(f"FK -> {a['fk']}" + (" ON DELETE CASCADE" if a["on_delete"] == "CASCADE" else ""))
    for c in col_checks(e, a["name"]):
        parts.append("CHECK " + c)
    return "; ".join(parts) if parts else ""


