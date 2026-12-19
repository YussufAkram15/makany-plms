-- PLMS 10_revoke_demo.sql (bonus): REVOKE and GRANT demonstrated on one right.  Run as PARKING.
-- 1. The manager role may change tariff-rule prices (through the scoped view):
--      GRANT UPDATE ON mgr_tariff_rule TO role_manager;     (already given by 08_roles.sql)
-- 2. Take the right away:
REVOKE UPDATE ON mgr_tariff_rule FROM role_manager;
-- 3. Now a manager who runs  UPDATE parking.mgr_tariff_rule SET price = price + 1  gets  ORA-41900: missing UPDATE privilege on "PARKING"."MGR_TARIFF_RULE"
--    (bonus/build/test_roles.py does exactly this and checks the refusal).
-- 4. Give it back:
GRANT UPDATE ON mgr_tariff_rule TO role_manager;
