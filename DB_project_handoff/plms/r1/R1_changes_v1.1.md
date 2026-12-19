# R1 SRS: changes from v1.0 (teammate, 10 Dec) to v1.1 (11 Dec)
Source to edit: build/content.js and build/config.json; rebuild with `bash build/make.sh` (needs node docx + LibreOffice).

## Requested fixes
1. Cover page: E-JUST / course / CNC Sec 2 lines; table No. | Name | ID | Lab (team leader row removed at Sir's request, Dec 11); note that the TA approved 6 members. Names and IDs still blank.
2. Stakeholder table: owners added for FR-16, 17, 21, 23, 24, 27, 29, 31, 32, 33, 62 (and new FR-69, FR-70). Build script fails if any FR-01..FR-70 has no owner.
3. NFR-02/03/09 (100,000-row load test): removed (Sir, Dec 11); performance requirements to be added after the database is built. NFRs renumbered 01 to 06.
4. Reservation vs session payment: new BR-15 (covered stays) and BR-16 (cancellation, no-show, 30-minute grace). Default = reservation prepaid at booking. Pending team decision.
5. Section 6: "74 entities in 11 groups" (no reference to an original list); merge notes reworded.

## Other contradictions fixed
- FR-48 no-show now requires end time passed (matched 5.2).
- BR-09 "two or three plates" -> one to three (single-car permit allowed); FR-50 the same.
- 5.2 session exit needed a payment even for permit stays -> payment needed only when something is owed.
- BR-05 said only space status is cached, but 5.2 stored session Open/Closed, ticket Lost and reservation states, which are derivable -> marked derived; ticket stores Active/Void only.
- FR-17 ANPR event "the session it opened" -> "if any".
- FR-30 adds overflow flag (BR-12 needed it). FR-37 says where holiday factor and peak surcharge live.
- FR-57 links cash payments to the drawer session (report 14 needs it for expected balance).
- FR-49 permit holder = exactly one customer or one corporate account.
- FR-40 session records the reservation or permit it uses.
- BR-01 step 4: event flat rate skips steps 5 and 6; step 8 adds rounding to 2 decimals; voucher minutes priced with the same tariff rules.
- C-1 deliverables now list the bonus items; C-2 hard copy + cover page + TA discussion; A-4 team of six.
- FR-64, FR-65 raised to M; new 4.12 Application: FR-69 GUI with all DML (M), FR-70 PL/SQL fee function (S).
- Section 9 note on extended relational algebra (τ, γ, generalized projection).
- Section 10 adds the bonus row; Section 11 adds reservation payment, permit holder, performance, team size.
- Times in prose now 12-hour (BR-13 example).
- Definitions add Reservation, No-show, Derived value. References add the course spec and Oracle SQL reference.
- Section 11 ERD notation changed to Chen with (min, max) (Sir, Dec 12: the doctor wants that style).
- FR-06 adds the operator that runs each lot; FR-61 adds the lot and vehicle of an incident (match the ERD; Sir, Dec 12).

## Dec 13 sync with the R2 model (78 tables)
- Section 6: 78 tables = 71 entity types + 3 M:N tables + 4 multivalued tables; OPERATOR_PHONE (A), CUSTOMER_PHONE (D), VIOLATION_PHOTO and INCIDENT_PHOTO (J) added.
- Key rule: strong entities keep <entity>_id; the 11 weak entity, M:N and multivalued tables use composite primary keys.
- FR-01 and FR-23: one or more phone numbers. FR-59 and FR-61: any number of photos.
- FR-55, BR-04, BR-05: invoice total is derived as the sum of its lines, no longer a stored snapshot.
- Section 11: multivalued attributes row. TA sheet Q3 and Q11 updated.
