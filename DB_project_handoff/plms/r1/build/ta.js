// Builds PLMS_R1_TA_questions.docx: likely TA questions on R1 with model answers.
const fs = require('fs');
const path = require('path');
const { Document, Packer, Paragraph, TextRun, AlignmentType, HeadingLevel, LevelFormat } = require('docx');
const dir = __dirname;
const cfg = JSON.parse(fs.readFileSync(path.join(dir, 'config.json'), 'utf8'));
const outDir = process.argv[2] || path.join(dir, '..');
const FONT = 'Arial';
const prepaid = cfg.reservation === 'prepaid';

const resAns = prepaid
  ? 'The reservation is paid when it is booked (a PAYMENT row pointing to the reservation). At exit the session owes only the minutes outside the reserved window plus extras such as charging and valet (BR-15). So the same hours are never paid twice. Cancelling refunds the price minus the penalty through REFUND; a no-show is not refunded (BR-16).'
  : cfg.reservation === 'deposit'
  ? 'A booking fee is paid when the reservation is made. At exit the full fee is calculated by BR-01 and the booking fee is deducted, so nothing is charged twice (BR-15).'
  : 'Nothing is paid at booking. The quoted price is charged on the session payment at exit. A payment points to a reservation only for a cancellation penalty or a no-show charge (BR-15, BR-16).';

const QA = [
  ['Requirements and stakeholders', [
    ['What is the difference between a business requirement and a system requirement?', 'Business objectives (BO-1 to BO-6) say what the operator wants to achieve, such as less revenue leakage. Functional requirements (FR) say what the system must do to get there, non-functional requirements (NFR) say how well it must do it, and business rules (BR) are the policies the data must obey, such as the fee formula.'],
    ['Who are your stakeholders, and how do you know every requirement has an owner?', 'Eleven stakeholders, from the driver to the system administrator (Section 3). Every FR from FR-01 to FR-70 appears in at least one row of the stakeholder table, which we checked line by line.'],
    ['Why 71 entity types and 78 tables? Isn\'t that too many?', 'Every entity traces back to a requirement, and Section 10 traces the requirements to each phrase of the official description. The 7 extra tables come from mapping: 3 M:N relationships and 4 multivalued attributes (phones and photos). We grouped everything into 11 areas so the ERD stays readable.'],
    ['Why is the GUI a requirement?', 'The bonus is graded on all items, so we wrote them as requirements (FR-64, FR-65, FR-69, FR-70) to show they are planned from the start, not added at the end.'],
  ]],
  ['Fees and business rules', [
    ['Work out the fee example on paper.', '50.00 × 1.25 (SUV) × 1.50 (premium) = 93.75. × 1.20 (holiday) = 112.50. × 1.10 (peak) = 123.75. Below the 200.00 daily cap. Tax 14% = 17.325, rounded 17.33. Total 141.08 EGP.'],
    ['What happens when a car stays 36 hours?', 'The stay is split into 24-hour blocks from entry time (BR-13). Each block is priced and capped separately, and the holiday factor applies only to a block that starts on a holiday.'],
    ['If the price list changes while a car is parked, which price applies?', 'The tariff valid at entry, which is stored on the session (BR-14). Storing it is a snapshot of a fact at that moment, so it is not redundancy (BR-04).'],
    ['A customer reserved and paid. Do they pay again at exit?', resAns],
    ['Does a permit holder pay at exit?', 'No parking fee (BR-15). Exit needs a payment only when the session owes something, so a permit stay with no extras records no payment (5.2).'],
  ]],
  ['Modeling choices', [
    ['Why a surrogate key like vehicle_id instead of plate number plus country?', 'Plates can be reissued or corrected, and a two-column key would have to be copied into every child table. We still keep plate plus country UNIQUE, so the natural key is protected.'],
    ['Why does LOT_AMENITY have a composite key (lot_id, amenity_id)?', 'In the ERD it is the M:N relationship OFFERS, not an entity. The mapping step for M:N makes a table whose primary key is both foreign keys, which also stops the same amenity being listed twice for one lot. Weak entity and multivalued tables use composite keys the same way.'],
    ['Why one PAYMENT table pointing to four things instead of four payment tables?', 'All money is in one place, so revenue, refunds and transactions are one join, not four UNIONs. A CHECK constraint makes sure exactly one of the four foreign keys is filled (BR-03). The alternative is a shared "billable item" supertype, which adds a table and a join.'],
    ['How do you stop two overlapping reservations, or two tariffs in one zone at the same time?', 'A CHECK constraint can only see one row, so it cannot compare two reservations. We use a trigger that looks for an overlapping row (new start < old end and new end > old start) and raises an error. A compound trigger avoids the mutating-table error.'],
    ['You say derived values are not stored, yet space status is stored. Why?', 'BO-1 needs the free spaces in real time, and computing them from the log on every screen refresh is slow. It is the one cached value, and a trigger keeps it in step with the occupancy log (BR-05). Everything else, like capacity or whether a session is open, is computed.'],
    ['Explain the DEVICE specialization.', 'Disjoint: a device is at most one of camera, kiosk, charger or sensor. Partial: a device may be none of them, such as a barrier arm. It is mapped as a DEVICE table plus one table per subtype that shares the DEVICE key. The alternatives are one table with a type column and many nullable columns, or subtype tables only, which loses the shared device list.'],
    ['Why store times of day as minutes after midnight?', 'Oracle has no TIME type. Minutes are easy to compare with BETWEEN. The alternative is INTERVAL DAY TO SECOND, or a DATE with a dummy day, which is easy to get wrong.'],
    ['Where is 3NF visible in your design?', 'Transitive attributes are removed. VEHICLE has no vehicle_type_id because the type comes through the model, and TARIFF has no currency because it comes through zone, lot and country (Section 6).'],
  ]],
  ['Security, reports and algebra', [
    ['Why not make every customer an Oracle user?', 'There could be thousands. Customers and staff log in through USER_ACCOUNT, and staff privileges come from Oracle roles with GRANT and REVOKE (Section 8).'],
    ['Can GRANT limit a lot manager to their own lot?', 'No. GRANT works on whole tables and views, not rows. We give the manager role a view that filters on the logged-in employee\'s lot.'],
    ['What is the point of a synonym?', 'Users query a short name, such as OCCUPANCY_NOW, without the schema prefix, and the base table or view behind it can change without changing the GUI or the users\' queries.'],
    ['How do you write "Top 10" or CASE in relational algebra?', 'Basic relational algebra has no sorting or computed columns. We use the extended operators: τ for sorting, γ for grouping and aggregates, and generalized projection for computed columns. FETCH FIRST 10 has no algebra operator, so we state it as a note under the expression.'],
  ]],
];

