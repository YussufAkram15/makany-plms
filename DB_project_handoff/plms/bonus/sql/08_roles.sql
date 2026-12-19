-- PLMS 08_roles.sql (bonus, FR-64): the 8 Oracle roles of SRS section 8 and their privileges. Run as PARKING after 07b_manager_views.sql.
-- Everything not granted is denied: a role that cannot see an object gets ORA-00942; one that can read but not change it gets ORA-41900 / ORA-01031.
-- A lot manager works only through the MGR_* views (own lot); the base tables of a lot are closed to the role.

DECLARE
  TYPE t_list IS TABLE OF VARCHAR2(30);
  PROCEDURE g(p_privs VARCHAR2, p_role VARCHAR2, p_objs t_list) IS
  BEGIN
    FOR i IN 1 .. p_objs.COUNT LOOP
      EXECUTE IMMEDIATE 'GRANT ' || p_privs || ' ON ' || p_objs(i) || ' TO ' || p_role;
    END LOOP;
  END;
BEGIN
  FOR r IN (SELECT column_value AS role_name FROM TABLE(sys.odcivarchar2list('ROLE_ADMIN','ROLE_MANAGER','ROLE_CASHIER','ROLE_ENFORCEMENT','ROLE_MAINTENANCE','ROLE_FINANCE','ROLE_ANALYST','ROLE_FLOOR'))) LOOP
    BEGIN EXECUTE IMMEDIATE 'DROP ROLE ' || r.role_name; EXCEPTION WHEN OTHERS THEN NULL; END;
    EXECUTE IMMEDIATE 'CREATE ROLE ' || r.role_name;
  END LOOP;

  -- ROLE_ADMIN: all objects; manages accounts and audit. The audit trail is append-only for everybody: the administrator can read it, not change it.
  FOR t IN (SELECT table_name FROM user_tables) LOOP
    EXECUTE IMMEDIATE 'GRANT ' || CASE WHEN t.table_name = 'AUDIT_LOG' THEN 'SELECT' ELSE 'SELECT, INSERT, UPDATE, DELETE' END || ' ON ' || t.table_name || ' TO ROLE_ADMIN';
  END LOOP;
  FOR v IN (SELECT view_name FROM user_views) LOOP
    EXECUTE IMMEDIATE 'GRANT SELECT ON ' || v.view_name || ' TO ROLE_ADMIN';
  END LOOP;

  -- reference data that every working role may read
  FOR r IN (SELECT column_value AS role_name FROM TABLE(sys.odcivarchar2list('ROLE_MANAGER','ROLE_CASHIER','ROLE_ENFORCEMENT','ROLE_MAINTENANCE','ROLE_FINANCE','ROLE_FLOOR'))) LOOP
    g('SELECT', r.role_name, t_list('COUNTRY','CURRENCY','CITY','DISTRICT','SPACE_TYPE','VEHICLE_TYPE','VEHICLE_MODEL','SPECIAL_EVENT','HOLIDAY'));
  END LOOP;
  -- vehicles (plates of all lots) and customer contact data: not for the manager, who sees only the own lot's sessions
  FOR r IN (SELECT column_value AS role_name FROM TABLE(sys.odcivarchar2list('ROLE_CASHIER','ROLE_ENFORCEMENT','ROLE_MAINTENANCE','ROLE_FINANCE'))) LOOP
    g('SELECT', r.role_name, t_list('VEHICLE','V_CUSTOMER_CONTACT'));
  END LOOP;
  -- the facility and the prices, for the roles that work inside a lot (not the manager: the manager uses the scoped MGR_* views)
  FOR r IN (SELECT column_value AS role_name FROM TABLE(sys.odcivarchar2list('ROLE_CASHIER','ROLE_ENFORCEMENT','ROLE_MAINTENANCE','ROLE_FINANCE'))) LOOP
    g('SELECT', r.role_name, t_list('PARKING_LOT','PARKING_LEVEL','PARKING_ZONE','PARKING_SPACE','GATE','TARIFF','TARIFF_RULE','VEHICLE_TYPE_RATE','PEAK_PERIOD'));
  END LOOP;
  -- contact data without the national ID
  FOR r IN (SELECT column_value AS role_name FROM TABLE(sys.odcivarchar2list('ROLE_MANAGER','ROLE_CASHIER','ROLE_ENFORCEMENT','ROLE_MAINTENANCE','ROLE_FINANCE'))) LOOP
    g('SELECT', r.role_name, t_list('V_EMPLOYEE_DIRECTORY'));
  END LOOP;

  -- ROLE_MANAGER: lot, space, staff and pricing data. A lot manager changes only the own lot; a head-office manager (no lot) all lots and the global prices.
  g('SELECT, INSERT, UPDATE, DELETE', 'ROLE_MANAGER', t_list('MGR_PARKING_LOT','MGR_PARKING_LEVEL','MGR_PARKING_ZONE','MGR_PARKING_SPACE','MGR_GATE','MGR_OPERATING_HOURS','MGR_SPACE_BLOCK',
        'MGR_LOT_AMENITY','MGR_EVENT_ALLOCATION','MGR_EMPLOYEE','MGR_EMPLOYEE_SHIFT','MGR_TARIFF','MGR_TARIFF_RULE','MGR_VEHICLE_TYPE_RATE','MGR_PEAK_PERIOD',
        'MGR_HO_SPACE_TYPE','MGR_HO_HOLIDAY','MGR_HO_SPECIAL_EVENT','MGR_HO_DISCOUNT','MGR_HO_COUPON','MGR_HO_SHIFT','MGR_HO_AMENITY'));
  g('SELECT', 'ROLE_MANAGER', t_list('V_MGR_SESSIONS','V_MGR_CAPACITY','V_MGR_OCCUPANCY'));

  -- ROLE_CASHIER: sessions, tickets, payments, drawers; no pricing changes, no deletes of money records, no change of what a drawer holds beyond closing it
  g('SELECT, INSERT', 'ROLE_CASHIER', t_list('PARKING_SESSION'));
  EXECUTE IMMEDIATE 'GRANT UPDATE (exit_time) ON parking_session TO ROLE_CASHIER';     -- the cashier closes a session; tariff and entry time stay as recorded
  g('SELECT, INSERT, UPDATE', 'ROLE_CASHIER', t_list('TICKET','LOST_TICKET_REPORT','VALET_REQUEST','GATE_OVERRIDE'));
  g('SELECT, INSERT', 'ROLE_CASHIER', t_list('PAYMENT','PAYMENT_TRANSACTION','CASH_DRAWER_SESSION'));
  EXECUTE IMMEDIATE 'GRANT UPDATE (closed_at, counted_balance) ON cash_drawer_session TO ROLE_CASHIER';
  g('SELECT, UPDATE', 'ROLE_CASHIER', t_list('VALIDATION_VOUCHER'));
  g('SELECT', 'ROLE_CASHIER', t_list('V_SESSION_STATE','V_TICKET_LOST','V_DRAWER_EXPECTED','V_PAYMENT_TOTAL'));

  -- ROLE_FLOOR: gate attendants and valets, who work on the floor and never touch money: sessions are read-only (the cashier closes them), tickets, lost-ticket reports,
  -- valet requests and gate overrides are theirs to write; no payments, no drawers, no refunds, no pricing
  g('SELECT', 'ROLE_FLOOR', t_list('PARKING_SESSION','VEHICLE','PARKING_LOT','PARKING_LEVEL','PARKING_ZONE','PARKING_SPACE','GATE','V_SESSION_STATE','V_TICKET_LOST'));
  g('SELECT, INSERT, UPDATE', 'ROLE_FLOOR', t_list('TICKET','LOST_TICKET_REPORT','VALET_REQUEST','GATE_OVERRIDE'));

  -- ROLE_ENFORCEMENT: violations, incidents, blacklist
  g('SELECT, INSERT, UPDATE, DELETE', 'ROLE_ENFORCEMENT', t_list('VIOLATION','VIOLATION_PHOTO','INCIDENT','INCIDENT_PHOTO','BLACKLIST','INCIDENT_TYPE','VIOLATION_TYPE'));
  g('SELECT', 'ROLE_ENFORCEMENT', t_list('V_VIOLATION_STATUS','V_REPORT_UNPAID_VIOLATIONS'));

  -- ROLE_MAINTENANCE: maintenance tasks and logs; read on devices
  g('SELECT, INSERT, UPDATE, DELETE', 'ROLE_MAINTENANCE', t_list('MAINTENANCE_TASK','MAINTENANCE_LOG'));
  g('SELECT', 'ROLE_MAINTENANCE', t_list('DEVICE','CAMERA','SENSOR','EV_CHARGER','PAYMENT_KIOSK','V_DEVICE_SERVICE'));

  -- ROLE_FINANCE: payments, invoices, refunds, rates, tax, corporate accounts, merchants and vouchers; read on sessions. Money records are never deleted.
  g('SELECT, INSERT, UPDATE', 'ROLE_FINANCE', t_list('PAYMENT','PAYMENT_TRANSACTION','REFUND'));
  g('SELECT, INSERT, UPDATE, DELETE', 'ROLE_FINANCE', t_list('INVOICE','INVOICE_LINE','EXCHANGE_RATE','TAX','CORPORATE_ACCOUNT','CORPORATE_ALLOCATION','MERCHANT','VALIDATION_VOUCHER','CASH_COLLECTION'));
  g('SELECT', 'ROLE_FINANCE', t_list('PARKING_SESSION','RESERVATION','MONTHLY_PERMIT','V_INVOICE_TOTAL','V_PAYMENT_TOTAL','V_ALLOCATION_QUOTA','V_REPORT_REVENUE_MONTHLY','V_REPORT_REFUNDS','V_DRAWER_EXPECTED'));
  g('SELECT', 'ROLE_FINANCE', t_list('CASH_DRAWER_SESSION'));
  EXECUTE IMMEDIATE 'GRANT UPDATE (reconciled_by_id) ON cash_drawer_session TO ROLE_FINANCE';

  -- ROLE_ANALYST: read-only on report views
  g('SELECT', 'ROLE_ANALYST', t_list('V_REPORT_OCCUPANCY_NOW','V_REPORT_REVENUE_MONTHLY','V_REPORT_REFUNDS','V_REPORT_UNPAID_VIOLATIONS','V_CAPACITY'));
END;
/
