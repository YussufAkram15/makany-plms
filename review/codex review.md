# PLMS Database Design Review — Revision Report for Senior Developer

**Project:** Parking Lot Management System (PLMS)  
**Review scope:** SRS (R1), ERD (R2), ER-to-relational mapping and normalization (R3)  
**Review basis:** The project artifacts in `DB_project_handoff/` and all course rules in `rules/`.

## Executive assessment

The project has a substantial design: the SRS covers the main parking workflows, the ERD contains the principal business entities, and the relational model has 78 tables with explicit primary keys and foreign keys. The design is not ready for final submission or implementation sign-off. Requirements, the ERD and schema diverge in several places, and the current normalization report does not establish its claim that all tables are in 3NF.

The most important implementation blockers are:

1. Resolve the SRS rules that the ERD and schema depend on, especially booking vehicles, payment methods, corporate allocation billing, and fee calculation.
2. Correct the ERD gaps and repair its unreadable or disconnected notation.
3. Decide how to handle optional relationships. The schema follows Lecture 5's nullable-FK approach; Lab 4, the detailed lab convention, requires separate relations in the cases identified below.
4. Replace the unsupported normalization conclusion with table-by-table FD checks and correct the identified dependencies.
5. Specify enforcement and delete behavior for every FK and every cross-table business rule.
6. Produce the missing DDL, data dictionary, R4 reports and relational algebra, screenshots, and bonus deliverables.

**Rule-folder note:** The workspace has `rules/`, not `rule/`. This report uses `rules/` as the supplied lecture source of truth. The detailed source files are named beside each finding.

## 1. SRS (R1)

### 1.1 Strengths

- The SRS has 70 numbered functional requirements, 16 business rules, six NFRs, stakeholder requirements, data requirements and a report list.
- Main workflows are represented: facility management, sessions, pricing, reservations, permits, payments, maintenance and violations.
- The intended use of snapshots and derived values is discussed, giving a basis for the normalization review.

### 1.2 Required corrections

| Priority | Finding | Required change | Course rule |
|---|---|---|---|
| Critical | GUI scope says staff, but FR-69 and the stakeholder list include customers; the business story also mentions an undefined “app”. | Declare which users use the GUI/app, what each can do, and map every stakeholder/job role to an application or database role. Explain who acts for merchants and corporate accounts, since FR-26 only permits employee/customer logins. | `rules/requirements.md` §§3–4, 7 |
| Critical | Report 15 needs payment method, but the payment requirements do not require storing it. District `demand_level` is called a pricing tier but is unused by the fee formula and reports. | Add payment method to the payment data requirement. Define demand level as a pricing input, analytics-only field with a named report, or remove it. | `rules/requirements.md` §§3, 7 |
| Critical | Corporate allocations have a monthly fee and quota, but no clear billing target or quota unit. | Define what the quota counts, how an allocation relates to permits, and how the monthly fee is invoiced or paid. Add allocation as a payment/invoice target if that is the chosen billing path. | `rules/requirements.md` §§3, 7 |
| Critical | Reservations have no vehicle, while pricing depends on vehicle type and reservation revenue is included in vehicle-type reporting. | Require a vehicle at booking, define a default vehicle type, or scope the affected reports and fees. State whether reservations are limited to premium spaces and how the premium multiplier applies. | `rules/requirements.md` §§3, 7 |
| Critical | Fee rules do not define how to price partial peak-period overlap. Special-event rules conflict about whether a flat rate applies per block or once per stay. | Specify a deterministic calculation for partial overlap; settle event precedence and frequency; add worked examples covering both cases. | `rules/requirements.md` §§3, 7 |
| High | Unknown vehicle models cannot be handled, although a model is required and vehicle type drives price. | Define a generic model per vehicle type or another explicit classification path for walk-ins. | `rules/requirements.md` §§3, 7 |
| High | Some lifecycle and cross-row rules are incomplete: space status transitions/source, reservation overlap, voucher lot, quota, refund limits, credential replacement and “real-time” behavior. | For each rule define inputs, time conditions, exceptions and enforcement (constraint, trigger or application). Give measurable NFR targets or define precisely what “real time” means. | `rules/requirements.md` §§3, 7; `rules/schema_constraints.md` §2 |
| High | The SRS says “all 11” composite-key cases use owner key plus partial key. That is not true for M:N or multivalued tables. | State the mapping separately: weak entity = owner key + partial key; M:N = participating FKs; multivalued attribute = owner FK + value. Name the four weak entities and four multivalued relations. | `rules/mapping.md` §§2–5; `rules/requirements.md` §7 |
| High | Snapshot and cached-value lists conflict between SRS and R3 report. | Reconcile the lists. Label each stored value as a transaction snapshot, deliberate cache/denormalization or derived value; state the business reason and how it stays correct. | `rules/normalization.md` §8 |
| High | FK delete behavior is not specified in the schema source. | Choose an explicit delete policy for every FK and record the reason in the data dictionary. | `rules/schema_constraints.md` §4 |
| Submission | Cover table has blank member names, IDs and lab values; the team leader is not identified in the printed cover. Team-size approval is asserted but not evidenced in the reviewed artifacts. | Complete the cover, identify the leader and attach/record the approval details required by the course. | `rules/requirements.md` §§2, 7 |
| Submission | SRS §11 describes `(min,max)` notation while the ERD uses `1/N/M` and double lines; it also misdescribes recursive role labels. | Rewrite the notation description to match the submitted ERD and list weak, partial-key, multivalued, derived and recursive-role symbols accurately. | `rules/erd.md` §§2, 5–6 |

