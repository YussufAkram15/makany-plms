"""PLMS logical model (R2). Single source for model.json, attributes.csv, the draw.io ERD and the A3 PDF.

Attribute line format:  name | ORACLE_TYPE | flags | trace
flags: PK, NN (NOT NULL), UQ (single-column UNIQUE), FK>TABLE (foreign key), D=default
Entity-level: uq = composite UNIQUE groups, ck = CHECK constraints (Oracle syntax),
              arc = exclusive-arc / at-least-one groups, notes.
Mandatory child side (parent must have >=1 child) is listed in MANDATORY_CHILD below.
"""
import json, csv, sys, os

E = []  # entities in order


def ent(name, group, attrs, uq=(), ck=(), arc=(), notes="", trace=""):
    rows = []
    for line in attrs.strip().splitlines():
        parts = [p.strip() for p in line.split("|")]
        while len(parts) < 4:
            parts.append("")
        nm, typ, flags, tr = parts
        fl = flags.split()
        fk = next((f[3:] for f in fl if f.startswith("FK>")), None)
        rows.append(dict(name=nm, type=typ, pk="PK" in fl, fk=fk,
                         not_null=("NN" in fl) or ("PK" in fl), unique="UQ" in fl,
                         default=next((f[2:] for f in fl if f.startswith("D=")), None),
                         on_delete=(next((f[3:].replace("_", " ") for f in fl if f.startswith("OD=")), "NO ACTION") if fk else None),
                         trace=tr))
    E.append(dict(name=name, group=group, attributes=rows, unique=[list(u) for u in uq],
                  checks=list(ck), arcs=[dict(kind=a[0], columns=list(a[1])) for a in arc],
                  notes=notes, trace=trace))


ID = "NUMBER(10)"
MONEY = "NUMBER(10,2)"
YN = "CHAR(1)"

# ---------------- A. Company and geography ----------------
G = "A. Company and geography"
ent("PARKING_OPERATOR", G, """
parking_operator_id|ID|PK|FR-01
operator_name|VARCHAR2(100)|NN UQ|FR-01
tax_reg_no|VARCHAR2(30)|UQ|FR-01
country_id|ID|NN FK>COUNTRY|FR-01
head_office_id|ID|FK>PARKING_OPERATOR|FR-01
email|VARCHAR2(100)||FR-01
""", ck=["head_office_id <> parking_operator_id"], trace="FR-01",
    notes="Recursive 1:N. Head office (Egypt) has head_office_id NULL; each country company points to it. Phones are multivalued: OPERATOR_PHONE.")
ent("OPERATOR_PHONE", G, """
parking_operator_id|ID|PK OD=CASCADE FK>PARKING_OPERATOR|FR-01
phone_number|VARCHAR2(20)|PK|FR-01
""", trace="FR-01", notes="Multivalued attribute PARKING_OPERATOR.phone (mapping step for multivalued attributes): PK = owner key + value.")
ent("CURRENCY", G, """
currency_id|ID|PK|FR-02
currency_code|CHAR(3)|NN UQ|FR-02
currency_name|VARCHAR2(40)|NN|FR-02
symbol|VARCHAR2(5)||FR-02
""", trace="FR-02, FR-03")
ent("COUNTRY", G, """
country_id|ID|PK|FR-02
country_name|VARCHAR2(60)|NN UQ|FR-02
iso_code|CHAR(2)|NN UQ|FR-02
currency_id|ID|NN FK>CURRENCY|FR-02
""", trace="FR-02")
ent("EXCHANGE_RATE", G, """
exchange_rate_id|ID|PK|FR-03
from_currency_id|ID|NN FK>CURRENCY|FR-03
to_currency_id|ID|NN FK>CURRENCY|FR-03
rate_date|DATE|NN|FR-03
rate|NUMBER(18,6)|NN|FR-03
""", uq=[("from_currency_id", "to_currency_id", "rate_date")],
    ck=["from_currency_id <> to_currency_id", "rate > 0"], trace="FR-03, A-2")
ent("CITY", G, """
city_id|ID|PK|FR-02
country_id|ID|NN FK>COUNTRY|FR-02
city_name|VARCHAR2(60)|NN|FR-02
timezone_name|VARCHAR2(40)|NN|FR-02, NFR-06
""", uq=[("country_id", "city_name")], trace="FR-02, NFR-06")
ent("DISTRICT", G, """
district_id|ID|PK|FR-02
city_id|ID|NN FK>CITY|FR-02
district_name|VARCHAR2(60)|NN|FR-02
demand_level|VARCHAR2(10)|NN|FR-05
""", uq=[("city_id", "district_name")], ck=["demand_level IN ('LOW','MEDIUM','HIGH')"], trace="FR-02, FR-05")
ent("TAX", G, """
tax_id|ID|PK|FR-04
country_id|ID|NN FK>COUNTRY|FR-04
tax_name|VARCHAR2(40)|NN|FR-04
tax_rate|NUMBER(5,2)|NN|FR-04
valid_from|DATE|NN|FR-04
valid_to|DATE||FR-04
""", uq=[("country_id", "tax_name", "valid_from")],
    ck=["tax_rate BETWEEN 0 AND 100", "valid_to IS NULL OR valid_to > valid_from"], trace="FR-04, FR-54")

# ---------------- B. Facility ----------------
G = "B. Facility"
ent("PARKING_LOT", G, """
parking_lot_id|ID|PK|FR-06
parking_operator_id|ID|NN FK>PARKING_OPERATOR|FR-06
district_id|ID|NN FK>DISTRICT|FR-06
lot_name|VARCHAR2(80)|NN|FR-06
address|VARCHAR2(200)|NN|FR-06
lot_status|VARCHAR2(12)|NN D='ACTIVE'|FR-06
""", uq=[("district_id", "lot_name")], ck=["lot_status IN ('ACTIVE','CLOSED','MAINTENANCE')"],
    trace="FR-06, FR-14", notes="Capacity is not stored (FR-14): COUNT of spaces in a view.")
ent("OPERATING_HOURS", G, """
parking_lot_id|ID|PK OD=CASCADE FK>PARKING_LOT|FR-07
weekday|NUMBER(1)|PK|FR-07
open_minute|NUMBER(4)|NN|FR-07
close_minute|NUMBER(4)|NN|FR-07
""",
    ck=["weekday BETWEEN 1 AND 7", "open_minute BETWEEN 0 AND 1440", "close_minute BETWEEN 0 AND 1440",
        "close_minute > open_minute"],
    trace="FR-07", notes="Times of day are minutes after midnight (SRS modeling rule). Open 24 hours = open_minute 0, close_minute 1440; a closed day has no row. No is_24h flag: it would be derivable from the minutes (3NF).")
ent("PARKING_LEVEL", G, """
parking_level_id|ID|PK|FR-08
parking_lot_id|ID|NN FK>PARKING_LOT|FR-08
level_number|NUMBER(3)|NN|FR-08
level_name|VARCHAR2(30)||FR-08
""", uq=[("parking_lot_id", "level_number")], trace="FR-08", notes="Negative level_number = basement.")
ent("PARKING_ZONE", G, """
parking_zone_id|ID|PK|FR-08
parking_level_id|ID|NN FK>PARKING_LEVEL|FR-08
zone_code|VARCHAR2(10)|NN|FR-08
zone_name|VARCHAR2(40)||FR-08
""", uq=[("parking_level_id", "zone_code")], trace="FR-08, FR-35")
ent("SPACE_TYPE", G, """
space_type_id|ID|PK|FR-09
type_name|VARCHAR2(20)|NN UQ|FR-09
price_multiplier|NUMBER(4,2)|NN|FR-09, BR-01
""", ck=["price_multiplier > 0"], trace="FR-09, FR-36")
ent("PARKING_SPACE", G, """
parking_space_id|ID|PK|FR-08
parking_zone_id|ID|NN FK>PARKING_ZONE|FR-08
space_type_id|ID|NN FK>SPACE_TYPE|FR-09
space_number|VARCHAR2(10)|NN|FR-08
space_status|VARCHAR2(15)|NN D='AVAILABLE'|FR-11, BR-05
""", uq=[("parking_zone_id", "space_number")],
    ck=["space_status IN ('AVAILABLE','OCCUPIED','RESERVED','BLOCKED','OUT_OF_SERVICE')"],
    trace="FR-08, FR-11", notes="space_status is one of the cached values (BR-05), kept in step with SPACE_OCCUPANCY_LOG by a trigger.")
