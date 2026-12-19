# ERD rules (R2), from the course material

Sources: Lecture #03 "Entity Relationship Modeling and Design" (L3), Tutorial On ERD, Lab 4 pages 7–12 and 29, Assignment #01, Lab 1. Page numbers are PDF pages. All of these follow Elmasri & Navathe chapter 3.
**Not in any lecture or lab: EER (specialization/generalization, the circle with d/o, subclasses, union types).** See §9.

## 1. Basic concepts (L3 p6–p16)
- **Entity**: "A real-world object or concept that can be uniquely identified" (Student, Course, Employee).
- **Attribute**: a property that describes an entity.
- **Attribute types** (L3 p7–p14):
  - simple (atomic) vs **composite** (Name → First + Last)
  - single-valued vs **multivalued** (Phone numbers)
  - stored vs **derived** (Age derived from Date of Birth)
  - **key attribute**: uniquely identifies each entity instance (Student ID)
- **Value set (domain)**: the data type, format and range of valid values (Age 0–120; Grade {A..F}) (L3 p16).
- An entity can have **more than one key attribute**, and each one is underlined. In L3 p15 (Elmasri Fig 3.7) CAR has two keys, both underlined: Registration (composite: Number, State) and Vehicle_id.

## 2. Notation (L3 p14 and p35 = Elmasri Fig 3.14; Lab 4 p7–p12)
| Concept | Symbol |
|---|---|
| Entity | rectangle |
| **Weak entity** | **double rectangle** |
| Relationship | diamond |
| **Identifying relationship** | **double diamond** |
| Attribute | oval |
| **Key attribute** | oval with the name **underlined** |
| **Partial key** of a weak entity | name underlined with a **dashed** line (Elmasri; Lab 4 p12 underlines Dependent_Name) |
| **Multivalued attribute** | **double oval** |
| **Composite attribute** | oval with its component ovals attached to it |
| **Derived attribute** | **dashed oval** |
| **Total participation** of E2 in R | **double line** between E2 and R |
| Cardinality ratio 1:N for E1:E2 in R | "1" and "N" written on the lines |
| Structural constraint (min, max) | (min,max) written on the line of E in R (the alternative notation, §6) |

L3 p14 shows the same symbols on one picture: Employee_ID is the underlined key, Years_Employed is a dashed (derived) oval, Skill is a double (multivalued) oval.

## 3. Relationships (L3 p18–p25)
- **Relationship**: an association between two or more entities. A **relationship type** is the set of similar relationships (ENROLLS_IN(Student, Course)). A **relationship instance** is one association (Ahmed enrolls in Database).
- **Degree**: unary (1 entity type), binary (2), ternary (3).
- **A ternary is not the same as three binaries.** L3 p20 (Elmasri Fig 3.17): SUPPLY(SUPPLIER, PROJECT, PART) with Quantity, against SUPPLIES, CAN_SUPPLY and USES. Use a ternary when the fact needs all three at once.
- **Role**: the function of an entity in a relationship (Supervisor, Subordinate).
- **Constraints on relationship types** (L3 p22), also called ratio constraints:
  - **Cardinality ratio**, which gives the *maximum* participation: 1:1, 1:N or N:1, M:N.
  - **Existence dependency constraint**, which gives the *minimum* participation (also called the participation constraint):
    - zero = optional participation, not existence-dependent;
    - one or more = mandatory participation, existence-dependent.
- Instance diagrams: 1:1 MANAGES (p23), N:1 WORKS_FOR (p24), M:N WORKS_ON (p25).

### Where the 1/N labels go (Elmasri convention, L3 p37 = Fig 3.2)
EMPLOYEE —**N**— WORKS_FOR —**1**— DEPARTMENT. The "N" sits on the EMPLOYEE side and the "1" on the DEPARTMENT side. Read it as "one department has N employees". The label next to an entity is the maximum number of that entity related to *one* instance of the other side.
Other examples in the same figure:
- MANAGES 1:1;
- CONTROLS DEPARTMENT 1 : N PROJECT;
- WORKS_ON EMPLOYEE M : N PROJECT, with the attribute Hours;
- SUPERVISION, with Supervisor 1 and Supervisee N;
- DEPENDENTS_OF EMPLOYEE 1 : N DEPENDENT.

## 4. Participation (L3 p26–p27)
- **Total participation**: "Every instance of the entity must participate in the relationship" → **double line** between the entity and the relationship. Example: every student must enroll in at least one course.
- **Partial participation**: "Only some instances of the entity participate" → **single line**. Example: some employees are on leave, so EMPLOYEE is partial in Assigned_To.
- Decide participation separately for each side of each relationship, from the requirements.

## 5. Recursive relationships (L3 p28–p30)
- A relationship between the **same entity type in distinct roles** (also called self-referencing). Example: SUPERVISION, where EMPLOYEE takes part twice, as supervisor (boss) and as supervisee (subordinate).
- Each instance relates two distinct EMPLOYEE entities.
- **"In ER diagram, need to display role names to distinguish participations."** (L3 p29) Role names are required on recursive relationships, and each one must sit on its own line.

