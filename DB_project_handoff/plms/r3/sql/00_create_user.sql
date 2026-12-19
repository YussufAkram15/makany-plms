-- 00_create_user.sql: run once as SYSTEM, connected to the pluggable database FREEPDB1.
-- It creates the PARKING schema that owns every PLMS table (decision D7).
-- Choose your own password when SQL*Plus / SQLcl asks. Do not share it in chat or in files.
-- Oracle Free (lite) has no USERS tablespace; create it if it is missing (ignore ORA-01543 if it exists).
-- Check the datafile folder first:  SELECT file_name FROM dba_data_files;
CREATE TABLESPACE users DATAFILE '/opt/oracle/oradata/FREE/FREEPDB1/users01.dbf' SIZE 200M AUTOEXTEND ON NEXT 50M MAXSIZE 2G;
ACCEPT parking_pwd CHAR PROMPT 'Choose a password for the PARKING user: ' HIDE
-- CREATE ANY CONTEXT is used by the secure login package (bonus/sql/06_audit.sql)
CREATE USER parking IDENTIFIED BY "&parking_pwd" DEFAULT TABLESPACE users QUOTA UNLIMITED ON users;
GRANT CREATE SESSION, CREATE TABLE, CREATE VIEW, CREATE SEQUENCE, CREATE TRIGGER,
      CREATE PROCEDURE, CREATE SYNONYM, CREATE ROLE, CREATE JOB TO parking;
GRANT CREATE ANY CONTEXT TO parking;
