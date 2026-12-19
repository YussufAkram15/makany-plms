# Relational algebra rules (R4), from the course material

Sources: **Lecture #10 "Relational Algebra"** (L10, = Elmasri ch. 8), **labs/Relational_Algebra.pdf** (RAL: the TA's visual summary and exam guide), Tutorial on Relational Algebra #01 (Tut). Page numbers are PDF pages.
The spec requires "Print their corresponding Relational Algebra" for **every** R4 report.

## 1. Operators and notation (L10 p13–p42, Table 8.1)
| Operation | Notation | Meaning and rules |
|---|---|---|
| SELECT | σ<sub>condition</sub>(R) | Keeps the rows that satisfy a Boolean condition (like WHERE). Same attributes as R; result size ≤ R. **Commutative**; a cascade of σ can become one σ with AND. Example: σ<sub>Dno=4 AND Salary>25000</sub>(EMPLOYEE) |
| PROJECT | π<sub>attribute list</sub>(R) | Keeps the listed columns and **removes duplicate tuples** (the result is a set). **Not commutative**: π<sub>list1</sub>(π<sub>list2</sub>(R)) = π<sub>list1</sub>(R) only if list2 contains list1. If the list includes a key, the result has as many tuples as R |
| RENAME | ρ<sub>S(B1..Bn)</sub>(R), ρ<sub>S</sub>(R), ρ<sub>(B1..Bn)</sub>(R) | Renames a relation and/or its attributes. Also written as an assignment, `R(First_name, Last_name, Salary) ← π ... (TEMP)` |
| Assignment | TEMP ← expression | Stores an intermediate result. A query can be a **sequence of assignments** or **one in-line expression** (L10 p22, p49) |
| UNION | R ∪ S | Tuples in R, S or both, with duplicates removed |
| INTERSECTION | R ∩ S | Tuples in both |
| DIFFERENCE | R − S | Tuples in R but not in S ("also called MINUS or EXCEPT"). Order matters |
| CARTESIAN PRODUCT | R × S | Every combination; the attributes of both |
| THETA JOIN | R ⋈<sub>join condition</sub> S | Combinations that satisfy the condition (=, <, > ...). R ⋈<sub>c</sub> S = σ<sub>c</sub>(R × S) |
| EQUIJOIN | R ⋈<sub>A=B</sub> S | Theta join with only = comparisons; both join columns are kept |
| NATURAL JOIN | R * S, or R ⋈ S | Equijoin on the same-named attributes, kept once. Rename first if the names differ: `ρ(Dnum)(...) * PROJECT` |
| DIVISION | R(Z) ÷ S(Y) | Gives T(X), X = Z − Y: the tuples x such that **for every** y in S, (x, y) is in R |
| AGGREGATE / GROUPING | <sub>grouping attrs</sub> ℱ <sub>function attr, ...</sub>(R) | Functions SUM, AVERAGE, MAXIMUM, MINIMUM, COUNT. The grouping attributes are written on the **left** subscript. COUNT counts rows without removing duplicates |
| LEFT / RIGHT / FULL OUTER JOIN | ⟕ ⟖ ⟗ | Keep all rows of the left / right / both sides, with NULLs where there's no match (RAL p15–p18; not on the L10 slides) |

- **Set operations need type (union) compatibility** (L10 p23–p28): the same number of attributes, with compatible domains pair by pair. "The resulting relation ... has the same attribute names as the **first** operand relation R1 (by convention)."
- **Complete set** (L10 p38): {σ, π, ∪, −, ρ, ×}. Every other operator can be built from these: R ∩ S = (R ∪ S) − ((R − S) ∪ (S − R)), and R ⋈<sub>c</sub> S = σ<sub>c</sub>(R × S).
- Aggregate examples (L10 p44–p45, Fig 8.10):
  - ℱ<sub>MAX Salary</sub>(EMPLOYEE);
  - ℱ<sub>COUNT Ssn, AVERAGE Salary</sub>(EMPLOYEE);
  - <sub>Dno</sub>ℱ<sub>COUNT Ssn, AVERAGE Salary</sub>(EMPLOYEE);
  - renamed: ρ<sub>R(Dno, No_of_employees, Average_sal)</sub>(<sub>Dno</sub>ℱ<sub>COUNT Ssn, AVERAGE Salary</sub>(EMPLOYEE)).
  - The slides write ℱ and Elmasri's Fig 8.10 writes ℑ; both mean the same.

## 2. Worked examples to copy (L10 p49–p52, Elmasri Queries 1–4)
- **Query 1** (selection, join, projection):
  - RESEARCH_DEPT ← σ<sub>Dname='Research'</sub>(DEPARTMENT)
  - RESEARCH_EMPS ← (RESEARCH_DEPT ⋈<sub>Dnumber=Dno</sub> EMPLOYEE)
  - RESULT ← π<sub>Fname, Lname, Address</sub>(RESEARCH_EMPS)
  - In-line: π<sub>Fname, Lname, Address</sub>(σ<sub>Dname='Research'</sub>(DEPARTMENT ⋈<sub>Dnumber=Dno</sub>(EMPLOYEE)))