## 6. Attributes of a relationship; (min, max) (L3 p31–p32)
- Relationship types can have attributes, drawn on the **diamond**. Examples: Hours on WORKS_ON (M:N), Start_date on MANAGES (1:1) (Fig 3.15 and 3.2).
- **(min, max) notation is taught as an "Alternative"** (L3 p32):
  - it is specified on each participation of E in R;
  - e in E takes part in at least min and at most max instances of R;
  - default (no constraint): min = 0, max = n;
  - rules: min ≤ max, min ≥ 0, max ≥ 1.
  - Examples: EMPLOYEE (0,1) and DEPARTMENT (1,1) in MANAGES; EMPLOYEE (1,1) and DEPARTMENT (0,n) in WORKS_FOR.
  - **Careful:** (min,max) is written next to the entity it describes, so it reads the opposite way from the 1/N labels.
- The summary slide (p35) shows both notations. **Pick one and use it throughout.** Mixing them on one diagram is wrong.

## 7. Weak entity types (L3 p33–p34; Lab 4 p11–p12)
- "An entity that **does not have a key attribute** and that is identification-dependent on another entity type."
- A weak entity **must participate in an identifying relationship type with an owner (identifying) entity type**, so it has **total participation** (double line) in it.
- A weak entity is identified by the combination of:
  - a **partial key** of the weak entity type, and
  - the particular owner entity it is related to through the identifying relationship.
- Example: DEPENDENT is identified by the dependent's first name **and** the EMPLOYEE they belong to. Name is the partial key, DEPENDENT is weak, EMPLOYEE is the owner, and DEPENDENT_OF is the identifying relationship.
- Drawing: double rectangle, double diamond, double line on the weak side, partial key with a dashed underline.
- What the definition implies: an entity type that **has** its own key attribute is not weak.

## 8. Turning requirements into the ERD (L3 p17, p21, p36; Tutorial On ERD; Lab 1)
L3 shows the COMPANY requirements with the words that decide each construct in red:
| Requirement wording | ERD construct |
|---|---|
| "a department may have **several locations**" | multivalued attribute Locations (double oval) |
| "**The start date of the department manager** must be stored" | attribute of the 1:1 relationship MANAGES |
| "each project ... located at **a single location**" | single-valued attribute |
| "DB will keep track of **the number of hours per week** that an employee currently works on each project" | attribute Hours on the M:N WORKS_ON |
| "keep track of **the direct supervisor of each employee**" | recursive 1:N SUPERVISION with role names |
| "Each employee may have several dependents ... name, sex, birthdate, relationship" | weak entity DEPENDENT |
| "Number_of_employees" | derived attribute (dashed oval) on DEPARTMENT |

Tutorial habits the TA uses:
- "**DON'T ASSUME EXTRA ATTRIBUTES**": draw only what the requirements state.
- Phrases decide constraints:
  - "each X belongs to exactly one Y" → total participation and max 1;
  - "can hold several" → N;
  - "Every patient has a primary doctor" → total;
  - "Every doctor has at least one patient" → total on the other side;
  - "There must always be a supervisor for each contract" → total.
- "identified by ... from among the products of that company" → weak entity whose partial key is the trade name (Tutorial Ex. 3, DRUG).
- Relationship attributes: price per pharmacy–drug (M:N attribute), prescription date and quantity (on a ternary or M:N).

Lab 1 lists the questions to ask before drawing:
- general purpose;
- data to store (entities and attributes);
- relationships ("Can a book have multiple authors?");
- processes;
- constraints ("max 5 books");
- security and access (roles).

## 9. Outside the course material (flag in the TA discussion)
- **Specialization / generalization (EER, Elmasri ch. 4)** is in no lecture, lab or tutorial. Assignment #01 Q1 (technicians and traffic controllers as kinds of employee) is the only place it implicitly comes up. If the ERD uses it, draw it in Elmasri ch. 4 notation:
  - superclass → circle with **d** (disjoint) or **o** (overlapping);
  - **double line** from the superclass to the circle for **total** specialization, single line for partial;
  - a subset mark (⊂) on each subclass line;
  - the defining attribute written on the line, if the specialization is attribute-defined.
  - Expect the TA to ask why it's there and how it's mapped. The mapping file covers it (Elmasri step 8, also not taught).
- **Exclusive arcs / union types (categories)**: not taught. A CHECK constraint in the schema is the course-consistent way to state an "exactly one of" rule.
- **Several A3 pages for one ERD**: not addressed. The spec says "Deliver your ERD as a A3 hard copy".

## 10. ERD checklist (derived from the rules above)
1. Every entity has an underlined key, or is weak with a dashed partial key, a double rectangle, a double diamond and total participation.
2. Every relationship has a ratio (1/N/M) on both sides and a participation line style (single or double) on both sides.
3. Every recursive relationship has a role name on each line.
4. Multivalued attributes are double ovals, derived attributes are dashed ovals, and composites have their component ovals.
5. Relationship attributes sit on the diamond, not on an entity.
6. FKs are not drawn as attributes. The conceptual ERD has no FKs; they appear only in the mapping (L5 and Lab 4 add them when mapping).
7. One notation throughout. 1/N is the main one; (min,max) is "alternative".
8. Every construct traces to a sentence in the requirements, and no extra attributes are assumed.
