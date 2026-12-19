# Normalization rules (R3), from the course material

Sources: **Lecture #06 "Basics of Functional Dependencies and Normalization"** (L6, = Elmasri ch. 14), **Lecture #07 "Table Normalization Exercises"** (L7, the model answer format), Lab 5 (the same slides as L6), "Exercise for Database Schema Normalization" (Ex), Assignment #01 Q6.6–Q6.7, Q7, Q8, Lab 1. Page numbers are PDF pages.

## 1. Informal design guidelines (L6 p5–p16)
- **Guideline 1 (clear semantics):** each tuple represents one entity or relationship instance.
  - Don't mix attributes of different entities in one relation.
  - "**Only foreign keys should be used to refer to other entities.**"
  - Keep entity and relationship attributes apart as much as possible.
  - Bottom line: a schema that's easy to explain relation by relation.
- **Guideline 2 (no anomalies):** redundancy wastes storage and causes **insertion, deletion and modification (update) anomalies**. Design so none occur; if any remain, "note them so that applications can be made to take them into account".
  - Example relation: EMP_PROJ(Emp#, Proj#, Ename, Pname, No_hours).
  - Update anomaly: renaming project P1 means updating 100 rows.
  - Insert anomaly: a project can't be inserted until an employee is assigned to it, and vice versa.
  - Delete anomaly: deleting a project deletes its employees, and deleting the only employee deletes the project.
- **Guideline 3 (few NULLs):** "Relations should be designed such that their tuples will have as few NULL values as possible. Attributes that are NULL frequently could be placed in separate relations (with the primary key)."
  - Reasons for NULL: not applicable or invalid; value unknown; value known to exist but unavailable.

## 2. Functional dependencies (L6 p17–p22)
- X → Y holds if, whenever two tuples agree on X, they agree on Y. "For any two tuples t1 and t2 in **any** relation instance r(R): if t1[X]=t2[X], then t1[Y]=t2[Y]."
- An FD is a **constraint on all relation instances**. FDs "are derived from the real-world constraints on the attributes", that is, from **the meaning** of the attributes.
- From a sample instance you can only conclude that an FD **may** exist. You can definitely conclude that an FD does **not** exist when tuples violate it. (Student_ID → Student_Name is valid; Department → Student_Name is invalid.)
- Examples: SSN → ENAME; PNUMBER → {PNAME, PLOCATION}; {SSN, PNUMBER} → HOURS.
- FDs can be drawn on a relation schema as arrows. L6 p12, p36, p43 and the Ex sheets draw "dependency diagrams" with arrows labelled *Partial dependency* and *Transitive Dependency*.

## 3. Keys (L6 p27–p28; L4 p22–p25)
- **Superkey**: a set of attributes S such that no two tuples in any legal state have t1[S] = t2[S].
- **Key**: a minimal superkey (removing any attribute breaks uniqueness).
- **Candidate key**: any of several keys. One is **arbitrarily** designated the **primary key**; the others are **secondary keys**.
- **Prime attribute**: a member of **some** candidate key. **Nonprime**: a member of none.
- L6 p35's simpler 2NF slide says "member of the primary key". The general definition on p28 is "some candidate key".

## 4. First normal form (L6 p29–p33; Lab 5 p4–p6)
- 1NF **disallows**:
  - **composite** attributes;
  - **multivalued** attributes;
  - **nested relations** (attributes whose values for one tuple are non-atomic).
- It's part of the definition of a relation, and most RDBMSs only allow 1NF relations.
- Remedy (Table 14.1): "Form new relations for each multivalued attribute or nested relation."
  - DEPARTMENT(Dname, Dnumber, Dmgr_ssn, {Dlocations}) → DEPARTMENT + DEPT_LOCATIONS(Dnumber, Dlocation).
  - Branch telNos → BranchTelephone(branchNo, telNo): branchNo **becomes the foreign key** and telNo **becomes the primary key** (L6 p33).
  - Nested EMP_PROJ(Ssn, Ename, {PROJS(Pnumber, Hours)}) → EMP_PROJ1(Ssn, Ename) + EMP_PROJ2(Ssn, Pnumber, Hours), "by propagating the primary key" (L6 p31).
- Fig 14.9(c) also shows the "expand rows" version, labelled "1NF version of the same relation **with redundancy**". The separate-relation version is preferred.

## 5. Second normal form (L6 p34–p39)
- **Full functional dependency**: Y → Z where removing any attribute from Y breaks the FD.
  - {SSN, PNUMBER} → HOURS is full.
  - {SSN, PNUMBER} → ENAME is **partial**, because SSN → ENAME.
- **2NF**: every non-prime attribute is **fully** functionally dependent on the primary key (general form: on **every** key).
- **2NF only matters when the primary key has more than one attribute** (Table 14.1: "For relations where primary key contains multiple attributes, no nonkey attribute should be functionally dependent on a part of the primary key").
- Remedy: "Decompose and set up a new relation for each partial key with its dependent attribute(s). Make sure to keep a relation with the original primary key and any attributes that are fully functionally dependent on it."
  - EMP_PROJ → EP1(Ssn, Pnumber, Hours), EP2(Ssn, Ename), EP3(Pnumber, Pname, Plocation).
  - LOTS: County_name → Tax_rate violates 2NF, giving LOTS1 and LOTS2(County_name, Tax_rate).

## 6. Third normal form (L6 p40–p47)
- **Transitive FD**: X → Z derived from X → Y and Y → Z.
  - SSN → DMGRSSN is transitive (SSN → DNUMBER → DMGRSSN).
  - SSN → ENAME is non-transitive.
- **3NF (general definition, L6 p41):** whenever an FD X → A holds in R, either **(a) X is a superkey of R, or (b) A is a prime attribute of R**. LOTS1 violates it because Area → Price and Area isn't a superkey.
- **Alternative definition (L6 p42):** every non-prime attribute is (1) fully functionally dependent on every key and (2) non-transitively dependent on every key. A relation in 3NF is therefore also in 2NF.
- Table 14.1 test: "Relation should not have a nonkey attribute functionally determined by another nonkey attribute (or by a set of nonkey attributes)". Remedy: "Decompose and set up a relation that includes the nonkey attribute(s) that functionally determine(s) other nonkey attribute(s)."
- Worked examples:
  - EMP_DEPT → ED1(Ename, Ssn, Bdate, Address, Dnumber) + ED2(Dnumber, Dname, Dmgr_ssn).
  - BranchManager: name depends on mgrStaffNo (**a non-key FK column**) → Branch(branchNo, branchAddress, telNo, mgrStaffNo) + ManagerStaff(mgrStaffNo, name).
  - StaffBranch → Staff + Branch, where branchAddress and telNo are **candidate keys** of Branch.
- **What this means for a schema check:** a single-column PK only guarantees 2NF. 3NF still has to be checked by looking for a non-key → non-key FD, including a value stored next to an FK that the FK's target already determines.

## 7. Answer format the doctor uses (Lecture 7; Ex; Assignment Q7, Q8)
Write it this way, one step per normal form:
1. **State the FDs** (or draw the dependency diagram with arrows marked partial / transitive).
2. **First Normal Form:** say whether it's in 1NF and why ("Since there are some attributes that can have multiple values such as (Room_no, Days_hours, ...) which are functionally dependent on {Course_no, Sec_no, Semester, Year}"). If it isn't, "The database will be divided into two relations: R1 ..., R2 ..." with the keys underlined.
3. **Second Normal Form:** "R1 is not in the second normal form due to the following reasons: (Offering_dept, Credit_hours, Course_level) which are **not prime attributes** are functionally dependent on Course_no (**Prime attribute**)". Then "The solution is to divide R1 into two relations: R11 ..., R12 ...". Also say which relations are already in 2NF ("R2 is in the second normal form").
4. **Third Normal Form:** "R1 is not in the third normal form since: Discount_amt (**non prime attribute**) fully dependent on Date_Sold (**non prime attribute**)". Then "divide R1 into ...", or "R11, R12 and R2 on the third normal form."
5. **"The final relations in the normalized form:"** list every relation with its PK underlined.

Assignment Q8 adds: "state the reasons for each unsatisfied normal form. Also show the divided relations in each normal form and in the last show the final relations." Its sample relation also contains a **derived attribute** (Total_Loans_This_Year) and **comma-separated multivalued values**. Both are things to remove: the derived attribute isn't stored, and multivalued values go to their own relations.

## 8. Stored copies, snapshots and deliberate denormalization
- **Snapshots are accepted in the course's own model answers (Lab 1):**
  - "Price at Order Time — **snapshot** of the product's price when the order was placed" (Order Items);
  - "Total Price — total charged for the reservation (**persisted at booking time**)" (Reservations).
  - A value that belongs to the transaction at the time it happened depends on the transaction's key, so it isn't a 3NF violation. Say so explicitly.
- **Deliberate denormalization is an exam topic (Assignment Q6.7):** "designers deliberately denormalize tables (i.e., keep them below 3NF) to improve query performance. Discuss the trade-offs ... Under what circumstances would you choose to violate 3NF, and what risks does this introduce?"
  - A cached value kept below 3NF on purpose (for example a current-status column) is defendable only if it's **named as a denormalization**, with a reason (performance, real-time reads) and the risk and its control (update anomalies, kept consistent by a trigger).
  - Don't claim the table is in strict 3NF.
- **Derived attributes are not stored** in most cases (Lab 4 p10), so a stored derived value is either a snapshot (§8 first point) or a denormalization (§8 second point).

## 9. Theory questions likely in the discussion (Assignment Q6)
- Explain how redundancy in an unnormalized database leads to insertion, deletion and update anomalies (Q6.6).
- Normalization vs denormalization trade-offs, and when you'd violate 3NF (Q6.7).
- What actions can be taken on an integrity violation during UPDATE or DELETE (Q6.5: RESTRICT/REJECT, inform the user, CASCADE, SET NULL, a user routine; see schema_constraints.md).

## 10. Normalization checklist (for every table)
1. List the candidate keys (PK + UNIQUE) and mark the prime attributes.
2. List the real-world FDs from the meaning of the columns, not from sample data.
3. 1NF: no multivalued, composite or list columns.
4. 2NF (composite PKs only): no non-prime attribute depends on part of a key.
5. 3NF: no non-prime attribute depends on another non-prime attribute or set, including values stored next to an FK whose target already determines them.
6. Every stored derived value is labelled either a snapshot (with its reason) or a deliberate denormalization (with its reason, risk and the trigger that keeps it right).
7. Present it in the Lecture 7 format, ending with the final relations.
