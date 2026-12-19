# Blind expectations: Parking Lot Management System (CNC Sec 2)

Written 17 Dec 2026 by the lead reviewer before opening the ERD, model.json, mapping, normalization or SRS.

## 0. Sources and limits
- **Spec:** `specs/Project Requirments  .pdf` (5 pages, "Microsoft: Print To PDF", created 27 Sep 2026). Its text matches `DB_project_handoff/spec/Mini-Project_Specs_2026.pdf` exactly (checked with `pdftotext` and `diff`). The two files are not byte-identical (different md5), but their text is the same.
- **Lecture and lab material: none in the folder.** No lecture slides, lab sheets or the textbook are in `DB_project/`. Every "lecture rule" below comes from (a) the grading rules the team named in the review brief and (b) the standard Elmasri & Navathe method (*Fundamentals of Database Systems*, ER chapter, the ER-to-relational mapping chapter and the normalization chapter). Reviewers must call these **textbook rules, not lecture rules**, and mark any claim about "what the doctor said in lecture X" as **unverified**.
- **Blindness caveat:** the project's `CLAUDE.md` is loaded into the lead's context automatically, so the lead saw it. This file still uses only the spec and Elmasri. Anything below that goes beyond those two is marked *(domain expectation)*.

## 1. What the spec requires, quoted or close to it

### 1.1 General instructions
| # | Spec text | What it means for review |
|---|---|---|
| G1 | "The group must consist of 5 students (no less & no more) from the same Lab" | A 6-member team breaks the written rule. Any TA approval must be documented. Flag as a risk if the hard copy doesn't show it. |
| G2 | "Each group must be from the same section" | Every member must be in CNC Sec 2. The cover must show the lab. |
| G3 | "The project documents will be presented as a hard copy showing Business Requirements, Schemas, SQL coding, Screenshots from the database state." | The hard copy must contain all four. Schemas and SQL must be real, not placeholders. |
| G4 | "discussed in the lab with your TA in (Week No 14) at practical and theoretical levels" | Every member must be able to defend design choices, so text must match the diagrams. |
| G5 | "print your project documents in discussion day with cover page with a table includes your Team Leader, team members." | The cover page must have a filled table of all members and must name the leader. Blank fields are an error. |

### 1.2 Project description (Project 2, CNC Sec 2), split into required features
> "A system for managing parking facilities, spaces, vehicles, tickets, and payments in real time. It tracks available and occupied spots across multiple lots, issues entry tickets, calculates fees based on duration and vehicle type, supports reservations for premium or monthly parking, and records all payment transactions. The system also generates occupancy analytics and revenue reports to help operators optimize space utilization and pricing."

| ID | Required feature (from the description) | Must appear in |
|---|---|---|
| F1 | Manage parking **facilities** (lots), and **multiple lots** | SRS FR, ERD entity, table |
| F2 | Manage **spaces** (spots) and their **available/occupied** state, in real time | SRS FR, ERD, table + a way to get current status |
| F3 | Manage **vehicles** | SRS, ERD, table |
| F4 | **Issue entry tickets** | SRS, ERD (ticket), table |
| F5 | **Calculate fees from duration and vehicle type** | SRS rule; the data needed: entry time, exit time, vehicle type, a rate per vehicle type (tariff/rate) |
| F6 | **Reservations for premium** parking | SRS, ERD (reservation, space/zone premium category) |
| F7 | **Monthly** parking (subscription/permit) | SRS, ERD, table |
| F8 | **Record all payment transactions** | SRS, ERD (payment), table |
| F9 | **Occupancy analytics** | R4 reports, SRS reporting FRs |
| F10 | **Revenue reports** | R4 reports, SRS reporting FRs |
| F11 | Help **operators** optimize space use and **pricing** | operator as a stakeholder; pricing must be data (rates), not hard-coded |

Every feature F1–F11 must be traceable SRS → ERD → table → (for F9/F10) report.

