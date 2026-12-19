# Bonus rules (GUI with all DML, enhancements, views and synonyms, user control)

Sources: the spec; Lecture #01 syllabus; Lecture #02 (three-schema, VDL, DBA); Lecture #08 (schema, view, catalog, "Data Control"); Lab 1 (security and access); Lecture #09 and Lab 7 (DML). Page numbers are PDF pages.
**The course covers these topics only at the concept level.** No lecture or lab gives the syntax for CREATE VIEW, CREATE SYNONYM, CREATE USER/ROLE or GRANT/REVOKE. The Oracle syntax in §5 is **not from the course**.

## 1. What the spec asks
- "Make A GUI implementation for your system to include the **ALL DML** statements."
- "You were asked to enhance your GUI or DB as your system required."
- "Make some views and Synonyms."
- "Apply user control to your DB."
- "#Bonus (Marks on all the following – **Not ANY**)": the marks are for all four items together.
- The L1 syllabus lists "**Forms / Reports / Menus Implementation**" as a course topic, which is the GUI.

## 2. Views (L8 "View in SQL"; L2 three-schema and VDL)
- "Views are stored within a schema as database objects, just like tables, indexes, and stored procedures."
- "A view is essentially a **virtual table** that provides a way to look at data stored in one or more tables through a stored query. It **does not hold data** itself, but rather a SELECT statement that is executed whenever the view is accessed."
- L2: views form the **external schema** ("customized views for different user groups", "only the data relevant to each user (hides the rest)", "derived/virtual data computed from the conceptual level"). VDL is used for "creating virtual tables (views) to present specific subsets of data to different users" and "simplifying complex queries by creating predefined views".
- So a good view set is: (a) one view per user group that hides the columns that group shouldn't see; (b) views that compute **derived attributes** that aren't stored (session duration, invoice total, current state); (c) views that pre-join complex reports.

## 3. User control (L8 "Key Features"; L8 "Why Schema?"; L2 DBA; Lab 1)
- "**Data Control**: SQL includes commands for controlling access to data, setting permissions, and managing user privileges."
- "**Security**: Permissions can be set on a schema level, granting or denying access to groups of related objects."
- DBA: "Responsible for **authorizing access** to the database."
- Lab 1, "Security & Access": "Who should have access to the system? Do we need **roles (admin, user, manager)**?"
- Advantage of a DBMS (L1): "Access controls ensure only authorized users can view or modify data."
- So: define the roles from the R1 stakeholders, grant each role only what it needs (least privilege), give it access through views where columns must be hidden, and show a REVOKE.

## 4. GUI with all DML (L9 p46–p52; Lab 7)
- INSERT, UPDATE and DELETE must all be reachable from the GUI, and SELECT is needed for the lists and reports.
- Constraint violations (L4 p37–p39) should reach the user as readable messages: duplicate key, missing parent row, NULL in a required column, CHECK failure.
- "Enhance as your system required": for example search and filter (LIKE, BETWEEN), reports (the R4 queries) and role-based screens (the login decides what the user sees).

## 5. Oracle syntax (not from the course; check in Oracle Database Free)
```sql
-- Views
CREATE OR REPLACE VIEW v_name AS SELECT ...;          -- add WITH READ ONLY for a read-only view
-- Synonyms
CREATE SYNONYM short_name FOR owner.table_or_view;    -- private
CREATE PUBLIC SYNONYM short_name FOR owner.object;    -- needs the CREATE PUBLIC SYNONYM privilege
-- Users, roles, privileges
CREATE ROLE role_name;
GRANT SELECT, INSERT, UPDATE ON owner.table TO role_name;
GRANT SELECT ON owner.v_name TO role_name;
GRANT role_name TO user_name;
REVOKE UPDATE ON owner.table FROM role_name;
CREATE USER user_name IDENTIFIED BY "password";       -- in Oracle Free 23ai: inside the PDB (FREEPDB1)
GRANT CREATE SESSION TO user_name;
```

## 6. Bonus checklist
1. GUI: INSERT, UPDATE, DELETE and SELECT on the core tables, with constraint errors shown clearly.
2. Views: per-role views that hide columns, views for derived attributes, and report views. Each one with its purpose.
3. Synonyms: for the views and tables the roles use, so users don't need the owner prefix.
4. User control: roles from the R1 stakeholders, GRANTs (least privilege), a REVOKE demo, test users. Screenshots of a denied action.
5. An "enhancement" stated and justified.