ent("GATE", G, """
gate_id|ID|PK|FR-10
parking_lot_id|ID|NN FK>PARKING_LOT|FR-10
gate_name|VARCHAR2(30)|NN|FR-10
gate_direction|VARCHAR2(5)|NN|FR-10
""", uq=[("parking_lot_id", "gate_name")], ck=["gate_direction IN ('ENTRY','EXIT','BOTH')"], trace="FR-10")
ent("SPACE_BLOCK", G, """
space_block_id|ID|PK|FR-13
parking_space_id|ID|NN FK>PARKING_SPACE|FR-13
block_reason|VARCHAR2(12)|NN|FR-13
start_time|TIMESTAMP|NN|FR-13
end_time|TIMESTAMP|NN|FR-13
notes|VARCHAR2(200)||FR-13
""", ck=["block_reason IN ('MAINTENANCE','EVENT','VIP')", "end_time > start_time"], trace="FR-13, 5.2")
ent("AMENITY", G, """
amenity_id|ID|PK|FR-15
amenity_name|VARCHAR2(40)|NN UQ|FR-15
description|VARCHAR2(200)||FR-15
""", trace="FR-15")
ent("LOT_AMENITY", G, """
parking_lot_id|ID|PK FK>PARKING_LOT|FR-15
amenity_id|ID|PK FK>AMENITY|FR-15
""", trace="FR-15",
    notes="M:N relationship OFFERS (PARKING_LOT, AMENITY). Mapping step M:N: PK = both foreign keys.")

# ---------------- C. Devices and maintenance ----------------
G = "C. Devices and maintenance"
ent("DEVICE", G, """
device_id|ID|PK|FR-16
parking_lot_id|ID|NN FK>PARKING_LOT|FR-16
device_kind|VARCHAR2(12)|NN|FR-16
serial_number|VARCHAR2(40)|NN UQ|FR-16
manufacturer|VARCHAR2(40)||FR-16
install_date|DATE|NN|FR-16
device_status|VARCHAR2(10)|NN D='ACTIVE'|FR-16
""", ck=["device_kind IN ('CAMERA','KIOSK','EV_CHARGER','SENSOR','OTHER')",
         "device_status IN ('ACTIVE','FAULTY','RETIRED')"], trace="FR-16, FR-20",
    notes="Supertype. Disjoint, partial specialization (EER, Elmasri ch. 4; mapped with option 8A). device_kind is the defining attribute: a trigger on CAMERA, PAYMENT_KIOSK, EV_CHARGER and SENSOR rejects a row whose DEVICE.device_kind does not match, so a device can sit in at most one subclass table. 'OTHER' devices have no subclass row. parking_lot_id is a cached copy of the space's or gate's lot for subclass devices (trigger-checked). Last service date derived (FR-20).")
ent("CAMERA", G, """
device_id|ID|PK OD=CASCADE FK>DEVICE|FR-16
gate_id|ID|FK>GATE|FR-17
camera_purpose|VARCHAR2(5)|NN|FR-16
""", ck=["camera_purpose IN ('ANPR','CCTV')"], trace="FR-16, FR-17",
    notes="Subtype; shares DEVICE key. gate_id NULL for CCTV cameras not at a gate.")
ent("PAYMENT_KIOSK", G, """
device_id|ID|PK OD=CASCADE FK>DEVICE|FR-16
accepts_cash|CHAR(1)|NN|FR-58
accepts_card|CHAR(1)|NN|FR-16
""", ck=["accepts_cash IN ('Y','N')", "accepts_card IN ('Y','N')"], trace="FR-16, FR-58")
ent("EV_CHARGER", G, """
device_id|ID|PK OD=CASCADE FK>DEVICE|FR-16
parking_space_id|ID|NN UQ FK>PARKING_SPACE|FR-16, FR-21
connector_type|VARCHAR2(10)|NN|FR-21
max_power_kw|NUMBER(5,1)|NN|FR-21
price_per_kwh|NUMBER(6,3)|NN|FR-21
""", ck=["connector_type IN ('TYPE2','CCS','CHADEMO')", "max_power_kw > 0", "price_per_kwh >= 0"],
    trace="FR-16, FR-21", notes="1:1 with the EV bay it serves (UNIQUE parking_space_id).")
ent("SENSOR", G, """
device_id|ID|PK OD=CASCADE FK>DEVICE|FR-16
parking_space_id|ID|NN UQ FK>PARKING_SPACE|FR-12
sensor_tech|VARCHAR2(12)|NN|FR-16
""", ck=["sensor_tech IN ('ULTRASONIC','MAGNETIC','INFRARED')"], trace="FR-12, FR-16")
ent("CHARGING_SESSION", G, """
charging_session_id|ID|PK|FR-21
parking_session_id|ID|NN FK>PARKING_SESSION|FR-21, BR-02
device_id|ID|NN FK>EV_CHARGER|FR-21
start_time|TIMESTAMP|NN|FR-21
end_time|TIMESTAMP||FR-21
energy_kwh|NUMBER(7,2)||FR-21
charging_cost|NUMBER(10,2)||FR-21, BR-04
""", ck=["end_time IS NULL OR end_time > start_time", "energy_kwh >= 0", "charging_cost >= 0"],
    trace="FR-21, BR-02, BR-04", notes="charging_cost is a historical snapshot (BR-04), not derived from today's price_per_kwh.")
ent("PLATE_RECOGNITION_EVENT", G, """
plate_recognition_event_id|ID|PK|FR-17
device_id|ID|NN FK>CAMERA|FR-17
parking_session_id|ID|UQ FK>PARKING_SESSION|FR-17
event_time|TIMESTAMP|NN|FR-17
plate_read|VARCHAR2(15)|NN|FR-17
direction|VARCHAR2(3)|NN|FR-17
confidence|NUMBER(5,2)||FR-17
""", ck=["direction IN ('IN','OUT')", "confidence BETWEEN 0 AND 100"], trace="FR-17",
    notes="plate_read is the raw camera text, not an FK: unknown or misread plates must still be logged.")
ent("GATE_OVERRIDE", G, """
gate_override_id|ID|PK|FR-22
gate_id|ID|NN FK>GATE|FR-22
employee_id|ID|NN FK>EMPLOYEE|FR-22
parking_session_id|ID|FK>PARKING_SESSION|FR-22
override_time|TIMESTAMP|NN|FR-22
override_type|VARCHAR2(12)|NN|FR-22
reason|VARCHAR2(200)|NN|FR-22
""", ck=["override_type IN ('MANUAL_OPEN','FREE_EXIT','EMERGENCY')"], trace="FR-22, BO-4")
ent("MAINTENANCE_TASK", G, """
maintenance_task_id|ID|PK|FR-18
device_id|ID|FK>DEVICE|FR-18
parking_space_id|ID|FK>PARKING_SPACE|FR-18
description|VARCHAR2(200)|NN|FR-18
priority|VARCHAR2(6)|NN|FR-18
reported_at|TIMESTAMP|NN|FR-18
task_status|VARCHAR2(11)|NN D='OPEN'|FR-18, 5.2
""", ck=["((CASE WHEN device_id IS NOT NULL THEN 1 ELSE 0 END) + (CASE WHEN parking_space_id IS NOT NULL THEN 1 ELSE 0 END)) = 1",
         "priority IN ('LOW','MEDIUM','HIGH')", "task_status IN ('OPEN','IN_PROGRESS','DONE')"],
    arc=[("exactly_one", ("device_id", "parking_space_id"))], trace="FR-18")
ent("MAINTENANCE_LOG", G, """
maintenance_log_id|ID|PK|FR-19
maintenance_task_id|ID|NN FK>MAINTENANCE_TASK|FR-19
employee_id|ID|NN FK>EMPLOYEE|FR-19
visit_time|TIMESTAMP|NN|FR-19, FR-20
work_done|VARCHAR2(300)|NN|FR-19
cost|NUMBER(10,2)||FR-19
""", ck=["cost >= 0"], trace="FR-19, FR-20")

# ---------------- D. People ----------------
G = "D. People"
ent("CUSTOMER", G, """
customer_id|ID|PK|FR-23
first_name|VARCHAR2(40)|NN|FR-23
last_name|VARCHAR2(40)|NN|FR-23
national_id|VARCHAR2(14)|UQ|FR-23
email|VARCHAR2(100)|UQ|FR-23
registered_at|DATE|NN D=SYSDATE|FR-23
""", trace="FR-23", notes="national_id optional so foreigners can register (Oracle UNIQUE allows many NULLs).")
ent("CUSTOMER_PHONE", G, """
customer_id|ID|PK OD=CASCADE FK>CUSTOMER|FR-23
phone_number|VARCHAR2(20)|PK|FR-23
""", trace="FR-23", notes="Multivalued attribute CUSTOMER.phone: a customer has one or more numbers. PK = owner key + value.")
ent("CORPORATE_ACCOUNT", G, """
corporate_account_id|ID|PK|FR-30
country_id|ID|NN FK>COUNTRY|FR-30
company_name|VARCHAR2(100)|NN|FR-30
tax_reg_no|VARCHAR2(30)|UQ|FR-30
contact_name|VARCHAR2(80)||FR-30
contact_phone|VARCHAR2(20)||FR-30
""", uq=[("country_id", "company_name")], trace="FR-30")
ent("CORPORATE_ALLOCATION", G, """
corporate_allocation_id|ID|PK|FR-30
corporate_account_id|ID|NN FK>CORPORATE_ACCOUNT|FR-30
parking_lot_id|ID|NN FK>PARKING_LOT|FR-30
space_quota|NUMBER(4)|NN|FR-30, BR-12
monthly_fee|NUMBER(10,2)|NN|FR-30
overflow_allowed|CHAR(1)|NN D='N'|FR-30, BR-12
start_date|DATE|NN|FR-30
end_date|DATE||FR-30
""", uq=[("corporate_account_id", "parking_lot_id", "start_date")],
    ck=["space_quota > 0", "monthly_fee >= 0", "overflow_allowed IN ('Y','N')", "end_date IS NULL OR end_date > start_date"],
    trace="FR-30, BR-12", notes="Resolves CORPORATE_ACCOUNT M:N PARKING_LOT. space_quota counts monthly permits: quota use = COUNT of the account's active permits whose plan is in this lot (derived, BR-12). monthly_fee is billed each month by an INVOICE_LINE. Periods for one account and lot may not overlap (trigger).")
