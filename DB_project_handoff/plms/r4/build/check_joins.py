# -*- coding: utf-8 -*-
"""Natural-join check for the relational algebra text.  A natural join (*) joins on EVERY attribute name the two sides share, so a join written in the algebra is only right if
the shared names are exactly the ones meant.  This script takes the attribute names from r2/model.json, follows each join chain used in the shared definitions and the reports,
and compares the shared names at every step with the names the algebra means.  Run:  .venv/bin/python r4/build/check_joins.py"""
import json, os, sys
PLMS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
M = {e["name"]: {a["name"] for a in e["attributes"]} for e in json.load(open(os.path.join(PLMS, "r2", "model.json")))["entities"]}
PAY = {"payment_id", "created_at", "base_amount", "discount_value", "tax_amount"}
bad = 0


def chain(label, start, steps):
    """start: set of attribute names; steps: [(name, attribute set, expected shared names)]."""
    global bad
    cur = set(start)
    for name, attrs, want in steps:
        shared = cur & attrs
        ok = shared == set(want)
        bad += not ok
        print(("ok   " if ok else "FAIL ") + f"{label}: * {name}  shares {sorted(shared)}" + ("" if ok else f"  but the algebra means {sorted(want)}"))
        cur |= attrs


LOS = {"parking_space_id", "parking_lot_id"}
chain("LOT_OF_SPACE", M["PARKING_SPACE"], [("PARKING_ZONE", M["PARKING_ZONE"], {"parking_zone_id"}), ("PARKING_LEVEL", M["PARKING_LEVEL"], {"parking_level_id"})])
chain("LOT_GEO", M["PARKING_LOT"], [("DISTRICT", M["DISTRICT"], {"district_id"}), ("CITY", M["CITY"], {"city_id"}), ("COUNTRY", M["COUNTRY"], {"country_id"}), ("CURRENCY", M["CURRENCY"], {"currency_id"})])
chain("PAY_LOT, session branch", PAY | {"parking_session_id"}, [("PARKING_SESSION", M["PARKING_SESSION"], {"parking_session_id"}), ("LOT_OF_SPACE", LOS, {"parking_space_id"})])
RATE = {"from_currency_id", "rate_month", "to_currency_id", "rate"}
chain("RATE", RATE, [("EGP(to_currency_id)", {"to_currency_id"}, {"to_currency_id"})])
LG = {"parking_lot_id", "lot_name", "country_name", "currency_id", "currency_code"}
chain("report 2 (sessions with their lot)", M["PARKING_SESSION"], [("LOT_OF_SPACE", LOS, {"parking_space_id"}), ("π(PARKING_LOT)", {"parking_lot_id", "lot_name"}, {"parking_lot_id"})])
chain("report 3 / 15 (PAY_LOT * name of the lot)", PAY | {"parking_lot_id"}, [("π(PARKING_LOT)", {"parking_lot_id", "lot_name"}, {"parking_lot_id"})])
chain("report 15 (payments with refunds)", PAY | {"parking_lot_id", "lot_name"}, [("π(PAYMENT)", {"payment_id", "payment_method"}, {"payment_id"}), ("RF", {"payment_id", "refunded"}, {"payment_id"})])
chain("report 4 (PAY_LOT * LOT_GEO)", PAY | {"parking_lot_id"}, [("LOT_GEO", LG, {"parking_lot_id"})])
chain("report 5", PAY - {"tax_amount"} | {"parking_session_id"}, [("π(PARKING_SESSION)", {"parking_session_id", "vehicle_id", "parking_space_id"}, {"parking_session_id"}), ("V", {"vehicle_id", "vehicle_type"}, {"vehicle_id"}),
      ("S", {"parking_space_id", "space_type"}, {"parking_space_id"}), ("LOT_OF_SPACE", LOS, {"parking_space_id", "parking_lot_id"} & {"parking_space_id"}), ("LOT_GEO", LG, {"parking_lot_id"})])
chain("report 5, V without the plate country", M["VEHICLE"] - {"country_id"}, [("VEHICLE_MODEL", M["VEHICLE_MODEL"], {"vehicle_model_id"}), ("VEHICLE_TYPE(vehicle_type_id, vehicle_type)", {"vehicle_type_id", "vehicle_type"}, {"vehicle_type_id"})])
chain("report 1 / 11 (lot, level, zone, space)", M["PARKING_LOT"], [("PARKING_LEVEL", M["PARKING_LEVEL"], {"parking_lot_id"}), ("PARKING_ZONE", M["PARKING_ZONE"], {"parking_level_id"}), ("PARKING_SPACE", M["PARKING_SPACE"], {"parking_zone_id"})])
chain("report 11 (outer joins)", M["PARKING_LOT"] | M["PARKING_LEVEL"] | M["PARKING_ZONE"] | M["PARKING_SPACE"], [("RESERVATION", M["RESERVATION"], {"parking_space_id"}), ("S(reservation_id, session_id)", {"reservation_id", "session_id"}, {"reservation_id"})])
chain("report 12", M["MONTHLY_PERMIT"], [("SUBSCRIPTION_PLAN", M["SUBSCRIPTION_PLAN"], {"subscription_plan_id"}), ("PARKING_LOT", M["PARKING_LOT"], {"parking_lot_id"}), ("CUSTOMER", M["CUSTOMER"], {"customer_id"}), ("CORPORATE_ACCOUNT", M["CORPORATE_ACCOUNT"], {"corporate_account_id"})])
chain("report 14", M["CASH_DRAWER_SESSION"] | {"cash_in", "cash_out"}, [("π(EMPLOYEE) as cashier", {"cashier_id", "cashier_first", "cashier_last"}, {"cashier_id"}), ("GATE", M["GATE"], {"gate_id"}), ("PARKING_LOT", M["PARKING_LOT"], {"parking_lot_id"})])
chain("report 14, refunds of a drawer", M["REFUND"], [("PAYMENT", M["PAYMENT"], {"payment_id"})])
chain("report 16", M["PARKING_LOT"], [("LOT_USE", {"parking_lot_id", "spaces", "parked_minutes"}, {"parking_lot_id"}), ("PRICE", {"parking_lot_id", "first_hour_price"}, {"parking_lot_id"})])
chain("report 16, size and use", {"parking_lot_id", "spaces"}, [("LOT_USED", {"parking_lot_id", "parked_minutes"}, {"parking_lot_id"})])
chain("report 16, prices of the current tariffs", {"parking_zone_id", "parking_lot_id"}, [("TARIFF", M["TARIFF"], {"parking_zone_id"}), ("TARIFF_RULE", M["TARIFF_RULE"], {"tariff_id"})])
chain("report 9", {"vehicle_id"}, [("VEHICLE", M["VEHICLE"], {"vehicle_id"}), ("COUNTRY", M["COUNTRY"], {"country_id"}), ("VEHICLE_MODEL", M["VEHICLE_MODEL"], {"vehicle_model_id"})])
print("\nRESULT:", "all join chains share exactly the intended attributes" if not bad else f"{bad} chain step(s) share other attributes than the algebra means")
sys.exit(1 if bad else 0)