const children = [
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 80 }, children: [new TextRun({ text: 'PLMS R1: Likely TA Questions', bold: true, size: 36, font: FONT })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 300 }, children: [new TextRun({ text: `Model answers for the team, based on SRS version ${cfg.version}. For study, not for printing with the hand-in.`, size: 18, font: FONT, color: '555555' })] }),
];
let n = 0;
for (const [sec, qs] of QA) {
  children.push(new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun({ text: sec, font: FONT })] }));
  for (const [q, a] of qs) {
    n++;
    children.push(new Paragraph({ spacing: { before: 120, after: 40 }, keepNext: true, children: [new TextRun({ text: `Q${n}. ${q}`, bold: true, font: FONT, size: 21 })] }));
    children.push(new Paragraph({ spacing: { after: 80 }, indent: { left: 360 }, children: [new TextRun({ text: a, font: FONT, size: 21 })] }));
  }
}
const doc = new Document({
  styles: { default: { document: { run: { font: FONT, size: 21 } } },
    paragraphStyles: [{ id: 'Heading1', name: 'Heading 1', basedOn: 'Normal', next: 'Normal', quickFormat: true, run: { font: FONT, size: 28, bold: true }, paragraph: { spacing: { before: 280, after: 80 }, keepNext: true, outlineLevel: 0 } }] },
  sections: [{ properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1080, bottom: 1080, left: 1080, right: 1080 } } }, children }],
});
const out = path.join(outDir, 'PLMS_R1_TA_questions.docx');
Packer.toBuffer(doc).then(b => { fs.writeFileSync(out, b); console.log(out, n + ' questions'); });
