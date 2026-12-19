# ER-to-relational mapping rules (R3 schema), from the course material

Sources: **Lab 4 "Mapping"** (Lab4), **Lecture #05 "ERM to RM Conversion"** (L5), Lecture #04 p32–33 (how to draw a schema diagram), Assignment #01 Q1–Q4. Page numbers are PDF pages.
**The lab and the lecture don't group the steps the same way, and they disagree on optional relationships (§4).** Lab 4 is the more detailed and the one the TA teaches from.

## 1. Lab 4's 7 steps (Lab4 p5): use this numbering
| Step | Lab 4 title |
|---|---|
| 1 | Mapping of Regular Entity Types (composite, multivalued, derived and complex attributes are covered here too) |
| 2 | Mapping of Weak Entity Types |
| 3 | Mapping of Binary 1:1 Relation Types |
| 4 | Mapping of Binary 1:N Relationship Types |
| 5 | Mapping of Binary M:N Relationship Types |
| 6 | Mapping of **N-ary** Relationship Types |
| 7 | Mapping of **Unary** Relationship |

Lecture 5 uses five headings instead:
1. Mapping Entities to Tables (strong and weak);
2. Mapping Relationships to Tables (1:1, 1:M, N:M);
3. Mapping Attributes (simple, composite, multivalued);
4. Mapping Relationships with Attributes;
5. Mapping Ternary (and higher-degree) Relationships.

Elmasri's textbook numbering is different again (6 = multivalued, 7 = n-ary, 8 = specialization, 9 = union). **Following Lab 4's numbering is correct for this course.**

## 2. Step 1: regular (strong) entity types (Lab4 p6–p10; L5 p8, p12, p22–p25)
- **Create a table for each entity type**. The exception is a 1:1 relationship that is **mandatory on both sides**, where the two entities share one table (step 3).
- **Choose one of the key attributes to be the primary key**. Other keys stay as candidate (UNIQUE) keys.
- The entity's simple attributes become columns. The entity's key becomes the table's PK (L5 p8).
- **Composite attribute** → one column per component (Customer_Address → Street, City, State, Zip; Lab4 p8, L5 p22).
- **Multivalued attribute** → **a separate relation with a foreign key** to the owner. There is a "1-to-many relationship between original entity and new relation" (Lab4 p9: EMPLOYEE_SKILL(Employee_ID, Skill)). "The primary key is usually a combination of the foreign key and the multivalued attribute" (L5 p23; DEPT_LOCATIONS(Dnumber, Dlocation), L5 p25).
- **Derived attribute** → "In the most cases Derived attribute **not be stored** in DB" (Lab4 p10). L5 p24 → p25: DEPARTMENT's derived Number_of_employees doesn't appear in the DEPARTMENT table.
- **Complex attribute** (composite and multivalued) → map it like a multivalued attribute, with the parts as columns of the new table (Lab4 p10).

## 3. Step 2: weak entity types (Lab4 p11–p12; L5 p9, p13)
- **Create a table for each weak entity.**
- **Add a foreign key that corresponds to the owner entity type.**
- **Primary key = the weak entity's partial identifier + the identifying (owner) entity's primary key.** This is a composite primary key.
- Example: DEPENDENT(<u>Depend_Name</u>, <u>Employee_ID</u>, Date_of_Birth, Gender) with Employee_ID → EMPLOYEE (Lab4 p12). Also DEPENDENT(<u>Essn</u>, <u>Dependent_name</u>, Sex, Bdate, Relationship) (L5 p13).
- L5 p9: the partial key is "also known as a discriminator".

## 4. Steps 3 and 4: where Lab 4 and Lecture 5 differ
### Step 3: binary 1:1 (Lab4 p13–p16; L5 p14–p15)
| Participation | Lab 4 rule | Tables |
|---|---|---|
| **Both sides mandatory** | "**Merged two tables**" into one. PK = PKx or PKy. Example: Emp(<u>EID</u>, Ename, Cname, CID) | 1 |
| **One optional, one mandatory** | "**Add FK into table with the total participation** relationship to represent optional side." Example: Employee(<u>EID</u>, Ename), Computer(<u>CID</u>, Cname, EID_FK), where Computer is the mandatory side | 2 |
| **Both sides optional** | "**Create third table**". tbl_xy(PKxy, FKxy), PKxy = PKx or PKy. Example: Emp_Comp(EID, CID) | 3 |

L5 p14: "Can be implemented by adding a foreign key to **either** of the participating entity tables (**usually the one with fewer attributes or total participation**). In some cases, the foreign key may also serve as the primary key." L5 p15 example: DEPARTMENT(Dname, <u>Dnumber</u>, Mgr_ssn, Mgr_start_date). The FK goes in DEPARTMENT, which is the total side of MANAGES, and the relationship attribute Start_date goes with it.

