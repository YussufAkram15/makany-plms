-- 90_drop_all.sql: remove every PLMS object from the PARKING schema (tables, routines, job). Used to rebuild from scratch.
BEGIN
  BEGIN DBMS_SCHEDULER.DROP_JOB('JOB_REFRESH_SPACE_STATUS', TRUE); EXCEPTION WHEN OTHERS THEN NULL; END;
  FOR t IN (SELECT table_name FROM user_tables) LOOP
    EXECUTE IMMEDIATE 'DROP TABLE "' || t.table_name || '" CASCADE CONSTRAINTS PURGE';
  END LOOP;
  FOR o IN (SELECT object_name, object_type FROM user_objects WHERE object_type IN ('VIEW','PACKAGE','FUNCTION','PROCEDURE','SYNONYM','SEQUENCE')) LOOP
    BEGIN EXECUTE IMMEDIATE 'DROP ' || o.object_type || ' "' || o.object_name || '"'; EXCEPTION WHEN OTHERS THEN NULL; END;
  END LOOP;
END;
/
