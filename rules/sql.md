# SQL rules (R4 queries and DML for the GUI), from the course material

Sources: **Lecture #08 "SQL"** (L8 p36–p41: SELECT-FROM-WHERE), **Lecture #09 "SQL (Cont'd)"** (L9: sorting, operators, functions, joins, UNION, GROUP BY, HAVING, EXISTS, INSERT/UPDATE/DELETE), Lab 7 (DDL/DML revision), Lab 8 (joins, aliases, aggregates), Assignment #01 Q5. Page numbers are PDF pages.
DDL and constraints are in schema_constraints.md. The slides use MySQL and SQL Server examples; Oracle notes are in §6.

## 1. What the spec asks for in R4
"Make Different Reports using Select Queries DQL. Define and print them and add screenshot of the output. Print their corresponding Relational Algebra. Use Aggregate, Set Operators, Conditions, Joins ,……..etc."
For each report: a definition (purpose), the SQL, the relational algebra (relational_algebra.md), and an output screenshot. Across all the reports, cover aggregates, UNION / INTERSECT / MINUS, WHERE/HAVING conditions and joins.

## 2. SELECT basics (L8 p36–p41; L9 p5–p17)
- `SELECT <attribute list> FROM <table list> WHERE <condition>;`. `*` returns all columns, and can be prefixed (`EMPLOYEE.*`).
- `FROM EMPLOYEE, DEPARTMENT` with no join condition gives every combination (Q10A, cartesian product; L9 p23).
- Comparison operators: `=, <, <=, >, >=, <>`.
- **ORDER BY** a column, a position (`ORDER BY 2`) or several columns (`ORDER BY LANGUAGE, POP DESC`: "Order by Language firstly, in case of similar values then order by Pop").
- **LIKE** with `%` (zero or more characters) and `_` (exactly one): `'Z%'`, `'%ST__N%'`.
- **AND / OR**; **BETWEEN 55 AND 60** (inclusive); **IN ('POE','HUGO','DAHL')**; **IS NULL**.
- **Arithmetic expressions** (`+ - * / ()`) in SELECT, such as `GNP * 1.1` or `POP / AREA`. They create new columns and are computed per row; they can also be used in WHERE and ORDER BY.
- **Aliases** (Lab 8): `SELECT PatientID AS ID` (AS is optional); table aliases `FROM patient p`.

## 3. Aggregates, GROUP BY, HAVING (L9 p18–p20, p35–p42; Lab 8)
- Functions:
  - `COUNT(*)` counts all rows;
  - `COUNT(col)` counts non-null values;
  - `COUNT(DISTINCT col)` counts unique values;
  - `SUM`, `MIN`, `MAX`, `AVG` (the argument can be an expression, such as `AVG(POP/AREA)`).
  - Rename the outputs with aliases: `MIN(POP) AS LOWEST`.
- **GROUP BY** groups rows with the same values into summary rows, usually together with aggregates.
  - Clause order: `SELECT ... FROM ... WHERE ... GROUP BY ... ORDER BY ...`.
  - Grouping by several columns is allowed: `GROUP BY JOB, COUNTRY`.
- **HAVING** filters groups. It "was added to SQL because the WHERE keyword cannot be used with aggregate functions", because WHERE applies to rows *before* grouping.
  - Example: `SELECT Employees.LastName, COUNT(Orders.OrderID) AS NumberOfOrders FROM (Orders INNER JOIN Employees ON Orders.EmployeeID = Employees.EmployeeID) GROUP BY LastName HAVING COUNT(Orders.OrderID) > 10;`

