# Fix batch status (19 Dec 2026) - read this after a compaction

DONE in this session: all documents rebuilt (SRS 18 pp with FR-71, R3 mapping 26, dictionary 29, R4 29 with 9b, Bonus 13, new r3/Makany_R3_SQL_code.pdf 58 pp), 18 R4 screenshots + 6 database-state screenshots re-taken in SQL Developer (script in scratchpad sd.py, lost with the session; recipe: tkinter clipboard + ctrl+V + ctrl+Return, crop 1373x847+449+150), data fixes (C-12, C-13, C-16), rebuild + 9 gates PASS, resolution tables written at the end of review/swarm/01,03,04,05,06,07.

STILL TO DO
1. Mon 21 Dec: re-take R4 screenshots of date-dependent reports (1, 2, 3a, 11, 12, 13, 16), rebuild R4.
2. Paused reviews: 02 ERD/mapping/3NF, 08 GUI code, 09 documents/print, 10 TA red team; then an independent review of this fix batch (WORKFLOW.md).
3. Cover page data (names, IDs, lab, leader, TA; config.json then make.sh), TA approval proof for 6 members (A-08).
4. Drive refresh only with Sir's OK. Print by Mon 21 Dec.
5. Open items are listed in the resolution tables (many are stated limits in the Bonus report).

## Second batch (19 Dec 2026, after reviews 02, 08, 09, 10)
Done: GUI fixes (H-01, 02, 04, 05, 06, 07, 08, 11, 15, 16), R04 refund lock (tested with two sessions), 3NF text (tax_amount and transaction amount are deliberate caches, 8 snapshots + 4 caches), SRS step number / BR-16 / admin cell, Bonus limits, SQL code PDF wrap, page numbers in R4, Bonus, dictionary, SRS_v1.1 moved to r1/old, PRINT_LIST.md, CLAUDE.md numbers. Rebuild + 9 gates PASS (test_gui_db now 38 checks). All six PDFs rebuilt (R4 29 pp, dictionary 30, Bonus 14). Resolution tables are at the end of reviews 02, 08, 09, 10.
Still open: cover data and "who explains what" page, Monday retake of date-dependent R4 screenshots, small ERD text on A3 pages 1/4/10, GUI items H-09, 10, 12, 13, 14, TA study sheet still on SRS v1.1, Drive refresh (only with Sir's OK), final independent review of both fix batches.

## Third pass (19 Dec 2026, review 11)
Independent review of both fix batches: 0 High, 3 Medium, 9 Low. Fixed: SRS BR-04/BR-05/FR-69/2.1 text, dictionary intro and column width, INSERT count, kiosk error text, sign-in error handling, README clock note, refund race gate (10 gates, all pass after the last edits). SRS references list the other hand-in documents; R4 captions say "first rows only" for long results. Open as before: cover data, Monday R4 screenshot retake, small ERD text on A3, staff GUI 24-hour times, Drive refresh (Sir's OK).

## Fourth pass (19 Dec 2026)
Done: staff GUI times are shown and typed as 12-hour (11:00 PM), 24-hour still accepted (test_gui_db 40 checks); GUI screens re-shot, Bonus report rebuilt (14 pp); 10 gates pass.
ERD A3 text size: measured with pdftotext (median text height per page: p1 3.5 pt, p4 5.2, p10 5.7, others 6.9 to 14.9). Every page is already scaled to the full A3 area inside a 10 mm margin (chen.py MARGIN), so scaling gains nothing. Real fix = split pages 4 (group C) and 10 (group I) into two pages each (12 -> 14 pages, reopens TA question 1) and use the group-map alternative for page 1 (TA question 13). Not done: needs a layout change in r2/build/chen.py and a decision with the TA.

## Fifth pass (19 Dec 2026)
Done: GUI key box locks when a row is selected and Clear unlocks it (checked in smoke_gui); the form is cleared after a successful Delete; columns are cached per screen (K-07, K-08); kiosk closes its connection when no kiosk is found; typo in R3 report fixed and the report rebuilt (26 pp); 10 gates pass. Not run on screen by a person: the greyed key box in a real session.