See [review/srs.md](srs.md) for the full SRS findings and exact source locations.

## 2. ERD (R2) consistency and structure

### 2.1 Requirements not represented clearly

- **Reservation vehicle:** Add a reservation-to-vehicle relationship if the booking identifies the arriving vehicle. The fee formula depends on vehicle type.
- **Gate and ticket lifecycle:** The SRS says gates issue tickets, but the ERD does not clearly record ticket issue time/issuing gate or session entry/exit gates. Add these if they are required data; otherwise state that the system does not retain them.
- **Notification recipient:** NOTIFICATION has no recipient. Add a relationship to the intended recipient (customer or user account) or define how the recipient is resolved.
- **Corporate allocation billing:** Model the invoice/payment path for allocation fees, or explicitly say fees are settled through another named process.
- **Payment method and reporting:** Add the required attribute/relationship after the SRS resolves how refunds are grouped by method.

### 2.2 Diagram and modeling corrections

| Priority | Finding | Required change | Course rule |
|---|---|---|---|
| Critical | DEVICE specialization circle and subclass lines are disconnected or appear disconnected in the graded PDF. | Reconnect DEVICE → specialization circle → each subclass using the correct single/double lines and subset marks. Re-export from the edited source and inspect the PDF. EER is outside the course, so identify it as an extension and be prepared to justify it. | `rules/erd.md` §9 |
| High | Ratio and participation labels are crowded on the overview and PAYMENT page; SUPERVISES role labels cross relationship lines; unrelated parallel lines can look like total participation. | Route lines and place every ratio and recursive role label so it clearly belongs to one participation. Remove overview labels if they cannot remain readable; retain them on the detail pages. | `rules/erd.md` §§2–6 |
| High | Some ratios/participation appear stronger than the SRS supports, including sessions requiring a space immediately and country requiring a city. | Review each side independently against an explicit requirement; change the line style/cardinality or add the missing business rule. | `rules/erd.md` §§3–4, 8 |
| High | Diagram and SRS use different cardinality notation. | Use the chosen 1/N/M plus single/double-line notation throughout the printed package. Do not mix `(min,max)` with ratio notation. | `rules/erd.md` §6 |
| Medium | Natural candidate keys are plain ovals although they are declared UNIQUE in the schema (e.g. ticket number, username, ISO code). | Underline candidate keys in the ERD or clearly identify them as candidate keys in the legend and mapping. | `rules/erd.md` §§1–2; `rules/mapping.md` §2 |
| Medium | Relationship placement is described by which entity “holds its foreign key”, importing mapping logic into the conceptual model; cross-group relationships are not consistently visible. | Show each conceptual relationship consistently across grouped pages or use a clear cross-page reference. Remove the FK-placement wording. | `rules/erd.md` §§8, 10 |
| Medium | Several status attributes overlap derived states or status sources. | Mark genuinely derived attributes with dashed ovals; justify stored caches and define their authoritative source and update mechanism. | `rules/erd.md` §§1–2; `rules/mapping.md` §2 |
| Medium | Some association/history concepts are drawn as strong entities with surrogate IDs but lack clear uniqueness and lifecycle rules. | Define whether these are history entities or M:N relationships. For history, specify interval/key uniqueness and what repeated pairs mean. | `rules/erd.md` §§3, 8; `rules/mapping.md` §5 |
| Medium | Group pages and legend have crowded labels, small print or unclear symbols. | Use real examples in the legend (e.g. a real weak entity), explain subset marks and relationship styles, and enlarge the detail diagrams for A3 readability. | `rules/erd.md` §§2, 10 |