### Step 4: binary 1:N (Lab4 p17–p19; L5 p16–p18)
| N side's participation | Lab 4 rule | Tables |
|---|---|---|
| **N side mandatory** (total) | "**Add FK to N-side table if N-Side mandatory**." Example: Department(<u>DID</u>, Dname), Employee(<u>EID</u>, Ename, DID) | 2 |
| **N side optional** (partial) | **"3 tables"**: tbl_xy(PKxy) with **PKxy = PKy** (the N side's key). Example: Project(<u>PID</u>, Pname), Employee(<u>EID</u>, Ename), Proj_Emp(<u>EID</u>, PID) | 3 |

- "Add any simple attributes of relationship as column to N-side table" (Lab4 p17).
- **L5 p16: "The foreign key is added to the table on the 'many' side of the relationship, referencing the primary key of the 'one' side"**, with no participation condition. L5 p18 (Elmasri Fig 9.2) puts Dno in EMPLOYEE, Dnum in PROJECT and Super_ssn in EMPLOYEE (Super_ssn is nullable: partial).
- **Conflict:** under Lab 4, every 1:N whose N side is optional (and every both-optional 1:1) needs its own third table. Under Lecture 5 and Elmasri, a nullable FK is enough. **Ask the TA which one is graded.** If the nullable FK is kept, cite Lecture 5 p16 and Elmasri step 4 and say that Lab 4's third table is the alternative that avoids NULLs (Lecture 6 Guideline 3).

## 5. Step 5: binary M:N (Lab4 p20–p22; L5 p19–p21)
- "**Create a new third table**" (also called a junction or associative table).
- "**Add FKs to the new table for both parent tables**."
- "**The combination of these foreign keys forms the composite primary key**": PKxy = PKx + PKy.
- "Add simple attributes of relationship to the new table if any."
- Examples: Stud_Course(<u>SID</u>, <u>CID</u>); WORKS_ON(<u>Essn</u>, <u>Pno</u>, Hours); QUOTE(<u>Material_ID</u>, <u>Vendor_ID</u>, Unit_Price).

## 6. Step 6: n-ary relationships, n > 2 (Lab4 p23–p25; L5 p27)
- Create a new table, add FKs for **all** parent tables, and add the relationship's simple attributes.
- Lab4 p25: PATIENT_TREATMENT(<u>Patient_ID</u>, <u>Doctor_ID</u>, <u>Treatment_Code</u>, <u>Date</u>, <u>Time</u>, Results). The PK is all the FKs plus the attributes needed to make a row unique (here Date and Time, because the same three can meet again).

## 7. Step 7: unary (recursive) relationships (Lab4 p26–p27)
- **1:N unary** → a **recursive foreign key** in the same table: EMPLOYEE(<u>Employee_ID</u>, Name, Birthdate, Manager_ID). Super_ssn in COMPANY is the same pattern.
- **M:N unary** → a new table with two FKs to the same table: ITEM(<u>Item_No</u>, Name, Unit_Cost), COMPONENT(<u>Item_No</u>, <u>Component_No</u>, Quantity), where both columns reference ITEM.

## 8. Relationship attributes (L5 p26)
"If a relationship has attributes ... these attributes are added to the relationship's table (if one is created) or to the corresponding table that represents the relationship". For 1:1 and 1:N that means the table holding the FK.

## 9. Drawing the relational schema (L4 p32–p33; Lab4 p4; L5 p18, p21, p25)
- Each relation is a row of attribute names, with the **relation name written above** it.
- **Primary key attributes are underlined.** A composite PK has all its parts underlined.
- **Each foreign key is a directed arc (arrow) from the FK attributes to the referenced table** (pointing at its PK "for clarity"). Elmasri Fig 5.7 is the model.
- Lab4 p4 labels Primary Key, Foreign Key (dashed underline on Customer_ID in ORDER) and composite primary key (ORDER_LINE(Order_ID, Product_ID, Quantity)).

## 10. Not in the course material
- **Specialization / generalization mapping (Elmasri step 8: options 8A superclass + subclass tables, 8B subclass tables only, 8C one table with a type attribute, 8D one table with flags)** and **union types (step 9)** aren't taught. If used, cite Elmasri ch. 9 and state how disjoint/overlapping and total/partial are enforced.
- **ON DELETE policy**: the mapping lectures don't set it, but Lecture 4 p38 says "**One of the above options [RESTRICT, CASCADE, SET NULL] must be specified during database design for each foreign key constraint**." See schema_constraints.md.
- **Surrogate keys**: not discussed in the mapping material. Lab 1's model answers do use "system-generated" IDs (Author ID) and say an association table may have its own ID "(optional; the composite of student+course+term can also be used)".

## 11. Mapping checklist
1. Every strong entity → table with an underlined PK. Other keys → UNIQUE.
2. Composite attributes flattened. Multivalued → own table, PK (owner FK, value). Derived → not stored, unless justified.
3. Weak entities → owner FK + partial key as a composite PK.
4. 1:1: merge (both mandatory), FK on the total side (one mandatory), or third table (both optional, Lab 4) / FK either side (L5).
5. 1:N: FK on the N side (N mandatory). If the N side is optional, decide Lab 4 (third table) vs L5 (nullable FK), and say which in the report.
6. M:N and n-ary → own table, PK = the FKs (+ discriminating attributes), relationship attributes there.
7. Unary 1:N → recursive FK. Unary M:N → table with two FKs to the same table.
8. Number the steps as Lab 4 does (6 = n-ary, 7 = unary).
9. Draw the schema with underlined PKs and FK arrows.