### 1.3 Deliverables
| Req | Spec text | Acceptance test |
|---|---|---|
| **R1** | "Business and System Requirements Specification"; "Define Stakeholder and their Requirements" | Separate business requirements and system requirements (functional + non-functional). A stakeholder list, with each stakeholder's own requirements. Requirements must be specific and testable, not vague. No contradictions with the ERD. |
| **R2** | "Design your ERD for your System according to the Functional requirements"; "Deliver your ERD as a A3 hard copy" | The ERD must follow from the FRs: every data-bearing FR has entities/relationships, and every entity traces to an FR. It must be printed on **A3**. Whether more than one A3 page is allowed is **not stated**, so it's a TA question. |
| **R3** | "Design your DB schema"; "Document all of your data dictionary" | Relational schema (tables, columns, PK, FK, constraints). A data dictionary covering **all** tables and columns: name, type, size, null, key, default, constraint, description. |
| **R4** | "Make Different Reports using Select Queries DQL. Define and print them and add screenshot of the output"; "Print their corresponding Relational Algebra"; "Use Aggregate, Set Operators, Conditions, Joins, ……..etc." | Several different reports. Each one has a definition (purpose), the SQL, the RA expression and an output screenshot. Together they use aggregates, set operators (UNION / INTERSECT / MINUS), conditions (WHERE/HAVING) and joins. "etc." suggests subqueries, GROUP BY/HAVING, EXISTS and division too. |
| **Bonus** | GUI "to include the ALL DML statements"; "enhance your GUI or DB as your system required"; "Make some views and Synonyms"; "Apply user control to your DB"; "(Marks on all the following – Not ANY)" | Bonus is marked on **all** four items together, not any single one. GUI must cover INSERT, UPDATE and DELETE (and SELECT). Views + synonyms. User control = users/roles with GRANT/REVOKE. |

Note: the spec lists the bonus twice. The first version says the GUI must include "ALL DML statements"; the second just says "a GUI implementation". Treat the stricter one (all DML) as the bar.

## 2. Grading rules (from the brief, interpreted by Elmasri)