See [review/erd-a.md](erd-a.md) and [review/erd-b.md](erd-b.md) for page-level observations.

## 3. ER-to-relational mapping and constraints (R3)

### 3.1 Mapping rules to apply

The mapping report mostly uses the familiar entity, weak-entity, 1:1, 1:N, M:N, n-ary and unary patterns. The rules index says Lab 4 is the detailed convention. The project uses nullable FKs for optional relationships, which follows Lecture 5 but conflicts with Lab 4:

- **Optional N-side 1:N:** Lab 4 p.19 says create a separate relation; its PK is the N-side entity PK. The current design stores a nullable FK instead. Under strict Lab 4 grading, create the relation, include the relationship FK and attributes, and use the N-side PK as its PK.
- **Both-optional 1:1:** Lab 4 p.16 says create a third relation; the current design uses nullable FK mapping. Under strict Lab 4 grading, create the relation and enforce the 1:1 maximum with uniqueness.
- The project may retain the nullable-FK approach only if the team explicitly cites Lecture 5 p.14/p.16 and records the lab conflict and trade-off. Do not present it as following Lab 4.

**Course references:** `rules/README.md` disagreement list; `rules/mapping.md` §4. The report's step numbering 6=n-ary and 7=unary is correct for Lab 4 and must not be “fixed” to textbook numbering.

### 3.2 Schema and enforcement corrections

1. **FK delete actions:** Add a deliberate delete policy for every FK and document its rationale. Use cascade for true identifying/owned rows only where deletion semantics require it; protect financial/history rows from accidental cascade. Oracle's available syntax is noted in `rules/schema_constraints.md` §7.
2. **Oracle CHECK constraints:** Replace prose or invalid boolean expressions with executable constraints. Exactly-one rules should use a sum of CASE expressions equal to 1; at-most-one and at-least-one rules need their corresponding checks. `review/mapping.md` §3 contains the exact expressions for the model's rules.
3. **DEVICE specialization:** Enforce that a device belongs to no more than one subclass and that its `device_kind` agrees with the subclass. Use a trigger or a declared constraint design; document it.
4. **Cross-table rules:** Specify trigger/application enforcement for rules that FKs and row CHECKs cannot express: reservation overlap, tariff overlap, refund total, voucher/merchant lot agreement, permit vehicle membership, allocation quota, session/tariff/space consistency, and device/gate/space location consistency.
5. **Total participation on the 1-side:** `NOT NULL` on a child FK does not ensure a parent has at least one child. For each such ERD double line, enforce it with a trigger/application rule or revise the participation rule.
6. **Schema completeness:** Add all exclusive-arc CHECKs to the DDL and data dictionary; ensure every FK points to an existing PK/UNIQUE target with matching type and correct nullability. Add actual unique indexes for “one primary vehicle per active permit” and “at most one approved transaction per payment” if those rules remain.
7. **Audit key:** `AUDIT_LOG.record_id` as one numeric field cannot identify rows whose PK is composite or includes nonnumeric values. Store key parts in separate atomic columns or define a clear encoded representation and document its limits.