ent("EMPLOYEE", G, """
employee_id|ID|PK|FR-24
first_name|VARCHAR2(40)|NN|FR-24
last_name|VARCHAR2(40)|NN|FR-24
national_id|VARCHAR2(14)|UQ|FR-24
job_role|VARCHAR2(12)|NN|FR-24, 8
phone|VARCHAR2(20)||FR-24
email|VARCHAR2(100)|UQ|FR-24
hire_date|DATE|NN|FR-24
supervisor_id|ID|FK>EMPLOYEE|FR-24
parking_lot_id|ID|FK>PARKING_LOT|FR-24
""", ck=["supervisor_id <> employee_id",
         "job_role IN ('MANAGER','CASHIER','ATTENDANT','VALET','ENFORCEMENT','TECHNICIAN','FINANCE','ADMIN','ANALYST')"],
    trace="FR-24", notes="Recursive 1:N (supervisor). parking_lot_id NULL = head-office staff.")
ent("SHIFT", G, """
shift_id|ID|PK|FR-25
shift_name|VARCHAR2(20)|NN UQ|FR-25
start_minute|NUMBER(4)|NN|FR-25
end_minute|NUMBER(4)|NN|FR-25
""", ck=["start_minute BETWEEN 0 AND 1440", "end_minute BETWEEN 0 AND 1440", "start_minute <> end_minute"],
    trace="FR-25", notes="end_minute < start_minute means the shift runs past midnight (night shift).")
ent("EMPLOYEE_SHIFT", G, """
employee_shift_id|ID|PK|FR-25
employee_id|ID|NN FK>EMPLOYEE|FR-25
shift_id|ID|NN FK>SHIFT|FR-25
shift_date|DATE|NN|FR-25
""", uq=[("employee_id", "shift_id", "shift_date")], trace="FR-25",
    notes="Resolves EMPLOYEE M:N SHIFT, by date.")
ent("BLACKLIST", G, """
blacklist_id|ID|PK|FR-27
vehicle_id|ID|FK>VEHICLE|FR-27, BR-10
customer_id|ID|FK>CUSTOMER|FR-27, BR-10
employee_id|ID|NN FK>EMPLOYEE|FR-27
reason|VARCHAR2(200)|NN|FR-27
added_at|TIMESTAMP|NN|FR-27
lifted_at|TIMESTAMP||FR-27, FR-44
""", ck=["vehicle_id IS NOT NULL OR customer_id IS NOT NULL", "lifted_at IS NULL OR lifted_at > added_at"],
    arc=[("at_least_one", ("vehicle_id", "customer_id"))], trace="FR-27, FR-44, BR-10",
    notes="An entry is active while lifted_at IS NULL (used by FR-44 entry refusal).")
ent("USER_ACCOUNT", G, """
user_account_id|ID|PK|FR-26
username|VARCHAR2(50)|NN UQ|FR-26
password_hash|VARCHAR2(128)|NN|NFR-04
employee_id|ID|UQ FK>EMPLOYEE|FR-26
customer_id|ID|UQ FK>CUSTOMER|FR-26
account_status|VARCHAR2(8)|NN D='ACTIVE'|FR-26
created_at|TIMESTAMP|NN|FR-26
last_login_at|TIMESTAMP||FR-26
""", ck=["((CASE WHEN employee_id IS NOT NULL THEN 1 ELSE 0 END) + (CASE WHEN customer_id IS NOT NULL THEN 1 ELSE 0 END)) = 1",
         "account_status IN ('ACTIVE','LOCKED','DISABLED')"],
    arc=[("exactly_one", ("employee_id", "customer_id"))], trace="FR-26, NFR-04, 8",
    notes="1:1 optional to EMPLOYEE and to CUSTOMER (UNIQUE FKs) with an exclusive arc.")

# ---------------- E. Vehicles ----------------
G = "E. Vehicles"
ent("VEHICLE_TYPE", G, """
vehicle_type_id|ID|PK|FR-31
type_name|VARCHAR2(20)|NN UQ|FR-31
""", trace="FR-31")
ent("VEHICLE_MODEL", G, """
vehicle_model_id|ID|PK|FR-31
vehicle_type_id|ID|NN FK>VEHICLE_TYPE|FR-31
make|VARCHAR2(30)|NN|FR-31
model_name|VARCHAR2(40)|NN|FR-31
length_cm|NUMBER(4)||FR-31
width_cm|NUMBER(4)||FR-31
height_cm|NUMBER(4)||FR-31
""", uq=[("make", "model_name")], ck=["length_cm > 0", "width_cm > 0", "height_cm > 0"], trace="FR-31")
ent("VEHICLE", G, """
vehicle_id|ID|PK|FR-32
vehicle_model_id|ID|NN FK>VEHICLE_MODEL|FR-32
country_id|ID|NN FK>COUNTRY|FR-32
plate_number|VARCHAR2(15)|NN|FR-32
color|VARCHAR2(20)||FR-32
""", uq=[("country_id", "plate_number")], trace="FR-32",
    notes="No vehicle_type_id: the type comes through the model (removing it avoids a transitive dependency).")
ent("CUSTOMER_VEHICLE", G, """
customer_vehicle_id|ID|PK|FR-33
customer_id|ID|NN FK>CUSTOMER|FR-33
vehicle_id|ID|NN FK>VEHICLE|FR-33
start_date|DATE|NN|FR-33
end_date|DATE||FR-33
""", uq=[("customer_id", "vehicle_id", "start_date")], ck=["end_date IS NULL OR end_date >= start_date"],
    trace="FR-33", notes="Resolves CUSTOMER M:N VEHICLE with ownership history.")

# ---------------- F. Sessions and tickets ----------------
G = "F. Sessions and tickets"
ent("PARKING_SESSION", G, """
parking_session_id|ID|PK|FR-40
vehicle_id|ID|NN FK>VEHICLE|FR-40
parking_space_id|ID|NN FK>PARKING_SPACE|FR-40
tariff_id|ID|NN FK>TARIFF|FR-40, BR-14
reservation_id|ID|UQ FK>RESERVATION|FR-48
monthly_permit_id|ID|FK>MONTHLY_PERMIT|FR-41, BR-09
entry_time|TIMESTAMP|NN|FR-40
exit_time|TIMESTAMP||FR-45
""", ck=["exit_time IS NULL OR exit_time > entry_time", "NOT (reservation_id IS NOT NULL AND monthly_permit_id IS NOT NULL)"],
    arc=[("at_most_one", ("reservation_id", "monthly_permit_id"))], trace="FR-40, FR-41, FR-45, FR-48, BR-14, BR-15",
    notes="tariff_id is a deliberate snapshot (BR-04/BR-14). Open/Closed is derived: exit_time IS NULL = Open.")
ent("TICKET", G, """
ticket_id|ID|PK|FR-41
parking_session_id|ID|NN UQ FK>PARKING_SESSION|FR-41
ticket_number|VARCHAR2(20)|NN UQ|FR-41
ticket_status|VARCHAR2(6)|NN D='ACTIVE'|FR-41
""", ck=["ticket_status IN ('ACTIVE','VOID')"], trace="FR-41, 5.2",
    notes="1:1 optional with PARKING_SESSION (permit/ANPR entries have no ticket). Lost is derived: a LOST_TICKET_REPORT row exists.")
ent("LOST_TICKET_REPORT", G, """
lost_ticket_report_id|ID|PK|FR-43
ticket_id|ID|NN UQ FK>TICKET|FR-43
employee_id|ID|NN FK>EMPLOYEE|FR-43
reported_at|TIMESTAMP|NN|FR-43
penalty_amount|NUMBER(10,2)|NN|FR-43, BR-02
verification_note|VARCHAR2(200)||FR-43
""", ck=["penalty_amount >= 0"], trace="FR-43, BR-02")
ent("VALET_REQUEST", G, """
valet_request_id|ID|PK|FR-42
parking_session_id|ID|NN UQ FK>PARKING_SESSION|FR-42
employee_id|ID|NN FK>EMPLOYEE|FR-42
key_tag_no|VARCHAR2(10)|NN|FR-42
requested_at|TIMESTAMP|NN|FR-42
returned_at|TIMESTAMP||FR-42
valet_fee|NUMBER(10,2)|NN|FR-42, BR-02
""", ck=["valet_fee >= 0", "returned_at IS NULL OR returned_at > requested_at"], trace="FR-42, BR-02")
ent("SPACE_OCCUPANCY_LOG", G, """
space_occupancy_log_id|ID|PK|FR-12
parking_space_id|ID|NN FK>PARKING_SPACE|FR-12
device_id|ID|FK>SENSOR|FR-12
changed_at|TIMESTAMP|NN|FR-12
new_status|VARCHAR2(15)|NN|FR-11, FR-12
""", ck=["new_status IN ('AVAILABLE','OCCUPIED','RESERVED','BLOCKED','OUT_OF_SERVICE')"],
    trace="FR-11, FR-12, FR-66", notes="device_id = the SENSOR that reported the change; NULL = manual change by staff. parking_space_id is the space at the time of the event (a snapshot: a sensor can be moved to another space later), so device_id does not determine parking_space_id over time; a trigger checks that it equals the sensor's space when the row is inserted. Previous status derived with LAG() (BR-05). Absorbs SENSOR_READING.")

