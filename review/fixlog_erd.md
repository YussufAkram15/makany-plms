# ERD (R2) fix log, 18 Dec 2026
Edited only r2/build/chen.py. Installed r2/plms_erd_A3.pdf, plms_erd.drawio, er_conceptual.json (json equal to the previous one). Checks: 12 A3 landscape pages, 12 drawio diagrams, BOOKED_FOR on pages 9 (H) and 1, BILLS_ALLOCATION on pages 10 (I) and 1, no is_24h, no ratio/role labels on page 1.

- V-01 (device specialization): done. One single line DEVICE->d (label device_kind), four single lines d->subclass with subset mark and value, no parallel strokes, FIXES moved out on page 4; page 1 FIXES moved out of the circle area by a keep-out zone; note text "EER specialization (Elmasri ch. 4): disjoint, partial" now has a white background so no line strikes it. Verified by 250 dpi crops of pages 1 and 4.
- V-08 (PAYMENT labels p10): partly done. Lines spread over top, bottom and right (attributes occupy the left); each line has its own label. Not on 4 sides because attributes take the left.
- V-09 (SUPERVISES etc.): done on page 5 (role lines on different sides, labels beside each line). BRANCH_OF (p2) and REPLACES (p9) checked visually, roles on different edges.
- V-06 (page 1 labels): done. All ratio and role labels removed, note added.
- V-07 (page 1 parallel lines): mostly done. Added a diamond local-search pass (straight lines; penalises lines through boxes, lines near others, lines near the specialization). Pairs under 3 mm fell from 18 to 3: AUTHORIZES/APPROVES, WORKS_AT/HANDLES, PAYS_BOOKING/TAXED_BY (converging at a shared entity, 14 to 24 units long). Lines passing behind other boxes dropped from 123 to 83; page 1 is still dense (71 entities, 121 relationships), not fixable without changing the layout.
- V-38 (group titles): done, white tabs drawn last.
- V-34 (legend): done. Wider samples (INVOICE_LINE, CONTAINS fit), specialization circle with subset mark, grey dashed box entry, CHECK text reworded. Overflow check passes.
- V-30 (subtitle): done, exact text.
- V-29 (single-attribute keys underlined + legend line): done, exact legend text.
- V-40 (scale pages): done; group drawings fit the A3 printable area (all group pages bad 0, parallel 0).
- Title: 71 entity types, 121 relationship types, 78 tables: done.
Open: 3 near-parallel pairs and 83 lines passing behind boxes on page 1 (see V-07).
