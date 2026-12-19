# Course rules: index (read this instead of the lectures)

Extracted on 17 Dec 2026 from every file in the course lecture and lab folder: 10 lectures, 7 lab files, the ERD tutorial, the normalization exercise sheet and Assignment #01. Image-only slides were read as rendered pages, not just as text. Each rule cites its source as **L#** (Lecture #) or **Lab#**, with the PDF page number.

| Part | File | Main sources |
|---|---|---|
| R1 requirements, stakeholders | [requirements.md](requirements.md) | L1 p36–39, L2, Lab 1 |
| R2 ERD | [erd.md](erd.md) | L3, Tutorial On ERD, Lab 4 p7–12 |
| R3 mapping (ER → tables) | [mapping.md](mapping.md) | **Lab 4**, L5 |
| R3 normalization | [normalization.md](normalization.md) | L6, **L7 (answer format)**, Lab 5, Exercise, Assignment Q6–Q8 |
| R3 schema, constraints, DDL, data dictionary | [schema_constraints.md](schema_constraints.md) | L4, L8, Lab 7 |
| R4 SQL (DQL) and DML | [sql.md](sql.md) | L8, L9, Lab 7, Lab 8 |
| R4 relational algebra | [relational_algebra.md](relational_algebra.md) | L10, labs/Relational_Algebra.pdf, RA tutorial |
| Bonus (GUI, views, synonyms, users) | [bonus.md](bonus.md) | L1, L2, L8, Lab 1 (concepts only) |

## What the course does NOT teach (Elmasri or Oracle rules are used there, and say so)
- **EER: specialization/generalization and union types**, and how to map them (Elmasri steps 8–9).
- **INTERSECT / MINUS in SQL** (only ∩ and − in RA), **NOT EXISTS**, general subqueries, top-N.
- **CREATE VIEW / SYNONYM / USER / ROLE, GRANT / REVOKE syntax**, triggers, sequences.
- **Sorting in RA** (no τ).
- **An SRS template or data-dictionary template.**
- **Oracle specifics.** The slides use MySQL and SQL Server syntax; ON UPDATE CASCADE and SET DEFAULT don't exist in Oracle.

## Where the course material disagrees with itself
1. **Optional 1:N.** Lab 4 p19, "Many is Optional": **3 tables** (a separate relation, PK = the N side's PK). Lecture 5 p16: FK on the "many" side, with no condition.
2. **Both-optional 1:1.** Lab 4 p16: **a third table**. Lecture 5 p14: FK in **either** table.
3. **Both-mandatory 1:1.** Lab 4 p14: **merge into one table**. Lecture 5 p14: FK in either table.
4. **Step numbering.** Lab 4: 1 regular, 2 weak, 3 1:1, 4 1:N, 5 M:N, **6 n-ary, 7 unary** (multivalued, composite and derived are inside step 1). Lecture 5: five headings. Elmasri: 6 = multivalued, 7 = n-ary.
5. **2NF definition.** L6 p35 says "prime = member of the primary key" and p34 "fully dependent on the primary key". L6 p28 and p37 give the general one ("some candidate key", "every key").

## How the lectures change review/report.md (17 Dec review)
| Review item | What the lectures show | Effect |
|---|---|---|
| **V-16** (R3 report numbers the mapping steps "6 n-ary, 7 unary" and gives multivalued no number) | Lab 4 p5 uses **exactly** this numbering, and puts multivalued, composite and derived under step 1 (p8–p10) | **Reject.** The report follows the lab. Change the citation from "Elmasri" to "Lab 4" if needed |
| **V-89** (lecture and lab citations unverified) | "Lab 4: both sides partial → separate relation" is true (Lab 4 p16, and p19 for 1:N). "Lecture 5 uses a nullable FK" is true for 1:N (L5 p16; Super_ssn, L5 p18). "Normalization to 3NF (Lecture 7)": the **definitions are in Lecture 6**; Lecture 7 only has exercises. "Fig 3.2" is the COMPANY ERD (L3 p37, L10 p46) | **Mostly verified.** Cite Lecture 6 for the 3NF definitions |
| **New, Medium (L-01):** optional 1:N and both-optional 1:1 mapped with a nullable FK | Lab 4 p16 and p19 require a third table. The R3 report already chooses the nullable FK on purpose (p3: "Lab 4 allows a third table"; p4: "We use the nullable FK, because a third table would add 30 tables...") | The defence is printed but thin. Cite L5 p14 and p16 plus Elmasri step 4, and acknowledge the lab's NULL-avoidance reason (L6 Guideline 3). Keep TA question 7 |
| **V-61** (no ON DELETE policy; was Low) | L4 p38: "One of the above options must be specified during database design **for each foreign key constraint**" | **Raise to Medium.** Every FK in the DDL needs RESTRICT/CASCADE/SET NULL, with the reason |
| **V-09** (SUPERVISES role labels can't be read) | L3 p29: "In ER diagram, need to display role names to distinguish participations" | **Confirmed** as a lecture rule |
| **V-29** (natural keys not underlined) | L3 p15: CAR has **two** key attributes, both underlined (Registration, Vehicle_id) | **Confirmed.** Underline the single-attribute candidate keys too |
| **V-01** (DEVICE specialization drawn broken) | EER isn't taught at all | Still an error. The TA may also ask why EER is used: keep it, drawn correctly, citing Elmasri ch. 4 |
| **V-33** (weak vs strong unclear) | L3 p33: weak = "an entity that **does not have a key attribute**" | The rule exists: an entity with its own key is strong. State this rule in the R3 report |
| **V-05 / V-12** (3NF reason; is_24h) | L6 Table 14.1: the 2NF test applies only to multi-attribute PKs. The 3NF test is "no nonkey attribute functionally determined by another nonkey attribute" | **Confirmed.** "Single-column key" proves 2NF only |
| **V-27, V-69, V-70, TA question 8** (snapshots and cached values) | Lab 1's model answers store "Price at Order Time — snapshot" and "Total Price — persisted at booking time". Assignment Q6.7 asks when you would *deliberately* violate 3NF | Snapshots are course-approved. Cached columns (space_status) must be presented as **deliberate denormalization**, with its trade-off, not as 3NF |
| **V-50** (top-N report has no RA) | L10 and the RA lab have no sort or top-N operator | **Confirmed** |
| **TA questions 4–5** (surrogate keys; history tables with their own id) | Lab 1's model answers use "system-generated" IDs and say an association table's own ID is "optional; the composite ... can also be used" | Partly answered: the lab accepts both |
| **TA question 11** (RA operators) | Outer joins ⟕⟖⟗ and ℱ grouping are in the course (RA lab, L10). τ is not | Partly answered |
| **New, Low:** normalization presentation | L7, the Exercise sheet and Assignment Q8 show the expected format: FDs/dependency diagram → each NF with "not prime ... dependent on ... prime" wording → divided relations → "final relations" | Make the R3 report's worked examples follow this format |