# ---------------- G. Pricing ----------------
G = "G. Pricing"
ent("TARIFF", G, """
tariff_id|ID|PK|FR-35
parking_zone_id|ID|NN FK>PARKING_ZONE|FR-35, BR-08
tariff_name|VARCHAR2(40)|NN|FR-35
valid_from|DATE|NN|FR-35
valid_to|DATE||FR-35
daily_max|NUMBER(10,2)|NN|FR-35, BR-01
""", uq=[("parking_zone_id", "valid_from")],
    ck=["valid_to IS NULL OR valid_to > valid_from", "daily_max > 0"],
    trace="FR-35, BR-01, BR-08", notes="No currency_id: currency comes from zone > ... > country (SRS drops it). No overlapping validity per zone (BR-08) enforced by trigger.")
ent("TARIFF_RULE", G, """
tariff_id|ID|PK OD=CASCADE FK>TARIFF|FR-36
from_minute|NUMBER(4)|PK|FR-36
to_minute|NUMBER(4)|NN|FR-36
price|NUMBER(10,2)|NN|FR-36, BR-01
""",
    ck=["from_minute >= 0", "to_minute <= 1440", "to_minute > from_minute", "price >= 0"], trace="FR-36, BR-01",
    notes="Duration band inside one 24-hour block, e.g. 0-60 min = 20.00, 60-180 min = 50.00.")
ent("VEHICLE_TYPE_RATE", G, """
tariff_id|ID|PK FK>TARIFF|FR-36
vehicle_type_id|ID|PK FK>VEHICLE_TYPE|FR-36
multiplier|NUMBER(4,2)|NN|FR-36, BR-01
""", ck=["multiplier > 0"], trace="FR-36, BR-01",
    notes="Resolves TARIFF M:N VEHICLE_TYPE: each tariff can price an SUV differently.")
ent("PEAK_PERIOD", G, """
peak_period_id|ID|PK|FR-37
tariff_id|ID|NN FK>TARIFF|FR-37
weekday|NUMBER(1)|NN|FR-37
start_minute|NUMBER(4)|NN|FR-37
end_minute|NUMBER(4)|NN|FR-37
surcharge_pct|NUMBER(5,2)|NN|FR-37, BR-01, BR-13
""", ck=["weekday BETWEEN 1 AND 7", "start_minute BETWEEN 0 AND 1440", "end_minute BETWEEN 0 AND 1440",
         "end_minute > start_minute", "surcharge_pct >= 0"], trace="FR-37, BR-13")
ent("HOLIDAY", G, """
country_id|ID|PK OD=CASCADE FK>COUNTRY|FR-37
holiday_date|DATE|PK|FR-37
holiday_name|VARCHAR2(60)|NN|FR-37
price_factor|NUMBER(4,2)|NN D=1|FR-37, BR-01, BR-13
""", ck=["price_factor >= 1"], trace="FR-37, BR-13")
ent("SPECIAL_EVENT", G, """
special_event_id|ID|PK|FR-37
event_name|VARCHAR2(80)|NN|FR-37
start_time|TIMESTAMP|NN|FR-37, BR-14
end_time|TIMESTAMP|NN|FR-37, BR-14
organizer|VARCHAR2(80)||FR-37
""", ck=["end_time > start_time"], trace="FR-37, BR-14")
ent("EVENT_ALLOCATION", G, """
special_event_id|ID|PK FK>SPECIAL_EVENT|FR-38
parking_lot_id|ID|PK FK>PARKING_LOT|FR-38
allocated_spaces|NUMBER(5)|NN|FR-38
flat_rate|NUMBER(10,2)|NN|FR-38, BR-01
""", ck=["allocated_spaces > 0", "flat_rate >= 0"],
    trace="FR-38, BR-01", notes="Resolves SPECIAL_EVENT M:N PARKING_LOT.")
ent("DISCOUNT", G, """
discount_id|ID|PK|FR-39
discount_name|VARCHAR2(60)|NN UQ|FR-39
discount_percent|NUMBER(5,2)||FR-39, BR-11
discount_amount|NUMBER(10,2)||FR-39, BR-11
valid_from|DATE|NN|FR-39
valid_to|DATE||FR-39
""", ck=["((CASE WHEN discount_percent IS NOT NULL THEN 1 ELSE 0 END) + (CASE WHEN discount_amount IS NOT NULL THEN 1 ELSE 0 END)) = 1",
         "discount_percent > 0 AND discount_percent <= 100", "discount_amount > 0",
         "valid_to IS NULL OR valid_to > valid_from"],
    arc=[("exactly_one", ("discount_percent", "discount_amount"))], trace="FR-39, BR-11")
ent("COUPON", G, """
coupon_id|ID|PK|FR-39
discount_id|ID|NN FK>DISCOUNT|FR-39
coupon_code|VARCHAR2(20)|NN UQ|FR-39
max_uses|NUMBER(5)|NN|FR-39
expiry_date|DATE|NN|FR-39
""", ck=["max_uses > 0"], trace="FR-39, FR-54", notes="Use count derived from PAYMENT.coupon_id (BR-05).")
ent("MERCHANT", G, """
merchant_id|ID|PK|FR-34
parking_lot_id|ID|NN FK>PARKING_LOT|FR-34, BR-07
merchant_name|VARCHAR2(80)|NN|FR-34
contact_phone|VARCHAR2(20)||FR-34
""", uq=[("parking_lot_id", "merchant_name")], trace="FR-34, BR-07")
ent("VALIDATION_VOUCHER", G, """
validation_voucher_id|ID|PK|FR-34
merchant_id|ID|NN FK>MERCHANT|FR-34
parking_session_id|ID|FK>PARKING_SESSION|FR-34, BR-07
voucher_code|VARCHAR2(20)|NN UQ|FR-34
free_minutes|NUMBER(4)|NN|BR-01
issued_at|TIMESTAMP|NN|FR-34
""", ck=["free_minutes > 0"], trace="FR-34, BR-01, BR-07",
    notes="parking_session_id NULL until redeemed. BR-07 (same lot as merchant) is a cross-table rule: trigger.")

# ---------------- H. Reservations and monthly parking ----------------
G = "H. Reservations and monthly parking"
ent("RESERVATION", G, """
reservation_id|ID|PK|FR-46
customer_id|ID|NN FK>CUSTOMER|FR-46
vehicle_id|ID|NN FK>VEHICLE|FR-46, BR-01
parking_space_id|ID|NN FK>PARKING_SPACE|FR-46, BR-06
start_time|TIMESTAMP|NN|FR-46
end_time|TIMESTAMP|NN|FR-46
quoted_price|NUMBER(10,2)|NN|FR-46, BR-04
booked_at|TIMESTAMP|NN|FR-46
cancelled_at|TIMESTAMP||FR-46
cancel_reason|VARCHAR2(200)||FR-46
cancel_penalty|NUMBER(10,2)||FR-46
""", ck=["end_time > start_time", "quoted_price >= 0", "cancel_penalty >= 0",
         "(cancelled_at IS NULL AND cancel_reason IS NULL AND cancel_penalty IS NULL) OR (cancelled_at IS NOT NULL AND cancel_reason IS NOT NULL)"],
    trace="FR-46, FR-47, FR-48, BR-06",
    notes="Absorbs RESERVATION_CANCELLATION. Booked/Cancelled derived from cancelled_at; Used/No-show derived. Overlap (FR-47) enforced by trigger. vehicle_id: the plate is given at booking, so the quoted price can apply the vehicle-type multiplier (BR-01) and the arriving car can be matched to the booking.")
ent("SUBSCRIPTION_PLAN", G, """
subscription_plan_id|ID|PK|FR-49
parking_lot_id|ID|NN FK>PARKING_LOT|FR-49
plan_name|VARCHAR2(60)|NN|FR-49
monthly_price|NUMBER(10,2)|NN|FR-49
max_permits|NUMBER(5)|NN|FR-51
max_vehicles|NUMBER(1)|NN D=1|BR-09
""", uq=[("parking_lot_id", "plan_name")], ck=["monthly_price >= 0", "max_permits > 0", "max_vehicles BETWEEN 1 AND 3"],
    trace="FR-49, FR-51, BR-09", notes="Plan is 'full' when active permits = max_permits (derived) -> WAITLIST.")
