-- PLMS 09_users_synonyms.sql (bonus): demo users, one per role, and public synonyms for the common objects.
-- Run as SYSTEM, connected to FREEPDB1, after 08_roles.sql.  &&demo_pwd is the password of DEMO_LOGIN, the only demo user that has one; do not put it in a file.
-- (Skip the DROP USER lines the first time: ORA-01918 "user does not exist" is expected and harmless.)

BEGIN
  FOR u IN (SELECT column_value AS name FROM TABLE(sys.odcivarchar2list('DEMO_ADMIN','DEMO_MANAGER','DEMO_CASHIER','DEMO_ENFORCE','DEMO_MAINT','DEMO_FINANCE','DEMO_ANALYST','DEMO_FLOOR','DEMO_LOGIN','DEMO_CUSTOMER','DEMO_KIOSK','KIOSK_GATE'))) LOOP
    BEGIN EXECUTE IMMEDIATE 'DROP USER ' || u.name || ' CASCADE'; EXCEPTION WHEN OTHERS THEN NULL; END;
  END LOOP;
END;
/
-- the gateway first: the role users are reached through it
CREATE USER demo_login    IDENTIFIED BY "&&demo_pwd";  GRANT CREATE SESSION TO demo_login;
CREATE USER demo_admin NO AUTHENTICATION;  GRANT CREATE SESSION, ROLE_ADMIN TO demo_admin;  ALTER USER demo_admin GRANT CONNECT THROUGH demo_login;
CREATE USER demo_manager NO AUTHENTICATION;  GRANT CREATE SESSION, ROLE_MANAGER TO demo_manager;  ALTER USER demo_manager GRANT CONNECT THROUGH demo_login;
CREATE USER demo_cashier NO AUTHENTICATION;  GRANT CREATE SESSION, ROLE_CASHIER TO demo_cashier;  ALTER USER demo_cashier GRANT CONNECT THROUGH demo_login;
CREATE USER demo_enforce NO AUTHENTICATION;  GRANT CREATE SESSION, ROLE_ENFORCEMENT TO demo_enforce;  ALTER USER demo_enforce GRANT CONNECT THROUGH demo_login;
CREATE USER demo_maint NO AUTHENTICATION;  GRANT CREATE SESSION, ROLE_MAINTENANCE TO demo_maint;  ALTER USER demo_maint GRANT CONNECT THROUGH demo_login;
CREATE USER demo_finance NO AUTHENTICATION;  GRANT CREATE SESSION, ROLE_FINANCE TO demo_finance;  ALTER USER demo_finance GRANT CONNECT THROUGH demo_login;
CREATE USER demo_analyst NO AUTHENTICATION;  GRANT CREATE SESSION, ROLE_ANALYST TO demo_analyst;  ALTER USER demo_analyst GRANT CONNECT THROUGH demo_login;
CREATE USER demo_floor NO AUTHENTICATION;  GRANT CREATE SESSION, ROLE_FLOOR TO demo_floor;  ALTER USER demo_floor GRANT CONNECT THROUGH demo_login;
-- ONE Oracle password only: DEMO_LOGIN's.  The role users have no password at all (NO AUTHENTICATION): nobody can connect as DEMO_ADMIN directly.
-- The GUI connects as DEMO_LOGIN (it can only call pkg_plms.login and read V_MY_ACCOUNT), learns the account's job role, then reconnects
-- through proxy authentication as  DEMO_LOGIN[DEMO_<role>]  and signs in again there; pkg_plms.login refuses an account used from a user that is not its own;
-- a customer connects as DEMO_CUSTOMER, which can read only the "my ..." views (no role: SRS section 8)
CREATE USER demo_customer NO AUTHENTICATION;  GRANT CREATE SESSION TO demo_customer;  ALTER USER demo_customer GRANT CONNECT THROUGH demo_login;
GRANT SELECT ON parking.v_my_account TO demo_login;
-- the login package is for the people who sign in, not for everybody: the gateway, the role users and the customer (never the kiosk)
BEGIN
  FOR u IN (SELECT column_value AS name FROM TABLE(sys.odcivarchar2list('DEMO_LOGIN','DEMO_ADMIN','DEMO_MANAGER','DEMO_CASHIER','DEMO_ENFORCE','DEMO_MAINT','DEMO_FINANCE','DEMO_ANALYST','DEMO_FLOOR','DEMO_CUSTOMER'))) LOOP
    EXECUTE IMMEDIATE 'GRANT EXECUTE ON parking.pkg_plms TO ' || u.name;
  END LOOP;
END;
/
-- the pay-on-foot kiosk: no role and no table privilege; it can only call PKG_KIOSK and list the kiosks (12_kiosk.sql); nobody signs in at a kiosk
-- the kiosk has its OWN gateway user with its own password (&&kiosk_pwd): the kiosk machine's secret opens DEMO_KIOSK and nothing else
CREATE USER kiosk_gate IDENTIFIED BY "&&kiosk_pwd";  GRANT CREATE SESSION TO kiosk_gate;
CREATE USER demo_kiosk NO AUTHENTICATION;  GRANT CREATE SESSION TO demo_kiosk;  ALTER USER demo_kiosk GRANT CONNECT THROUGH kiosk_gate;
GRANT EXECUTE ON parking.pkg_kiosk TO demo_kiosk;
GRANT SELECT ON parking.v_kiosks TO demo_kiosk;
GRANT SELECT ON parking.v_my_reservations TO demo_customer;
GRANT SELECT ON parking.v_my_permits TO demo_customer;
GRANT SELECT ON parking.v_my_sessions TO demo_customer;

-- Public synonyms: short names that work for every user (a user still needs the privilege on the object behind the synonym).
CREATE OR REPLACE PUBLIC SYNONYM lots              FOR parking.parking_lot;
CREATE OR REPLACE PUBLIC SYNONYM spaces            FOR parking.parking_space;
CREATE OR REPLACE PUBLIC SYNONYM sessions          FOR parking.parking_session;
CREATE OR REPLACE PUBLIC SYNONYM reservations      FOR parking.reservation;
CREATE OR REPLACE PUBLIC SYNONYM permits           FOR parking.monthly_permit;
CREATE OR REPLACE PUBLIC SYNONYM payments          FOR parking.payment;
CREATE OR REPLACE PUBLIC SYNONYM vehicles          FOR parking.vehicle;
CREATE OR REPLACE PUBLIC SYNONYM customers         FOR parking.v_customer_contact;
CREATE OR REPLACE PUBLIC SYNONYM staff             FOR parking.v_employee_directory;
CREATE OR REPLACE PUBLIC SYNONYM occupancy_now     FOR parking.v_report_occupancy_now;
CREATE OR REPLACE PUBLIC SYNONYM revenue_monthly   FOR parking.v_report_revenue_monthly;
CREATE OR REPLACE PUBLIC SYNONYM refunds_report    FOR parking.v_report_refunds;
CREATE OR REPLACE PUBLIC SYNONYM unpaid_fines      FOR parking.v_report_unpaid_violations;
CREATE OR REPLACE PUBLIC SYNONYM capacity          FOR parking.v_capacity;
CREATE OR REPLACE PUBLIC SYNONYM my_reservations   FOR parking.v_my_reservations;
CREATE OR REPLACE PUBLIC SYNONYM my_permits        FOR parking.v_my_permits;
CREATE OR REPLACE PUBLIC SYNONYM my_sessions       FOR parking.v_my_sessions;
CREATE OR REPLACE PUBLIC SYNONYM missing_children  FOR parking.v_missing_children;
