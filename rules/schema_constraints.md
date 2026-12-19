# Relational schema, constraints and DDL rules (R3), from the course material

Sources: **Lecture #04 "The Relational Data Model and Relational Database Constraints"** (L4, = Elmasri ch. 5), **Lecture #08 "SQL"** (L8: schema, view, catalog, CREATE TABLE and constraints), Lab 7 (DDL revision), Lecture #01–02 (catalog and metadata). Page numbers are PDF pages.
Oracle-specific notes in §7 are **not from the course** (the course slides use MySQL and SQL Server syntax). They're marked as such.

## 1. Relational model terms (L4 p12–p19)
- Relation schema R(A1, ..., An): R is the relation name, Ai are attributes, and each attribute has a **domain** (for example, Cust-id is a 6-digit number).
- A tuple is an ordered list of values, each from its attribute's domain. A relation (state) r(R) is a **set** of tuples, so there are no duplicate rows and the tuples have no order.
- **All values are atomic.** A special **NULL** stands for unknown, unavailable or inapplicable.
- Informal → formal terms: Table = Relation, Column = Attribute, all possible column values = Domain, Row = Tuple, Table definition = Schema of a relation, Populated table = State of the relation.

## 2. Constraint categories (L4 p20–p21, p34)
1. **Inherent (implicit)**: built into the model (for example, a list isn't allowed as a value).
2. **Schema-based (explicit)**: expressed in the schema:
   - **key** constraints;
   - **entity integrity**;
   - **referential integrity**;
   - **domain** (every value comes from its attribute's domain, or is NULL if allowed).
3. **Application-based (semantic)**: "beyond the expressive power of the model and must be specified and enforced by the application programs". Example: "the max. no. of hours per employee for all projects he or she works on is 56 hrs per week". In practice these are triggers or application code. Say which.

## 3. Keys and integrity (L4 p22–p31)
- Superkey, key (minimal superkey), candidate keys. "If a relation has several candidate keys, one is chosen arbitrarily to be the primary key. **The primary key attributes are underlined.**" General rule: "Choose as primary key the smallest of the candidate keys (in terms of size)", although the choice is sometimes subjective. CAR(State, Reg#, <u>SerialNo</u>, Make, Model, Year) has keys {State, Reg#} and {SerialNo}.
- **Entity integrity**: no PK attribute may be NULL, including any part of a composite PK. Other attributes may also be declared NOT NULL.
- **Referential integrity**: involves two relations, the referencing one (R1 with FK) and the referenced one (R2 with PK). t1[FK] must either **(1) equal an existing PK value in R2, or (2) be NULL**. "**In case (2), the FK in R1 should not be a part of its own primary key.**" It's drawn as a directed arc from R1.FK to R2.

## 4. Update operations and violations (L4 p35–p39; Assignment Q6.5)
- INSERT can violate domain, key, referential integrity (FK value not present) and entity integrity (NULL PK).
- DELETE can violate **only referential integrity**: deleting a PK value that other tuples still reference.
- UPDATE can violate domain and NOT NULL.
  - Updating a PK is like a DELETE then an INSERT.
  - Updating an FK can violate referential integrity.
  - Updating an ordinary attribute can only violate domain constraints.
- Actions on a violation:
  - cancel the operation (**RESTRICT/REJECT**);
  - perform it but inform the user;
  - trigger corrective updates (**CASCADE**, **SET NULL**);
  - run a user-specified error-correction routine.
- **"One of the above options must be specified during database design for each foreign key constraint."** (L4 p38) Every FK in the DDL needs an explicit ON DELETE choice, with its reason in the data dictionary.

## 5. CREATE TABLE constraints taught (L8 p19–p31)
| # | Constraint | What the slide says | Example on the slide |
|---|---|---|---|
| 1 | PRIMARY KEY | unique + not null, on one or more columns | `employee_id INT PRIMARY KEY`; `PRIMARY KEY (order_id, product_id)` |
| 2 | FOREIGN KEY | links a column to another table's PK; enforces referential integrity | `FOREIGN KEY (customer_id) REFERENCES customers(customer_id)` |
| 3 | UNIQUE | values (or combinations) unique across rows; "Allows one NULL value (depending on the database system)" | `sku VARCHAR(50) UNIQUE` |
| 4 | NOT NULL | the column must have a value in every row | `first_name VARCHAR(50) NOT NULL` |
| 5 | CHECK | a condition values must meet; a **table-level CHECK can involve several columns** | `CHECK (salary > 0)`; `CHECK (job_level >= 5 OR salary <= 50000)` |
| 6 | DEFAULT | a value used when none is given on INSERT | `order_date DATE DEFAULT CURRENT_DATE`, `status VARCHAR(20) DEFAULT 'Pending'`; FK actions `ON DELETE SET DEFAULT`, `ON UPDATE SET DEFAULT` |
| 7 | CASCADE | `ON DELETE CASCADE` deletes the child rows; `ON UPDATE CASCADE` updates the child FKs | `FOREIGN KEY (DepartmentID) REFERENCES Departments(DepartmentID) ON DELETE CASCADE` |
| 8 | AUTO_INCREMENT / IDENTITY | generates a unique number per row, usually for PKs | `employee_id INT PRIMARY KEY AUTO_INCREMENT` |

**Model DDL layout (L8 p33–p35, Elmasri Fig 6.1 COMPANY):** one column per line with its type and NOT NULL, then table-level `PRIMARY KEY (...)`, `UNIQUE (...)` and `FOREIGN KEY (...) REFERENCES T(...)` lines. For example:
- `CREATE TABLE DEPARTMENT (Dname VARCHAR(15) NOT NULL, Dnumber INT NOT NULL, Mgr_ssn CHAR(9) NOT NULL, Mgr_start_date DATE, PRIMARY KEY (Dnumber), UNIQUE (Dname), FOREIGN KEY (Mgr_ssn) REFERENCES EMPLOYEE(Ssn));`
- WORKS_ON with `PRIMARY KEY (Essn, Pno)` and two FKs.
- DEPENDENT with `PRIMARY KEY (Essn, Dependent_name)`.
- The slide highlights **Super_ssn CHAR(9)** (no NOT NULL) as the recursive FK.

## 6. Other DDL taught (Lab 7; L8 p6–p12)
- `CREATE`, `ALTER TABLE t ADD col type` (Lab 7 Q2: add a UNIQUE column), `DROP TABLE`, `TRUNCATE TABLE` ("removes all records ... without deleting the table structure"; DELETE allows conditions, TRUNCATE does not).
- **Schema**: a logical container for tables, views, indexes, procedures, etc. It organizes objects, sets **permissions at schema level**, and avoids name conflicts. `CREATE SCHEMA sales;`
- **Catalog**: the metadata that describes the database's structure and objects (L8; L1 "self-describing nature ... meta data"). The spec's "data dictionary" is the document version of this catalog.

## 7. Oracle notes (not from the course; check in Oracle Database Free)
- Types: `NUMBER(p,s)` for INT/DECIMAL, `VARCHAR2(n)` for VARCHAR, `CHAR(n)`, `DATE` (holds a time too), `TIMESTAMP`.
- Oracle FKs support only **ON DELETE CASCADE** and **ON DELETE SET NULL** (the default is NO ACTION / restrict). **There is no ON UPDATE CASCADE and no ON DELETE SET DEFAULT** in Oracle. If the TA asks about the slide's ON UPDATE options, the answer is that Oracle doesn't support them and surrogate PKs never change, so there is nothing to propagate.
- AUTO_INCREMENT ↔ `GENERATED ALWAYS AS IDENTITY` (or a SEQUENCE).
- `CURRENT_DATE` and `SYSDATE` both work as defaults.
- An exclusive-or rule needs a table-level CHECK, for example `CHECK ((CASE WHEN a IS NOT NULL THEN 1 ELSE 0 END) + (CASE WHEN b IS NOT NULL THEN 1 ELSE 0 END) = 1)`.
- Oracle UNIQUE allows any number of rows where all the key columns are NULL. The slide says "one NULL ... depending on the database system".
- Rules that a CHECK can't express (across rows or tables) need a trigger, or a function-based unique index for "at most one X per Y". In L4's terms these are semantic constraints (§2).

## 8. Data dictionary (spec R3: "Document all of your data dictionary")
The course doesn't give a template. A complete entry per column, built from the constraint list above, has:
- table, column, data type and size;
- PK/FK (and the referenced table.column);
- NULL / NOT NULL, UNIQUE, CHECK (domain), DEFAULT, ON DELETE action;
- description (meaning).

Per table also add: its purpose, its PK, its candidate keys, and the triggers or semantic rules that apply to it.