ent("MONTHLY_PERMIT", G, """
monthly_permit_id|ID|PK|FR-49
subscription_plan_id|ID|NN FK>SUBSCRIPTION_PLAN|FR-49
customer_id|ID|FK>CUSTOMER|FR-49
corporate_account_id|ID|FK>CORPORATE_ACCOUNT|FR-49, BR-12
start_date|DATE|NN|FR-49
end_date|DATE|NN|FR-49
permit_status|VARCHAR2(9)|NN D='ACTIVE'|FR-49, 5.2
""", ck=["end_date > start_date", "permit_status IN ('ACTIVE','SUSPENDED','CANCELLED')",
         "((CASE WHEN customer_id IS NOT NULL THEN 1 ELSE 0 END) + (CASE WHEN corporate_account_id IS NOT NULL THEN 1 ELSE 0 END)) = 1"],
    arc=[("exactly_one", ("customer_id", "corporate_account_id"))],
    trace="FR-49, FR-30, BR-12, 5.2", notes="Expired is derived from end_date. Held by exactly one customer or one corporate account (FR-49). A corporate permit counts against the CORPORATE_ALLOCATION for the plan's lot (derived by join, BR-12 by trigger).")
ent("PERMIT_VEHICLE", G, """
permit_vehicle_id|ID|PK|FR-50
monthly_permit_id|ID|NN FK>MONTHLY_PERMIT|FR-50
vehicle_id|ID|NN FK>VEHICLE|FR-50
is_primary|CHAR(1)|NN D='N'|FR-50
added_date|DATE|NN|FR-50
removed_date|DATE||FR-50
""", uq=[("monthly_permit_id", "vehicle_id", "added_date")],
    ck=["is_primary IN ('Y','N')", "removed_date IS NULL OR removed_date >= added_date"], trace="FR-50, BR-09",
    notes="Resolves MONTHLY_PERMIT M:N VEHICLE. One primary per permit: function-based unique index.")
ent("ACCESS_CREDENTIAL", G, """
access_credential_id|ID|PK|FR-28
monthly_permit_id|ID|NN FK>MONTHLY_PERMIT|FR-28
replaces_credential_id|ID|UQ FK>ACCESS_CREDENTIAL|FR-29
credential_type|VARCHAR2(4)|NN|FR-28
serial_number|VARCHAR2(40)|NN UQ|FR-28
issued_date|DATE|NN|FR-28
expiry_date|DATE|NN|FR-28
credential_status|VARCHAR2(7)|NN D='ACTIVE'|FR-28
""", ck=["credential_type IN ('RFID','CARD','QR')", "credential_status IN ('ACTIVE','LOST','REVOKED')",
         "expiry_date > issued_date", "replaces_credential_id <> access_credential_id"],
    trace="FR-28, FR-29", notes="Recursive 1:1: a replacement points to the lost credential it replaces (same permit, checked by trigger).")
ent("WAITLIST", G, """
waitlist_id|ID|PK|FR-51
subscription_plan_id|ID|NN FK>SUBSCRIPTION_PLAN|FR-51
customer_id|ID|NN FK>CUSTOMER|FR-51
requested_at|TIMESTAMP|NN|FR-51
waitlist_status|VARCHAR2(9)|NN D='WAITING'|FR-51
""", uq=[("subscription_plan_id", "customer_id", "requested_at")],
    ck=["waitlist_status IN ('WAITING','OFFERED','CONVERTED','CANCELLED')"], trace="FR-51",
    notes="Queue position derived from requested_at. No lot_id (comes through the plan).")

# ---------------- I. Payments and cash ----------------
G = "I. Payments and cash"
ent("PAYMENT", G, """
payment_id|ID|PK|FR-52
parking_session_id|ID|UQ FK>PARKING_SESSION|FR-52, BR-02
reservation_id|ID|FK>RESERVATION|FR-52
monthly_permit_id|ID|FK>MONTHLY_PERMIT|FR-52
violation_id|ID|UQ FK>VIOLATION|FR-52, FR-60
tax_id|ID|FK>TAX|FR-04, FR-54
coupon_id|ID|FK>COUPON|FR-54
discount_id|ID|FK>DISCOUNT|FR-39
device_id|ID|FK>PAYMENT_KIOSK|FR-58
cash_drawer_session_id|ID|FK>CASH_DRAWER_SESSION|FR-57
payment_method|VARCHAR2(6)|NN|FR-52
base_amount|NUMBER(10,2)|NN|BR-01, BR-02
discount_value|NUMBER(10,2)|NN D=0|BR-01
tax_amount|NUMBER(10,2)|NN D=0|FR-54, BR-04
created_at|TIMESTAMP|NN|FR-52
""", ck=["((CASE WHEN parking_session_id IS NOT NULL THEN 1 ELSE 0 END) + (CASE WHEN reservation_id IS NOT NULL THEN 1 ELSE 0 END) + (CASE WHEN monthly_permit_id IS NOT NULL THEN 1 ELSE 0 END) + (CASE WHEN violation_id IS NOT NULL THEN 1 ELSE 0 END)) = 1",
         "NOT (coupon_id IS NOT NULL AND discount_id IS NOT NULL)",
         "NOT (device_id IS NOT NULL AND cash_drawer_session_id IS NOT NULL)",
         "payment_method IN ('CASH','CARD','WALLET')", "base_amount >= 0", "discount_value >= 0", "tax_amount >= 0"],
    arc=[("exactly_one", ("parking_session_id", "reservation_id", "monthly_permit_id", "violation_id")),
         ("at_most_one", ("coupon_id", "discount_id")), ("at_most_one", ("device_id", "cash_drawer_session_id"))],
    trace="FR-52, FR-54, BR-02, BR-03",
    notes="No total column (total = base - discount + tax, derived). No currency_id (comes through the lot's country). Channel derived: kiosk if device_id, cashier if drawer, else the customer GUI (online).")
ent("PAYMENT_TRANSACTION", G, """
payment_transaction_id|ID|PK|FR-53
payment_id|ID|NN FK>PAYMENT|FR-53
attempt_time|TIMESTAMP|NN|FR-53
txn_status|VARCHAR2(8)|NN|FR-53, 5.2
amount|NUMBER(10,2)|NN|FR-53
gateway_ref|VARCHAR2(40)|UQ|FR-53
decline_reason|VARCHAR2(100)||FR-53
""", ck=["txn_status IN ('DECLINED','APPROVED')", "amount > 0"], trace="FR-53, 5.2",
    notes="At most one APPROVED per payment: function-based unique index.")
ent("INVOICE", G, """
invoice_id|ID|PK|FR-55
invoice_number|VARCHAR2(20)|NN UQ|FR-55
customer_id|ID|FK>CUSTOMER|FR-55
corporate_account_id|ID|FK>CORPORATE_ACCOUNT|FR-55
issue_date|DATE|NN|FR-55
due_date|DATE||FR-55
""", ck=["((CASE WHEN customer_id IS NOT NULL THEN 1 ELSE 0 END) + (CASE WHEN corporate_account_id IS NOT NULL THEN 1 ELSE 0 END)) = 1",
         "due_date IS NULL OR due_date >= issue_date"],
    arc=[("exactly_one", ("customer_id", "corporate_account_id"))], trace="FR-55, BR-04",
    notes="Invoice total is derived: SUM(line_amount) of its lines, which are frozen snapshots (BR-04), so it is not stored.")
ent("INVOICE_LINE", G, """
invoice_id|ID|PK OD=CASCADE FK>INVOICE|FR-55
line_no|NUMBER(3)|PK|FR-55
parking_session_id|ID|FK>PARKING_SESSION|FR-55
reservation_id|ID|FK>RESERVATION|FR-55
monthly_permit_id|ID|FK>MONTHLY_PERMIT|FR-55
corporate_allocation_id|ID|FK>CORPORATE_ALLOCATION|FR-30, FR-55
description|VARCHAR2(120)|NN|FR-55
line_amount|NUMBER(10,2)|NN|FR-55, BR-04
""",
    ck=["((CASE WHEN parking_session_id IS NOT NULL THEN 1 ELSE 0 END) + (CASE WHEN reservation_id IS NOT NULL THEN 1 ELSE 0 END) + (CASE WHEN monthly_permit_id IS NOT NULL THEN 1 ELSE 0 END) + (CASE WHEN corporate_allocation_id IS NOT NULL THEN 1 ELSE 0 END)) = 1",
        "line_amount >= 0"],
    arc=[("exactly_one", ("parking_session_id", "reservation_id", "monthly_permit_id", "corporate_allocation_id"))], trace="FR-55, FR-30",
    notes="A line bills exactly one of a session, a reservation, a monthly permit or a month of a corporate allocation (its monthly_fee).")
ent("REFUND", G, """
refund_id|ID|PK|FR-56
payment_id|ID|NN FK>PAYMENT|FR-56
employee_id|ID|NN FK>EMPLOYEE|FR-56, FR-63
refund_amount|NUMBER(10,2)|NN|FR-56
reason|VARCHAR2(200)|NN|FR-56
refunded_at|TIMESTAMP|NN|FR-56
""", ck=["refund_amount > 0"], trace="FR-56, FR-63",
    notes="Total refunds per payment <= amount paid: trigger (cross-row).")