**Course references:** `rules/schema_constraints.md` §§2–5, 8; `rules/mapping.md` §§2–10.

Full FK-by-FK details, lost/invented elements and the Oracle CHECK forms are in [review/mapping.md](mapping.md).

## 4. Normalization (1NF → 2NF → 3NF)

### 4.1 Overall conclusion

Normalization work exists in the R3 report, but the conclusion that all 78 relations are in 3NF is not supported. Most table entries use “single-column key” as their justification. That can rule out partial dependency for that key; it does not test transitive dependencies. The R3 report also does not list table FDs as required by this review request.

BCNF is not covered by the supplied lecture rules, so this report does not treat BCNF as a required course deliverable.

### 4.2 Required normalization corrections

| Table/issue | FD or problem | Required correction | Course rule |
|---|---|---|---|
| `OPERATING_HOURS` | `(parking_lot_id, weekday) → open_minute → is_24h`; the CHECK makes `is_24h` derivable from whether minute values are NULL. | Remove `is_24h`; encode 24 hours as 0–1440 and derive the display flag if needed. Alternatively, explicitly label it as stored derived data and do not claim strict 3NF without qualification. | `rules/normalization.md` §§4, 6, 8; `rules/mapping.md` §2 |
| `PAYMENT.tax_amount` | Possible FD `{tax_id, base_amount, discount_value} → tax_amount`; TAX is versioned, so the current snapshot explanation is incomplete. | Compute tax from the referenced tax version, or define tax amount as a legally required rounded receipt snapshot and prevent updates to referenced tax data. Explicitly state the discount snapshot rule too. | `rules/normalization.md` §§2, 6, 8 |
| `PARKING_SESSION.tariff_id` | Tariff is derivable from space/zone and entry time; it is not itself a frozen price. | Derive it at query time, or retain it for audit/performance and enforce zone/validity agreement. Freeze the tariff details or identify the payment amount as the true snapshot. | `rules/normalization.md` §§6, 8 |
| `SPACE_OCCUPANCY_LOG` | If a sensor writes rows for its assigned space, `device_id → parking_space_id`, producing a transitive dependency through the log key. The source rule is unclear. | Define sensor/manual source semantics. Enforce that a sensor's assigned space matches the log row. If sensor and manual events require different dependencies, separate their tables and expose a combined view. | `rules/normalization.md` §§2, 6 |
| Cross-table duplicated facts | Multiple FK paths can determine the same lot, space or customer. These are not necessarily single-relation 3NF violations, but they permit inconsistent values and update anomalies. | For every duplicated path, name a trigger/application constraint that keeps the paths consistent, or remove one path. | `rules/normalization.md` §§1–2 |
| Candidate keys and partial dependencies | The current 2NF check focuses on composite PKs; several tables have composite UNIQUE candidate keys. | Test partial dependency against every candidate key, not just the selected PK. Resolve CITY timezone and EVENT_ALLOCATION flat-rate semantics explicitly. | `rules/normalization.md` §§3, 5 |
| Other possible derived values | Cancellation/lost-ticket penalties, refund amount, permit/credential expiry, district demand level and maintenance status may be formula-derived depending on unstated rules. | For each field state whether it is user-entered, a historical snapshot or computed. Remove formula-derived columns or justify and control them as snapshots/caches. | `rules/normalization.md` §§2, 6, 8 |
| All 78 table checks | FDs are not listed; one-column-key justification is used as a 3NF test. | Provide a table-by-table inventory of PK/candidate keys, prime attributes, FDs, 1NF, 2NF and 3NF results. Show each decomposition and final relations where a table fails. | `rules/normalization.md` §§3–7, 10 |

The audited 78-table inventory, including each table's keys, FD findings and NF status, is in [review/normalization.md](normalization.md) §2. The stored-snapshot and cache inventory is in that file's §3. Use those as the starting checklist; revisit entries when SRS decisions change.

### 4.3 Decomposition guidance