### 2.1 ERD notation: Chen/Elmasri with 1/N ratios and double lines
- Entity = rectangle. **Weak entity = double rectangle**, with a **double-diamond identifying relationship** and a **total (double-line) participation** of the weak entity in it.
- Relationship = diamond. Cardinality ratio written as **1, N or M** next to the edges (1:1, 1:N, M:N). The ratio label sits on the side of the *other* entity, as in Elmasri: in EMPLOYEE –N– WORKS_FOR –1– DEPARTMENT, "N" is beside EMPLOYEE.
- **Total participation = double line**, partial = single line. Participation must match the FR text ("every ticket belongs to exactly one session" is total, and so on).
- Attributes = ovals. **Key attribute underlined.** **Partial key of a weak entity: dashed underline.** **Multivalued = double oval.** **Derived = dashed oval.** **Composite** = oval with child ovals.
- Attributes of a relationship go on the diamond (for example M:N attributes).
- **Recursive relationships need role names.**
- Specialization/generalization (EER): circle with d/o, a double line for total specialization, the subset symbol on the subclass lines. If EER is used, it must be drawn in the right notation.
- **FKs must NOT be drawn as attributes in a conceptual ERD**, since the relationship carries them. A FK drawn as an attribute is an error.
- Mixing notations (crow's foot or (min,max) together with 1/N) is an error. One notation throughout.
- Every relationship must have its ratio and participation on **both** sides.
- No entity may be left unconnected.

### 2.2 Mapping: Elmasri's ER-to-relational algorithm (steps 1–7, plus 8–9 for EER)
1. **Strong entity** → relation with all simple attributes (composite → its parts). Choose a key as PK; other keys become UNIQUE.
2. **Weak entity** → relation with its attributes + the **owner's PK as FK**; PK = **owner PK + partial key**. ON DELETE CASCADE is typical.
3. **Binary 1:1** → foreign-key approach (FK in the total-participation side, UNIQUE), merged relation (both total), or cross-reference.
4. **Binary 1:N** → FK on the **N side** referencing the 1 side. Relationship attributes go on the N side.
5. **Binary M:N** → **new relation**; PK = combination of both FKs (+ an attribute if needed); relationship attributes go here.
6. **Multivalued attribute** → new relation (owner PK FK + the value); PK = both.
7. **N-ary (n>2)** → new relation with FKs to all participants; PK is decided by the cardinalities.
8. Specialization → option 8A (superclass + subclass tables, subclass PK = FK to the superclass), 8B, 8C or 8D. The choice must suit disjoint/overlapping and total/partial.
9. Union types (categories) → surrogate key.

Checks: every entity, relationship and attribute in the ERD appears in the schema. Nothing appears in the schema that isn't in the ERD (except surrogate keys, if explained). **Derived attributes are not stored** (or the storage is justified). Every FK points to an existing PK/UNIQUE, with the right type. Total participation on the FK side → NOT NULL.

### 2.3 Normalization to 3NF
- **1NF:** atomic values; no multivalued or repeating groups (phone1, phone2...); no composite stored as one column if parts are queried.
- **2NF:** no **partial dependency** of a non-prime attribute on part of a **composite** key. This matters only for tables with composite keys.
- **3NF:** no **transitive dependency** of a non-prime attribute on the key through another non-prime attribute (X→A where X isn't a superkey and A isn't prime).
- Each table needs its FDs listed. Worked examples of 1NF→2NF→3NF should appear in the document.
- **Redundant stored values** (a total stored next to its lines, a price that can be looked up) must be either removed or justified as a historical snapshot. Note: a snapshot like price-at-time-of-sale is *not* a 3NF violation, because it depends on the transaction key.

### 2.4 Keys and constraints (R3)
- PK on every table. FKs with an explicit referenced key and ON DELETE policy. UNIQUE for candidate keys. CHECK for domain rules (status in (...), amount ≥ 0, exit_time > entry_time). NOT NULL for total participation and required data. DEFAULT where sensible.
- Oracle identifiers ≤ 30 chars (Oracle Free 23ai allows 128, but the course textbook style and older SQL Developer setups assume 30). No reserved words as names.
- Exclusive-or rules (exactly one of A/B) → CHECK constraint.

## 3. Entities a parking lot system should need *(domain expectation)*

Must-haves (missing = error):

| Entity | Why (feature) | Key attributes expected |
|---|---|---|
| PARKING_LOT (facility) | F1 | id, name, address/city, total capacity (derived or stored with reason), operating hours |
| LEVEL / FLOOR and/or ZONE / SECTION | F2 structure, premium area (F6) | id, lot, name/number |
| PARKING_SPACE (spot) | F2 | lot/level/zone, space number (partial key if weak), space type (compact/large/EV/disabled/premium), status |
| VEHICLE | F3 | plate number (natural key), vehicle type, make/model/colour |
| VEHICLE_TYPE (or a domain) | F5: fee by vehicle type | type name, rate link |
| CUSTOMER / DRIVER | owner of the vehicle, the person who reserves and pays | id, name, phone(s) (multivalued?), email |
| TICKET (entry ticket) | F4 | ticket no, issue time, entry gate |
| PARKING_SESSION / ENTRY–EXIT record | F2, F5: duration | entry time, exit time, space, vehicle; duration and fee are **derived** or stored as snapshots |
| RATE / TARIFF | F5, F11: pricing per vehicle type (and maybe per lot/zone/time) | vehicle type, lot/zone, rate per hour, valid from/to |
| RESERVATION | F6 | customer, vehicle, space/zone, start/end, status |
| MONTHLY_PERMIT / SUBSCRIPTION | F7 | customer, vehicle(s), lot, start/end, price |
| PAYMENT / TRANSACTION | F8 | amount, method, time, what it pays for (session / reservation / permit) → **exclusive arc**, a likely XOR CHECK |
| EMPLOYEE / ATTENDANT / OPERATOR | F11, issuing tickets, staff users | id, name, role, lot |
| GATE / ENTRY_POINT (optional but likely) | ticket issuing | lot, gate type |

Likely nice-to-haves (missing = not an error; **present but unjustified by the FRs = a risk**, since every entity must trace to an FR): discount/promo, penalty/violation, lost ticket, EV charging, devices/sensors/cameras, invoice, refund, shift, operator company, city/country, currency/exchange rate, holiday pricing, amenities, valet, audit log, user accounts.

**Scope warning:** a schema far larger than the spec needs (for example 70+ tables) is not wrong in itself. But every entity must (a) trace to a written FR, (b) be drawn correctly, (c) be mapped and normalized, and (d) be defendable by the member who owns it. Pointless entities (no FR, no report uses them, no relationship carries meaning) should be flagged.

## 4. Consistency expectations across parts
- Counts (entities, tables, columns, relationships, derived attributes) must agree between the SRS, the ERD, the mapping report and model.json.
- The notation described in the SRS/notes must match the notation actually drawn.
- Every SRS FR with data must reach the ERD. Every ERD element must reach the mapping. Every mapped table must appear in normalization.
- Dates, version numbers and cover fields must be current and filled in.
- Stale text (an old notation such as "(min, max)", an old table count such as "74 tables", "still pending" decisions) is an error in a printed document.

## 5. Open points to flag to the TA (spec is silent)
1. Team size 6 against the written "5 (no less & no more)". Does the approval need to be shown on the cover?
2. Is a multi-page A3 ERD acceptable, or does "an A3 hard copy" mean one sheet?
3. How many R4 reports are expected (the spec says only "different reports")?
4. Does the lab's mapping rule (if any) require a separate table for optional 1:N, or is a nullable FK fine? (Elmasri step 4 uses the FK approach; a cross-reference relation is only an alternative.)
5. Does "ALL DML" in the bonus mean on every table, or across the system?