## 4. Multi-table queries (L9 p21–p34; Lab 8)
- **Join in WHERE**: `FROM PERSONS, JOBS WHERE PERSONS.JOB = JOBS.JOB`.
- **INNER JOIN ... ON** returns only the matching rows: `FROM customers JOIN orders ON customers.customer_id = orders.customer_id`. Chained joins (Lab 8): `FROM patient p JOIN doctor d ON ... JOIN medication m ON ... WHERE p.name = 'Rana'`.
- **LEFT JOIN** returns all rows of the left table plus the matches, with NULLs for the right table's columns where there is no match.
- **RIGHT and FULL JOIN**: the slide says "Search for the purpose and how to use it". RIGHT keeps every row of the right table; FULL keeps every row of both.
- **UNION** combines result sets and **removes duplicate rows**. **UNION ALL** keeps them.
  - The SELECTs must have the **same number of columns with compatible data types**.
  - If the queries differ, pad them to match (for example with `NULL` or a constant column). The slide says "SEARCH for THIS".
  - ORDER BY goes once, at the end (`ORDER BY 1`).
- **EXISTS** is TRUE if the subquery returns one or more rows: `WHERE EXISTS (SELECT ProductName FROM Products WHERE Products.SupplierID = Suppliers.supplierID AND Price < 20)`. This is a correlated subquery.

## 5. Not covered in the SQL lectures (but required or expected)
- **INTERSECT and MINUS**: the spec requires "Set Operators". These are taught only in relational algebra (L10: INTERSECTION ∩, and DIFFERENCE "also called MINUS or EXCEPT"). Oracle uses `INTERSECT` and `MINUS`, with the same union-compatibility rule as UNION.
- **NOT EXISTS, IN/NOT IN with subqueries, scalar subqueries**: only EXISTS is shown. NOT EXISTS is the SQL form of RA difference and division ("all"/"none" questions).
- **CASE, date functions, top-N (`FETCH FIRST n ROWS ONLY`)**: not taught. Top-N has no RA equivalent in L10 (see relational_algebra.md).
- **Views and synonyms**: see bonus.md.

## 6. DML: maintaining tables (L9 p46–p52; Lab 7)
- **INSERT**:
  - `INSERT INTO COUNTRIES (COUNTRY, LITERACY, AREA, POP) VALUES ('Beulah', 100, 1146807, 144000);`
  - The column order in the INSERT list must match the VALUES order.
  - Columns not listed get NULL or their DEFAULT.
  - You can also insert the result of a query (`INSERT INTO t SELECT ...`).
  - Lab 7: insert multiple rows; insert using the defaults.
- **UPDATE**: `UPDATE table SET col1 = v1, col2 = v2 WHERE condition;`. Lab 7: a conditional update such as "Credits + 1 where Credits < 3".
- **DELETE**:
  - `DELETE FROM COUNTRIES WHERE COUNTRY = 'Yugoslavia';`
  - Referential integrity is enforced.
  - Rows are deleted from **one table at a time unless CASCADE is specified** on the FK.
  - "A missing WHERE-clause specifies that all tuples in the relation are to be deleted; the table then becomes an empty table".
- **TRUNCATE TABLE** removes all rows and keeps the structure, with no WHERE.

## 7. Oracle notes (not from the course)
- String literals take single quotes. Dates: `DATE '2026-12-22'` or `TO_DATE('22-12-2026','DD-MM-YYYY')`.
- Inserting several rows at once: `INSERT ALL ... SELECT * FROM dual;` (Oracle 23ai also accepts a multi-row `VALUES (...), (...)`).
- Oracle has no `AS` before a **table** alias (`FROM patient p`). `AS` is fine for column aliases.
- Set operators: `UNION`, `UNION ALL`, `INTERSECT`, `MINUS`.

## 8. Report checklist (R4)
1. Each report: purpose sentence → SQL → RA → screenshot of the output.
2. Across the set: at least one each of aggregate + GROUP BY, HAVING, inner join over 3 or more tables, outer join, UNION, INTERSECT, MINUS, EXISTS / NOT EXISTS, LIKE / BETWEEN / IN / IS NULL, ORDER BY. Also one "for all" query (SQL with NOT EXISTS, RA with ÷).
3. Every SQL construct used must have an RA equivalent in L10's operators (σ π ρ ∪ ∩ − × ⋈ ÷ ℱ, plus outer joins from the RA lab). Avoid constructs with no RA form, or explain them.