- **Query 2** (two joins): STAFFORD_PROJS ← σ<sub>Plocation='Stafford'</sub>(PROJECT); CONTR_DEPTS ← (STAFFORD_PROJS ⋈<sub>Dnum=Dnumber</sub> DEPARTMENT); PROJ_DEPT_MGRS ← (CONTR_DEPTS ⋈<sub>Mgr_ssn=Ssn</sub> EMPLOYEE); RESULT ← π<sub>Pnumber, Dnum, Lname, Address, Bdate</sub>(PROJ_DEPT_MGRS)
- **Query 3** ("**all** the projects", which is division):
  - DEPT5_PROJS ← ρ<sub>(Pno)</sub>(π<sub>Pnumber</sub>(σ<sub>Dnum=5</sub>(PROJECT)))
  - EMP_PROJ ← ρ<sub>(Ssn, Pno)</sub>(π<sub>Essn, Pno</sub>(WORKS_ON))
  - RESULT_EMP_SSNS ← EMP_PROJ ÷ DEPT5_PROJS
  - RESULT ← π<sub>Lname, Fname</sub>(RESULT_EMP_SSNS * EMPLOYEE)
- **Query 4** ("either ... or", which is union): SMITHS(Essn) ← π<sub>Ssn</sub>(σ<sub>Lname='Smith'</sub>(EMPLOYEE)); SMITH_WORKER_PROJS ← π<sub>Pno</sub>(WORKS_ON * SMITHS); MGRS ← π<sub>Lname, Dnumber</sub>(EMPLOYEE ⋈<sub>Ssn=Mgr_ssn</sub> DEPARTMENT); SMITH_MANAGED_DEPTS(Dnum) ← π<sub>Dnumber</sub>(σ<sub>Lname='Smith'</sub>(MGRS)); SMITH_MGR_PROJS(Pno) ← π<sub>Pnumber</sub>(SMITH_MANAGED_DEPTS * PROJECT); RESULT ← (SMITH_WORKER_PROJS ∪ SMITH_MGR_PROJS)
- **Union example** (L10 p24): DEP5_EMPS ← σ<sub>DNO=5</sub>(EMPLOYEE); RESULT1 ← π<sub>SSN</sub>(DEP5_EMPS); RESULT2(SSN) ← π<sub>SUPERSSN</sub>(DEP5_EMPS); RESULT ← RESULT1 ∪ RESULT2. **Rename so that the operands are union-compatible.**

## 3. The TA's solving method and keyword guide (RAL p21–p23)
Method:
1. **Tables**: which ones hold the needed data?
2. **Join**: connect them if more than one is needed.
3. **σ**: which rows meet the conditions?
4. **π**: which columns go in the output?

| Words in the question | Operator |
|---|---|
| whose / where / greater than / less than | σ |
| list names / show / retrieve | π |
| from two related tables / with their details | ⋈ |
| either / OR between two result sets | ∪ |
| common to both / in both groups | ∩ |
| **not / without / no loans / no project** | **−** (start with all, subtract the matches) |
| **ALL / EVERY required item** | **÷** |
| all possible combinations | × |
| how many / total / average | ℱ |
| for each department / per branch | grouping (attributes left of ℱ) |
"Read the question carefully: 'all borrowers' is different from 'borrowed ALL books.'"

## 4. Practice patterns from the tutorial (Tut)
- Count per group: "How many copies ... owned by **each** library branch" → <sub>Branch_id</sub>ℱ<sub>SUM No_of_copies</sub>(...)
- Difference: "borrowers who do **not** have any books checked out" → π<sub>Card_no</sub>(BORROWER) − π<sub>Card_no</sub>(BOOK_LOANS), then join back for the names.
- Division: "borrowed **ALL** books written by Stephen King"; "work on **every** project"; "have **ALL** types of dependents".
- Self-join with renaming: "pairs of customers who live in the same ZIP Code".
- Exact count: "placed **exactly two** orders" → <sub>Cno</sub>ℱ<sub>COUNT Ono</sub> then σ<sub>count=2</sub>.

## 5. Limits that matter for R4
- **There is no sorting or top-N operator** in L10 or the lab: no τ, no ORDER BY, no FETCH FIRST. A report that relies on ORDER BY or a top-N has no direct RA. Either drop the ordering from the RA and say "ordering is presentation only", or (Elmasri's extended algebra, not taught) write τ.
- Outer joins appear only in the TA's lab summary (⟕ ⟖ ⟗), not in the L10 slides. They're fine to use, but note them as extended operators.
- Arithmetic in the output (for example `amount * rate`) isn't in L10. Elmasri's generalized projection is outside the course, so keep such computations inside ℱ, or note them.

## 6. RA checklist per report
1. Write it as a sequence of named assignments (←) and/or one in-line expression, as in L10.
2. Every join shows its condition, or uses * with matching names after ρ.
3. Set operations are applied to union-compatible, renamed operands.
4. "All" → ÷; "not/none" → −; "for each" → grouping attributes left of ℱ.
5. The RA must give the same rows as the SQL whose screenshot is printed.