ent("CASH_DRAWER_SESSION", G, """
cash_drawer_session_id|ID|PK|FR-57
gate_id|ID|NN FK>GATE|FR-57
cashier_id|ID|NN FK>EMPLOYEE|FR-57
reconciled_by_id|ID|FK>EMPLOYEE|FR-57
opened_at|TIMESTAMP|NN|FR-57
closed_at|TIMESTAMP||FR-57
opening_balance|NUMBER(10,2)|NN|FR-57
counted_balance|NUMBER(10,2)||FR-57
""", ck=["closed_at IS NULL OR closed_at > opened_at", "opening_balance >= 0", "counted_balance >= 0",
         "reconciled_by_id IS NULL OR reconciled_by_id <> cashier_id"],
    trace="FR-57, BO-4", notes="Two relationships to EMPLOYEE (cashier, reconciler). Expected balance = opening + cash payments - cash refunds (derived; report 14).")
ent("CASH_COLLECTION", G, """
cash_collection_id|ID|PK|FR-58
device_id|ID|NN FK>PAYMENT_KIOSK|FR-58
employee_id|ID|NN FK>EMPLOYEE|FR-58
collected_at|TIMESTAMP|NN|FR-58
canister_no|VARCHAR2(20)|NN|FR-58
coins_amount|NUMBER(10,2)|NN|FR-58
bills_amount|NUMBER(10,2)|NN|FR-58
""", ck=["coins_amount >= 0", "bills_amount >= 0"], trace="FR-58")

# ---------------- J. Violations and incidents ----------------
G = "J. Violations and incidents"
ent("VIOLATION_TYPE", G, """
violation_type_id|ID|PK|FR-59
type_name|VARCHAR2(40)|NN UQ|FR-59
default_fine|NUMBER(10,2)|NN|FR-59
""", ck=["default_fine >= 0"], trace="FR-59")
ent("VIOLATION", G, """
violation_id|ID|PK|FR-59
violation_type_id|ID|NN FK>VIOLATION_TYPE|FR-59
vehicle_id|ID|NN FK>VEHICLE|FR-59
parking_lot_id|ID|NN FK>PARKING_LOT|FR-59
employee_id|ID|NN FK>EMPLOYEE|FR-59
issued_at|TIMESTAMP|NN|FR-59
fine_amount|NUMBER(10,2)|NN|FR-59, BR-04
location_note|VARCHAR2(100)||FR-59
""", ck=["fine_amount >= 0"], trace="FR-59, FR-60, BR-04",
    notes="fine_amount is a snapshot of default_fine at issue (BR-04). Paid/unpaid derived from PAYMENT (FR-60).")
ent("VIOLATION_PHOTO", G, """
violation_id|ID|PK OD=CASCADE FK>VIOLATION|FR-59
photo_url|VARCHAR2(300)|PK|FR-59
""", trace="FR-59", notes="Multivalued attribute VIOLATION.photo: an officer may attach several evidence photos. PK = owner key + value.")
ent("INCIDENT_TYPE", G, """
incident_type_id|ID|PK|FR-61
type_name|VARCHAR2(40)|NN UQ|FR-61
description|VARCHAR2(200)||FR-61
""", trace="FR-61")
ent("INCIDENT", G, """
incident_id|ID|PK|FR-61
incident_type_id|ID|NN FK>INCIDENT_TYPE|FR-61
parking_lot_id|ID|NN FK>PARKING_LOT|FR-61
employee_id|ID|NN FK>EMPLOYEE|FR-61
vehicle_id|ID|FK>VEHICLE|FR-61
occurred_at|TIMESTAMP|NN|FR-61
severity|VARCHAR2(6)|NN|FR-61
description|VARCHAR2(300)|NN|FR-61
incident_status|VARCHAR2(8)|NN D='OPEN'|FR-61
""", ck=["severity IN ('LOW','MEDIUM','HIGH')", "incident_status IN ('OPEN','RESOLVED')"], trace="FR-61")
ent("INCIDENT_PHOTO", G, """
incident_id|ID|PK OD=CASCADE FK>INCIDENT|FR-61
photo_url|VARCHAR2(300)|PK|FR-61
""", trace="FR-61", notes="Multivalued attribute INCIDENT.photo: damage reports carry several photos. PK = owner key + value.")

# ---------------- K. System ----------------
G = "K. System"
ent("NOTIFICATION", G, """
notification_id|ID|PK|FR-62
reservation_id|ID|FK>RESERVATION|FR-62
monthly_permit_id|ID|FK>MONTHLY_PERMIT|FR-62
violation_id|ID|FK>VIOLATION|FR-62
channel|VARCHAR2(5)|NN|FR-62
message|VARCHAR2(400)|NN|FR-62
sent_at|TIMESTAMP|NN|FR-62
""", ck=["((CASE WHEN reservation_id IS NOT NULL THEN 1 ELSE 0 END) + (CASE WHEN monthly_permit_id IS NOT NULL THEN 1 ELSE 0 END) + (CASE WHEN violation_id IS NOT NULL THEN 1 ELSE 0 END)) = 1",
         "channel IN ('SMS','EMAIL','PUSH')"],
    arc=[("exactly_one", ("reservation_id", "monthly_permit_id", "violation_id"))], trace="FR-62",
    notes="No customer_id (it would be transitive through the subject). Recipient rule: reservation -> its customer; permit -> its customer or the corporate account contact; violation -> the vehicle's current owner (CUSTOMER_VEHICLE row with end_date NULL); if the vehicle has no registered owner, no notification is sent.")
ent("AUDIT_LOG", G, """
audit_log_id|ID|PK|FR-63
user_account_id|ID|FK>USER_ACCOUNT|FR-63
oracle_user|VARCHAR2(128)|NN D=USER|FR-63
table_name|VARCHAR2(30)|NN|FR-63, NFR-05
record_id|NUMBER(10)|NN|FR-63
record_key2|VARCHAR2(30)||FR-63
action|VARCHAR2(6)|NN|FR-63
column_name|VARCHAR2(30)||FR-63
old_value|VARCHAR2(400)||FR-63
new_value|VARCHAR2(400)||FR-63
changed_at|TIMESTAMP|NN D=SYSTIMESTAMP|FR-63
""", ck=["action IN ('INSERT','UPDATE','DELETE')"], trace="FR-63, NFR-05, BO-6",
    notes="Generic audit trail, so no FK. record_id = the changed row's first (or only) primary-key column; record_key2 = its second primary-key column as text (dates as YYYY-MM-DD), NULL for single-column keys. No table has more than two PK columns, so every row, including TARIFF_RULE, HOLIDAY, VEHICLE_TYPE_RATE and EVENT_ALLOCATION prices, can be identified (FR-63). Two atomic columns, not one packed string (1NF).")

# --------------- rules a row CHECK or an FK cannot express (CX-01) ---------------
# id, rule, source, tables, enforcement, object name (<= 30 chars)
# purposes for the tables that have no longer note (the data dictionary and the COMMENT ON TABLE text use them; review C-03)
PURPOSE = {
 "CURRENCY": "A currency (EGP, SAR) with its ISO code and symbol; every country uses one.",
 "COUNTRY": "A country where the company runs lots, with its ISO code and its currency.",
 "EXCHANGE_RATE": "The rate from one currency to another on the first day of a month; used to report revenue in EGP (history table: one row per pair and month).",
 "CITY": "A city of a country, with its time zone (used to decide what 'now' is at a lot).",
 "DISTRICT": "A district of a city with a demand level (Low, Medium, High) set by management as an analytics label; it does not change the price.",
 "TAX": "A tax of a country (VAT 14 percent in Egypt, 15 percent in Saudi Arabia) with the dates it is valid.",
 "PARKING_ZONE": "A zone of a level (for example A1); a zone has its own tariff and holds the spaces.",
 "SPACE_TYPE": "A kind of space (standard, premium, EV, accessible) with the price multiplier that applies to it.",
 "GATE": "An entry, an exit or a two-way gate of a lot; cameras and cash drawers belong to a gate.",
 "SPACE_BLOCK": "A period in which one space is blocked (works, event); no booking or session may overlap it.",
 "AMENITY": "A service a lot can offer (EV charging, car wash, valet, ...).",
 "PAYMENT_KIOSK": "The pay-on-foot kiosk subclass of DEVICE: whether it takes cash and cards.",
 "SENSOR": "The space-sensor subclass of DEVICE: the one space it watches and its technology.",
 "GATE_OVERRIDE": "A manual opening of a gate by an employee (free exit, broken barrier), with the reason and the session it concerns.",
 "MAINTENANCE_TASK": "A repair or inspection of a device or a space, with its status; an open task makes a space out of service.",
 "MAINTENANCE_LOG": "A dated entry of the work done on a maintenance task, with the cost.",
 "CORPORATE_ACCOUNT": "A company that buys permits or a space allocation for its staff; it has no login of its own.",
 "VEHICLE_TYPE": "A vehicle class (sedan, SUV, van, motorcycle, electric) used by the vehicle-type price multiplier.",
 "VEHICLE_MODEL": "A make and model of a vehicle and its vehicle type.",
 "LOST_TICKET_REPORT": "The report that a ticket was lost, with the penalty charged at exit.",
 "VALET_REQUEST": "A valet service request on a session, with its fee and status.",
 "PEAK_PERIOD": "A weekday time window of a tariff (minutes after midnight) with the percentage surcharge that applies inside it.",
 "HOLIDAY": "A public holiday of a country with the price factor applied that day.",
 "SPECIAL_EVENT": "An event (match, concert) with its time window; lots allocated to it charge a flat rate once per stay.",
 "DISCOUNT": "A percentage or a fixed-amount discount with its validity dates.",
 "MERCHANT": "A shop or cinema of a lot that gives its customers validation vouchers (free minutes).",
 "CASH_COLLECTION": "Cash taken out of a drawer or kiosk and counted, in bills and coins.",
 "VIOLATION_TYPE": "A kind of violation (wrong space, overstay, ...) with its default fine.",
 "INCIDENT_TYPE": "A kind of incident (damage, theft, accident, ...).",
 "INCIDENT": "An incident reported in a lot, with its type, time and the employee who reported it.",
}
for _e in E:
    if not _e.get("notes") and _e["name"] in PURPOSE:
        _e["notes"] = PURPOSE[_e["name"]]