- `OPERATING_HOURS`: remove `is_24h`; the remaining relation is `OPERATING_HOURS(parking_lot_id, weekday, open_minute, close_minute, ...)`, keyed by `(parking_lot_id, weekday)`. This is the simplest correction and does not require splitting the table.
- `PAYMENT`: if `tax_amount` is not a mandated snapshot, remove it and compute it using `tax_id` and the frozen inputs. If it is a legally fixed receipt amount, record the snapshot exception and freeze referenced tax records. Do not claim the ordinary FD test proves 3NF while leaving the dependency unexplained.
- `SPACE_OCCUPANCY_LOG`: if the sensor-to-space FD is confirmed, separate sensor-produced events from manual changes (or use a source design that avoids storing the same space fact twice). Preserve the original event key and define a view/union for combined history. Validate lossless join and dependency preservation for the selected split before finalizing it.

The last two cases depend on business decisions; do not silently decompose until those rules are settled.

## 5. Deliverables not present

The workspace does not contain the following required implementation artifacts:

- R3 executable DDL and implemented constraints/triggers;
- complete data dictionary for all relations and columns;
- sample data and evidence of successful database build;
- R4 SQL reports with corresponding relational algebra and output screenshots;
- bonus GUI supporting the required DML, views, synonyms and access control evidence.

Create these only after the model and business rules above are settled, otherwise implementation will encode unsettled requirements.

**Course references:** `rules/schema_constraints.md` §8, `rules/sql.md` §§1 and 8, `rules/relational_algebra.md` §6, and `rules/bonus.md` §§1–6.

## 6. Prioritized revision sequence

1. **SRS owner:** settle the open business rules and access model; correct the cover and notation text. Record decisions in SRS and decision log.
2. **ERD owner:** apply the SRS changes; fix missing relationships, participation, specialization rendering, candidate keys, legend and A3 readability.
3. **Mapping owner:** apply the documented Lab 4 convention or obtain an explicit course decision for Lecture 5 nullable-FK mapping; verify weak, 1:1, 1:N, M:N, multivalued, unary and specialization mappings.
4. **Schema owner:** implement PK/UNIQUE/FK/CHECK/NOT NULL/DEFAULT, explicit FK actions, indexes, triggers and application rules. Keep a constraint-to-requirement trace.
5. **Normalization owner:** update the all-table FD inventory from the final model; correct the identified dependencies; show decompositions and final relations; make only claims supported by the checks.
6. **Deliverable owners:** generate the data dictionary, R4 reports and relational algebra/screenshots, and bonus work from the finalized model.
7. **Final integrator:** reconcile table/column/FK/derived-value counts across SRS, ERD, mapping, normalization, DDL and data dictionary. Re-render and read every final print artifact.

## 7. Verdict

| Area | Status | Reason |
|---|---|---|
| SRS | Needs revision | Important pricing, payment, booking and access rules remain ambiguous or inconsistent. |
| ERD | Needs revision | Traceability gaps and diagram notation/readability problems remain. |
| Mapping | Needs revision | Optional relationship mapping conflicts with Lab 4; enforcement and FK actions are incomplete. |
| Normalization | Needs revision | A 3NF claim is not proven; one identified 3NF violation and additional rule-dependent cases remain. |
| Implementation/deliverables | Not ready | DDL, data dictionary, R4 and bonus artifacts are absent. |

## Source documents

- Course rules index: [rules/README.md](../rules/README.md)
- Requirements rules: [rules/requirements.md](../rules/requirements.md)
- ERD rules: [rules/erd.md](../rules/erd.md)
- Mapping rules: [rules/mapping.md](../rules/mapping.md)
- Normalization rules: [rules/normalization.md](../rules/normalization.md)
- Schema and constraints: [rules/schema_constraints.md](../rules/schema_constraints.md)
- Detailed prior project findings: [review/report.md](report.md), [review/srs.md](srs.md), [review/erd-a.md](erd-a.md), [review/erd-b.md](erd-b.md), [review/mapping.md](mapping.md), [review/normalization.md](normalization.md)
