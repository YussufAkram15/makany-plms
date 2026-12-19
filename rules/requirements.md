# Requirements rules (R1), from the course material

Sources: **Lecture #01 "Evolution of DBMS"** (L1 p36–p39: design life cycle, requirement gathering), **Lecture #02 "Concepts and Architecture"** (L2: data model levels, three-schema architecture, users), **Lab 1** (requirement questions and model answer format), Assignment #01 Q6 (theory). Page numbers are PDF pages.
The spec asks for: "Business and System Requirements Specification" and "Define Stakeholder and their Requirements". The course gives **no SRS template**. The rules below are what the lectures and labs say about requirements.

## 1. Where R1 sits in the design life cycle (L1 p36–p37; Lab 1)
Requirements specification → Analysis → Conceptual model → Logical model → Physical model → Implementation and optimization.
- **Requirements gathering**: "Identify the needs of **stakeholders** and understand the types of data to be stored and how it will be used."
- **Conceptual design**: a high-level model, often an ER diagram of entities, attributes and relationships (R2).
- **Logical design**: tables, columns, data types, primary and foreign keys (R3).
- **Physical design**: storage, indexing, performance.
- **Implementation**: build it in a DBMS and populate it with initial data.

Lab 1 gives the same steps: 1 Requirement Analysis (meet the customer) → 2 Conceptual Design → 3 Logical Design → 4 Physical Design → 5 Implementation → 6 Testing.

## 2. How requirements are gathered (L1 p38–p39)
1. **Identify stakeholders**: the primary users, "such as business analysts, end-users, and IT staff".
2. **Conduct meetings and interviews**, with open-ended questions.
3. **Use surveys and questionnaires** for larger groups.
4. **Use prototyping**: mock-ups of data-entry forms shown to stakeholders.
5. **Review and validate requirements**: review sessions and a sign-off on the requirements document.

## 3. Questions a requirements document must answer (Lab 1)
1. **General understanding**: the main purpose of the system; the current problems.
2. **Data to store (entities and attributes)**: what information, and what details for each item.
3. **Relationships between data**: for example "Can a book have multiple authors?"
4. **Processes / actions**: borrowing, booking, registering...
5. **Constraints and rules**: for example "A member can borrow max 5 books."
6. **Security and access**: "Who should have access to the system? Do we need roles (admin, user, manager)?"

Lab 1's model answers describe each requirement as:
- **Tables and columns**: each column with its meaning;
- **Relationships & cardinality**: "Member (1) → (many) Loans", with the meaning and the business rule that enforces it.
- The answers also record **business rules that the schema alone can't express**: "a book can be loaned to at most one member at a time"; "for any overlapping date interval a room must be reserved by at most one reservation".
- They state snapshots: "Total Price — persisted at booking time"; "Price at Order Time — snapshot".

## 4. Stakeholders and users (L2 "Actors on the Scene"; L2 p33–p34)
- **Database administrators**: authorize access, coordinate and monitor use, acquire resources, monitor efficiency.
- **Database designers**: define the content, structure, constraints and transactions. They "must communicate with the end users and understand their needs".
- **End users**: query, report, and some update. Among them:
  - **casual users** occasionally use GUIs or report tools;
  - **parametric users** use predefined, parameterized forms and queries.
- **System analysts and application programmers**.

R1's stakeholder list should map each stakeholder to one of these kinds of user, to the requirements it needs, and (for the bonus) to a database role.

## 5. Data-model vocabulary to use correctly (L2)
- **Conceptual model**: what data is needed (the business view, built with stakeholders).
- **Logical model**: how it's structured (tables, keys, normalization).
- **Physical model**: how it's stored.
- **Three-schema architecture**:
  - internal (physical) level;
  - conceptual (logical) level, which includes "security and authorization rules";
  - external (view) level, giving "customized views for different user groups" and "derived/virtual data".
- **Schema vs instance (state)**: the schema changes rarely; the instance changes all the time.

## 6. Theory questions likely in the discussion (Assignment Q6; L1; L2)
1. Database design life cycle (list it and describe each step).
2. Main characteristics of the database approach:
   - self-describing (catalog and metadata);
   - insulation between programs and data, and data abstraction;
   - multiple views;
   - sharing and multi-user transactions.
3. Advantages of a DBMS:
   - integrity and security;
   - abstraction and independence;
   - concurrency and ACID transactions;
   - sharing;
   - scalability;
   - backup and recovery;
   - reduced redundancy.
4. Differences between the conceptual, logical and physical data models.

## 7. R1 checklist
1. Business requirements (purpose, problems, objectives) and system requirements (functional and non-functional) are both present and labelled.
2. Every stakeholder has its own requirements, and its kind of user / role.
3. Every data item, relationship, constraint and process the ERD needs appears as a requirement. The ERD is built "according to the Functional requirements" (spec R2).
4. Business rules that need triggers or the application are written down.
5. Security and access (roles) are stated, which feeds the bonus "user control".
6. The cover page has a table of the team leader and members (spec).