RULES = [
    ("R01", "Two reservations for one space may not overlap in time.", "BR-06, FR-47", ["RESERVATION"], "trigger", "TRG_RESERVATION_OVERLAP"),
    ("R02", "One tariff per zone at a time: validity periods of a zone's tariffs may not overlap.", "BR-08", ["TARIFF"], "trigger", "TRG_TARIFF_OVERLAP"),
    ("R03", "A merchant voucher is redeemed only by a session in the merchant's lot.", "BR-07, FR-34", ["VALIDATION_VOUCHER", "MERCHANT", "PARKING_SESSION"], "trigger", "TRG_VOUCHER_LOT"),
    ("R04", "Total refunds of a payment may not exceed the amount paid.", "FR-56", ["REFUND", "PAYMENT"], "trigger", "TRG_REFUND_TOTAL"),
    ("R05", "A replacement credential belongs to the same permit as the credential it replaces.", "FR-29", ["ACCESS_CREDENTIAL"], "trigger", "TRG_CREDENTIAL_SAME_PERMIT"),
    ("R06", "A session under a monthly permit is for a vehicle currently on that permit, in the plan's lot, while the permit is ACTIVE and inside its start and end dates.", "BR-09, FR-40, FR-50", ["PARKING_SESSION", "PERMIT_VEHICLE", "SUBSCRIPTION_PLAN"], "trigger", "TRG_SESSION_PERMIT"),
    ("R07", "A session for a reservation uses the reserved space and the reserved vehicle, enters from 2 hours before to 30 minutes after the booked start (BR-16 grace), and the reservation is not cancelled and has an approved booking payment.", "FR-40, FR-46", ["PARKING_SESSION", "RESERVATION"], "trigger", "TRG_SESSION_RESERVATION"),
    ("R08", "A session's tariff belongs to the zone of its space and is valid at entry time.", "BR-14", ["PARKING_SESSION", "TARIFF", "PARKING_SPACE"], "trigger", "TRG_SESSION_TARIFF"),
    ("R09", "A vehicle or customer on the blacklist cannot open a session while the entry is in force (added before the entry time and not lifted).", "FR-44, BR-10", ["PARKING_SESSION", "BLACKLIST"], "trigger", "TRG_SESSION_BLACKLIST"),
    ("R10", "Active corporate permits in a lot may not exceed the allocation's space_quota unless overflow_allowed = 'Y'.", "BR-12", ["MONTHLY_PERMIT", "CORPORATE_ALLOCATION"], "trigger", "TRG_ALLOCATION_QUOTA"),
    ("R11", "Allocations of one corporate account in one lot may not overlap in time.", "BR-12", ["CORPORATE_ALLOCATION"], "trigger", "TRG_ALLOCATION_OVERLAP"),
    ("R12", "Active permits of a plan may not exceed max_permits (then the customer joins the waitlist).", "FR-51", ["MONTHLY_PERMIT", "SUBSCRIPTION_PLAN"], "trigger", "TRG_PLAN_CAPACITY"),
    ("R13", "A permit covers at most max_vehicles (at most 3) current vehicles, and a vehicle is on one current permit at a time (permits whose periods overlap).", "BR-09, FR-50", ["PERMIT_VEHICLE", "SUBSCRIPTION_PLAN"], "trigger", "TRG_PERMIT_VEHICLE_MAX"),
    ("R14", "A coupon is used at most max_uses times and not after expiry_date.", "FR-39", ["PAYMENT", "COUPON"], "trigger", "TRG_COUPON_USES"),
    ("R15", "Device lot: a sensor's or EV charger's space, or a camera's gate, is in DEVICE.parking_lot_id.", "FR-16", ["DEVICE", "SENSOR", "EV_CHARGER", "CAMERA"], "trigger", "TRG_DEVICE_LOT"),
    ("R16", "Disjoint specialization: a device's subclass row matches its device_kind, so it is in at most one subclass.", "FR-16", ["DEVICE", "CAMERA", "PAYMENT_KIOSK", "EV_CHARGER", "SENSOR"], "trigger", "TRG_DEVICE_SUBTYPE"),
    ("R17", "An occupancy row written by a sensor records that sensor's current space.", "FR-12", ["SPACE_OCCUPANCY_LOG", "SENSOR"], "trigger", "TRG_OCCUPANCY_SENSOR"),
    ("R18", "A charging session uses the charger of the parking session's space.", "FR-21", ["CHARGING_SESSION", "EV_CHARGER", "PARKING_SESSION"], "trigger", "TRG_CHARGING_SPACE"),
    ("R19", "Cached PARKING_SPACE.space_status follows the latest occupancy row, open sessions, open maintenance tasks, active blocks and reservations; a block may not overlap a reservation.", "BR-05, FR-11", ["PARKING_SPACE", "SPACE_OCCUPANCY_LOG", "SPACE_BLOCK", "RESERVATION", "PARKING_SESSION", "MAINTENANCE_TASK"], "trigger + scheduled job", "TRG_SPACE_STATUS"),
    ("R20", "A TAX row cannot be updated once a payment refers to it (old receipts keep their rate).", "FR-04, BR-04", ["TAX", "PAYMENT"], "trigger", "TRG_TAX_FREEZE"),
    ("R21", "A payment's tax (valid on the payment date), kiosk and cash drawer belong to the country and lot of the item it pays; a drawer payment is in cash.", "FR-54, FR-57, FR-58", ["PAYMENT", "TAX", "DEVICE", "CASH_DRAWER_SESSION"], "trigger", "TRG_PAYMENT_PLACE"),
    ("R22", "A gate override, plate read or invoice line refers to a session or item of the same lot or holder.", "FR-17, FR-22, FR-55", ["GATE_OVERRIDE", "PLATE_RECOGNITION_EVENT", "INVOICE_LINE"], "trigger", "TRG_SAME_PLACE_CHECKS"),
    ("R23", "Parent rows that must have children (total participation on the 1-side): a lot has levels, gates and opening hours; a level has zones; a zone has spaces; a tariff has rules; a payment has a transaction attempt; an invoice has lines; a permit has a vehicle; a customer has a phone.", "FR-07, FR-08, FR-10, FR-23, FR-36, FR-50, FR-53, FR-55", ["PARKING_LOT", "PARKING_LEVEL", "PARKING_ZONE", "TARIFF", "PAYMENT", "INVOICE", "MONTHLY_PERMIT", "CUSTOMER"], "application (parent and first child saved in one transaction) + check query", ""),
    ("R24", "Only one of a permit's vehicles may be inside the lot at a time (no overlapping sessions on the same permit).", "BR-09", ["PARKING_SESSION", "PERMIT_VEHICLE"], "trigger", "TRG_PERMIT_ONE_INSIDE"),
    ("R25", "A vehicle is in one place at a time and a space holds one vehicle at a time: sessions of the same vehicle, or of the same space, may not overlap in time, and a session without the reservation may not sit in a space during a paid reservation that has not been used, until 30 minutes after its start (BR-16).", "FR-40, A-5", ["PARKING_SESSION"], "trigger", "TRG_SESSION_OVERLAP"),
    ("R26", "The price bands of one tariff may not overlap: a stay length falls in exactly one band (a gap is allowed and prices that length at 0, so bands should be contiguous).", "BR-01", ["TARIFF_RULE"], "trigger", "TRG_TARIFF_RULE_OVERLAP"),
    ("R27", "Peak periods of one tariff on the same weekday may not overlap in time (a surcharge is not counted twice).", "BR-01, BR-13", ["PEAK_PERIOD"], "trigger", "TRG_PEAK_OVERLAP"),
]
# function-based unique indexes (V-66, CX-03): "at most one X per Y" rules
INDEXES = [
    ("UX_PERMIT_ONE_PRIMARY", "PERMIT_VEHICLE", "CASE WHEN is_primary = 'Y' AND removed_date IS NULL THEN monthly_permit_id END", "One primary vehicle per permit (current rows only)."),
    ("UX_PERMIT_VEHICLE_OPEN", "PERMIT_VEHICLE", "CASE WHEN removed_date IS NULL THEN monthly_permit_id END, CASE WHEN removed_date IS NULL THEN vehicle_id END", "A vehicle is on a permit at most once at a time."),
    ("UX_TXN_ONE_APPROVED", "PAYMENT_TRANSACTION", "CASE WHEN txn_status = 'APPROVED' THEN payment_id END", "At most one approved attempt per payment."),
    ("UX_CUSTOMER_VEHICLE_OPEN", "CUSTOMER_VEHICLE", "CASE WHEN end_date IS NULL THEN customer_id END, CASE WHEN end_date IS NULL THEN vehicle_id END", "One current ownership row per customer and vehicle."),
    ("UX_ALLOCATION_OPEN", "CORPORATE_ALLOCATION", "CASE WHEN end_date IS NULL THEN corporate_account_id END, CASE WHEN end_date IS NULL THEN parking_lot_id END", "One open allocation per account and lot."),
    ("UX_WAITLIST_WAITING", "WAITLIST", "CASE WHEN waitlist_status = 'WAITING' THEN subscription_plan_id END, CASE WHEN waitlist_status = 'WAITING' THEN customer_id END", "A customer waits for a plan at most once at a time."),
]

# --------------- relationship metadata ---------------
# (child, fk_column) -> label for the relationship line (verb phrase, parent -> child)
LABEL = {
    ("PARKING_OPERATOR", "head_office_id"): "heads", ("PARKING_OPERATOR", "country_id"): "registers",
    ("COUNTRY", "currency_id"): "used by", ("EXCHANGE_RATE", "from_currency_id"): "from",
    ("EXCHANGE_RATE", "to_currency_id"): "to", ("CITY", "country_id"): "has", ("DISTRICT", "city_id"): "has",
    ("TAX", "country_id"): "levies", ("PARKING_LOT", "parking_operator_id"): "runs",
    ("PARKING_LOT", "district_id"): "contains", ("OPERATING_HOURS", "parking_lot_id"): "opens",
    ("PARKING_LEVEL", "parking_lot_id"): "has", ("PARKING_ZONE", "parking_level_id"): "has",
    ("PARKING_SPACE", "parking_zone_id"): "has", ("PARKING_SPACE", "space_type_id"): "classifies",
    ("GATE", "parking_lot_id"): "has", ("SPACE_BLOCK", "parking_space_id"): "blocks",
    ("EMPLOYEE", "supervisor_id"): "supervises", ("EMPLOYEE", "parking_lot_id"): "employs",
    ("CAMERA", "device_id"): "is a", ("PAYMENT_KIOSK", "device_id"): "is a", ("EV_CHARGER", "device_id"): "is a",
    ("SENSOR", "device_id"): "is a", ("PAYMENT", "parking_session_id"): "pays", ("PAYMENT", "violation_id"): "pays",
    ("PAYMENT", "reservation_id"): "pays", ("PAYMENT", "monthly_permit_id"): "pays",
    ("CASH_DRAWER_SESSION", "cashier_id"): "operates", ("CASH_DRAWER_SESSION", "reconciled_by_id"): "reconciles",
    ("ACCESS_CREDENTIAL", "replaces_credential_id"): "replaces",
}

# Parent side must have at least one child (mandatory participation on the child side of the line)
MANDATORY_CHILD = {
    ("CUSTOMER_PHONE", "CUSTOMER"): True,   # FR-23 a customer is reachable by at least one phone
    ("COUNTRY", "CURRENCY"): False,
    ("CITY", "COUNTRY"): False,         # a country used only for a foreign plate needs no city
    ("PARKING_LEVEL", "PARKING_LOT"): True,   # FR-08 every lot is organised as levels
    ("PARKING_ZONE", "PARKING_LEVEL"): True,
    ("PARKING_SPACE", "PARKING_ZONE"): True,
    ("GATE", "PARKING_LOT"): True,      # FR-10, a lot needs a way in
    ("TARIFF_RULE", "TARIFF"): True,    # a tariff without rules cannot price
    ("PAYMENT_TRANSACTION", "PAYMENT"): True,  # FR-53 every payment is an attempt
    ("INVOICE_LINE", "INVOICE"): True,
    ("PERMIT_VEHICLE", "MONTHLY_PERMIT"): True,  # BR-09 a permit lists 1..3 plates
    ("MAINTENANCE_LOG", "MAINTENANCE_TASK"): False,
    ("VEHICLE_MODEL", "VEHICLE_TYPE"): False,
    ("OPERATING_HOURS", "PARKING_LOT"): True,  # FR-07
}


IDENTIFYING = {("OPERATING_HOURS", "parking_lot_id"), ("TARIFF_RULE", "tariff_id"),
               ("HOLIDAY", "country_id"), ("INVOICE_LINE", "invoice_id")}
MULTIVALUED_OWNER = {("OPERATOR_PHONE", "parking_operator_id"), ("CUSTOMER_PHONE", "customer_id"),
                     ("VIOLATION_PHOTO", "violation_id"), ("INCIDENT_PHOTO", "incident_id")}


def delete_reason(child, a):
    """Why each FK has its ON DELETE action (Lecture 4 p38: one action must be chosen for every FK)."""
    key = (child, a["name"])
    if a["on_delete"] == "CASCADE":
        if key in IDENTIFYING:
            return "Weak entity: its rows cannot exist without the owner (identifying relationship)."
        if key in MULTIVALUED_OWNER:
            return "Multivalued attribute: the values belong to the owner row."
        return "Subclass row (option 8A) is part of the DEVICE row; deleting the device deletes its subclass row."
    return "Restrict (Oracle default NO ACTION): the parent cannot be deleted while rows refer to it, which protects history and money records."


def relationships():
    names = {e["name"] for e in E}
    rels = []
    for e in E:
        for a in e["attributes"]:
            if not a["fk"]:
                continue
            assert a["fk"] in names, (e["name"], a["name"], a["fk"])
            child, parent = e["name"], a["fk"]
            npk = sum(1 for x in e["attributes"] if x["pk"])
            subtype = a["pk"] and npk == 1  # FK that is the whole PK -> ISA link (subclass)
            one_to_one = a["unique"] or subtype
            in_arc = any(a["name"] in arc["columns"] for arc in e["arcs"])
            rels.append(dict(
                parent=parent, child=child, fk=a["name"],
                kind="ISA" if subtype else ("1:1" if one_to_one else "1:N"),
                parent_min=1 if a["not_null"] else 0, parent_max=1,
                child_min=1 if MANDATORY_CHILD.get((child, parent), False) else 0,
                child_max=1 if one_to_one else "N",
                identifying=(child, a["name"]) in IDENTIFYING, in_arc=in_arc,
                on_delete=a["on_delete"], on_delete_reason=delete_reason(child, a),
                label=LABEL.get((child, a["name"]), ""),
                trace=a["trace"]))
    return rels


if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(f"{out}/data", exist_ok=True)
    for e in E:
        for a in e["attributes"]:
            if a["type"] == "ID":
                a["type"] = ID
        for a in e["attributes"]:
            assert len(a["name"]) <= 30, a["name"]
        assert len(e["name"]) <= 30
    rels = relationships()
    groups = []
    for e in E:
        if e["group"] not in groups:
            groups.append(e["group"])
    rules = [dict(id=r[0], rule=r[1], source=r[2], tables=r[3], enforcement=r[4], object=r[5]) for r in RULES]
    indexes = [dict(name=i[0], table=i[1], expression=i[2], rule=i[3]) for i in INDEXES]
    for r in RULES:
        assert len(r[5]) <= 30, r[5]
    for i in INDEXES:
        assert len(i[0]) <= 30, i[0]
    json.dump(dict(project="PLMS", version="R2 v2 (18 Dec 2026)", entities=E, relationships=rels, groups=groups,
                   rules=rules, indexes=indexes),
              open(f"{out}/model.json", "w"), indent=1)
    with open(f"{out}/data/attributes.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["group", "entity", "attribute", "oracle_type", "PK", "FK_to", "NOT_NULL", "UNIQUE", "default", "on_delete", "trace"])
        for e in E:
            for a in e["attributes"]:
                w.writerow([e["group"], e["name"], a["name"], a["type"], "Y" if a["pk"] else "",
                            a["fk"] or "", "Y" if a["not_null"] else "", "Y" if a["unique"] else "",
                            a["default"] or "", a["on_delete"] or "", a["trace"]])
    with open(f"{out}/data/relationships.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["parent", "child", "fk_column", "kind", "child_count_per_parent(min..max)", "parent_count_per_child(min..max)", "identifying", "on_delete", "in_arc", "trace"])
        for r in rels:
            w.writerow([r["parent"], r["child"], r["fk"], r["kind"], f"{r['child_min']}..{r['child_max']}",
                        f"{r['parent_min']}..1", "Y" if r["identifying"] else "", r["on_delete"],
                        "Y" if r["in_arc"] else "", r["trace"]])
    print(len(E), "entities", sum(len(e["attributes"]) for e in E), "attributes", len(rels), "relationships")
    from collections import Counter
    print(Counter(e["group"] for e in E))
