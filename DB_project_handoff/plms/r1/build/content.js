// SRS v1.2 content. Keeps the teammate's v1.0 structure and wording; v1.1 changes are in ../R1_changes_v1.1.md,
// v1.2 changes (18 Dec 2026 review fixes) are in review/fixlog_srs.md; 21-22 Dec 2026: QR pass (FR-71), live lot map (FR-72), performance (NFR-07), report list as in R4. Every count must match review/counts.json.
module.exports = function content(cfg) {
  const prepaid = cfg.reservation === 'prepaid';
  const deposit = cfg.reservation === 'deposit';

  const S = [];
  const h1 = (t) => S.push({ t: 'h1', text: t });
  const h2 = (t) => S.push({ t: 'h2', text: t });
  const p = (text) => S.push({ t: 'p', text });
  const bullets = (items) => S.push({ t: 'bullets', items });
  const steps = (items) => S.push({ t: 'steps', items });
  const table = (headers, rows, widths) => S.push({ t: 'table', headers, rows, widths });

  // ---------- 1 ----------
  h1('1. Introduction');
  h2('1.1 Purpose');
  p('This document specifies the business and system requirements of the Makany Parking Lot Management System (PLMS) and defines its stakeholders and their requirements. It is the basis for the entity-relationship model (R2), the database schema and data dictionary (R3), and the query reports (R4).');
  h2('1.2 Scope');
  p('PLMS manages parking facilities, spaces, vehicles, tickets and payments in real time. It tracks available and occupied spaces across multiple lots, issues entry tickets, calculates fees by duration and vehicle type, supports reservations for premium or monthly parking, records every payment transaction, and produces occupancy analytics and revenue reports that help operators optimize space utilization and pricing.');
  p('**In scope:** off-street parking lots and garages; multiple countries and currencies; reservations; monthly permits for individuals and companies; EV charging; valet service; violations and incidents; cash handling; maintenance; notifications; auditing; a desktop GUI for staff and customers.');
  p('**Out of scope:** on-street enforcement (booting, towing, patrol routes), loyalty-point schemes (a wallet is only a payment method, FR-52), sales resellers, fine appeals, and physical hardware control. Devices are represented as data only.');
  h2('1.3 Definitions');
  table(['Term', 'Meaning'], [
    ['Operator', 'An operating company that runs parking lots. Each country has its own operating company, and the country companies report to a head office (in Egypt)'],
    ['Session', 'One stay of one vehicle in one space, from entry to exit'],
    ['Tariff', 'A set of price rules valid for a period and attached to a zone'],
    ['Reservation', prepaid ? 'A booked space for a set time window and a given vehicle, paid when it is booked'
      : deposit ? 'A booked space for a set time window and a given vehicle, held by a booking fee paid when it is booked'
      : 'A booked space for a set time window and a given vehicle, paid at exit with the session'],
    ['Premium parking', 'A space type with a higher price multiplier (FR-09)'],
    ['Permit', 'A monthly parking right bought under a subscription plan'],
    ['No-show', 'A reservation whose window ended without any session using it'],
    ['ANPR', 'Automatic number plate recognition by camera'],
    ['Real time', "A space's status is updated in the same database transaction as the event that changes it (sensor reading, entry, exit), by a trigger. Changes caused only by the clock (a reservation window or a space block starting or ending) are applied by a scheduled job"],
    ['App', 'The customer screens of the PLMS desktop GUI (FR-69); there is no separate mobile app'],
    ['Exclusive arc', 'A rule that exactly one (or at most one, or at least one) of several foreign keys is filled'],
    ['Derived value', 'A value computed by a query or view from other data instead of being stored'],
  ], [2400, 7346]);
  h2('1.4 References');
  bullets([
    'Database Systems Course (CNC 314), Mini-Project specification (Fall 2026), project 2: Parking Lot Management System, with the official project description.',
    'Elmasri, R. and Navathe, S. B., Fundamentals of Database Systems, Pearson (course textbook): ER and EER modeling, ER-to-relational mapping, normalization, relational algebra.',
    'Database Systems lectures and labs, Dr. Mohamed Issa, E-JUST, Fall 2026.',
    'Oracle Database SQL Language Reference, for constraint, trigger, view, synonym, role and privilege syntax.',
    'The other documents of this hand-in: R2 ERD (A3), R3 mapping and normalization, R3 data dictionary, R3 SQL coding with database-state screenshots, R4 reports with relational algebra, and the Bonus report.',
  ]);

  // ---------- 2 ----------
  h1('2. Business Context');
  h2('2.1 Business story');
  p('The Operator runs lots in several countries, with its head office in Egypt. Each country charges in its own currency, and head office needs revenue in one reporting currency, which requires exchange rates. Drivers pay at exit at the kiosk or at the cashier. A driver can also register at the kiosk and then enter and leave by scanning a QR pass. Customers use the GUI to read their own reservations, permits and sessions; staff book and sell them, and the kiosk takes the fee of a stay. Mall merchants validate parking for their customers. Companies rent spaces for their staff. Management adjusts prices by area, time and event.');
  h2('2.2 Business requirements (objectives)');
  table(['ID', 'Objective'], [
    ['BO-1', 'Show which spaces are free or occupied in every lot in real time'],
    ['BO-2', 'Charge the correct fee automatically and record every payment'],
    ['BO-3', 'Increase revenue through reservations, monthly plans and event pricing'],
    ['BO-4', 'Reduce revenue leakage (manual gate openings, lost tickets, unpaid fines, cash variance)'],
    ['BO-5', 'Give management occupancy and revenue analytics to optimize utilization and pricing'],
    ['BO-6', 'Keep an auditable record of sensitive actions'],
  ], [1400, 8346]);
  h2('2.3 Assumptions and constraints');
  bullets([
    '**A-1** The DBMS is Oracle (Oracle Database Free, developed in SQL Developer). Synonyms, roles, GRANT and REVOKE are used for access control.',
    '**A-2** The reporting currency is EGP.',
    '**A-3** Tariffs and amounts shown in examples are illustrative sample data, not real prices.',
    '**A-4** The team has six members. The course TA approved this, although the specification asks for groups of five; the TA and the approval date are written on the cover page.',
    '**A-5** The space of a session is known at entry: the cashier records the entry and assigns it, or it is the space whose sensor first reports the vehicle, or the kiosk assigns it at a QR entry (a free space, or the space of a driver\'s paid reservation). A session is always recorded with its space.',
    '**C-1** Deliverables: R1 requirements and stakeholders; R2 entity-relationship diagram printed on A3; R3 schema and data dictionary; R4 SQL (DQL) reports with output screenshots and the relational algebra of each query; and the bonus items: a GUI with all DML statements, enhancements to the GUI or database, views and synonyms, and user control.',
    '**C-2** All documents are handed in as a hard copy with a cover page holding a table of the team leader and the team members (name, student ID, lab), and are discussed with the TA in the lab at practical and theoretical levels.',
  ]);

  // ---------- 3 ----------
  h1('3. Stakeholders and Their Requirements');
  const stake = [
    ['Customer (driver)', 'Registers, parks, reserves, buys permits, charges an EV, pays fees and fines, receives notifications. Wants a free space quickly and a fee they can check', 'FR-15, FR-21, FR-23, FR-32, FR-33, FR-40 to FR-52, FR-62, FR-70, FR-71'],
    ['Corporate account manager', 'Rents spaces and access tags for employee vehicles. Has no login: the finance officer records the account, its allocations and its permits. Wants a fixed monthly bill and a guaranteed number of spaces', 'FR-28 to FR-30, FR-49'],
    ['Operator management', 'Head-office managers set prices and vehicle classes; analysts read analytics across countries. Both use revenue and occupancy figures to adjust prices', 'FR-01 to FR-05, FR-31, FR-35 to FR-39, FR-66 to FR-68, FR-72'],
    ['Lot manager', 'Runs one lot: spaces, devices, staff, blocks, blacklist, incidents. Watches the lot on the live map and controls its staff', 'FR-06 to FR-14, FR-16, FR-24, FR-25, FR-27, FR-61, FR-72'],
    ['Cashier', 'Records entries and exits, takes cash and card payments, keeps a drawer, handles lost tickets, overrides and merchant vouchers at exit. Must close exits quickly and end each shift with a balanced drawer', 'FR-17, FR-22, FR-41, FR-43, FR-44, FR-52, FR-57, FR-72'],
    ['Gate attendant', 'Works at the gates: issues entry tickets, takes lost-ticket reports, records gate overrides. Handles no money and records no sessions. Reads the open sessions of the lot and the live map', 'FR-22, FR-41, FR-43, FR-72'],
    ['Valet attendant', 'Parks and returns customer cars from the list of open valet requests', 'FR-42'],
    ['Enforcement officer', 'Issues violations and reports offenders for the blacklist. Looks up the vehicle and its owner from the plate', 'FR-27, FR-59, FR-60'],
    ['Maintenance technician', 'Services devices and spaces from the list of open tasks of the lot', 'FR-16, FR-18 to FR-20'],
    ['Finance officer', 'Invoices, refunds, reconciliation, tax; records corporate accounts and merchants. Relies on payments that add up and an audit trail', 'FR-52 to FR-58'],
    ['Merchant', 'Validates parking for its customers. Has no login: the finance officer registers the merchant and issues its vouchers, and the cashier redeems a voucher at exit. Its vouchers are accepted only in its own lot', 'FR-34'],
    ['System administrator', 'Accounts, roles, audit, GUI access. Decides who may do what', 'FR-26, FR-63 to FR-65, FR-69, FR-72'],
  ];
  table(['Stakeholder', 'Description and needs', 'Main requirements'], stake, [2100, 4246, 3400]);
  p('Every functional requirement from FR-01 to FR-72 has at least one stakeholder in this table. Section 8 maps each stakeholder to its login, job role and Oracle role.');
  S.push({ t: 'stakeCheck', stake });

  // ---------- 4 ----------
  h1('4. Functional Requirements');
  p('Priority: M (must have) and S (should have). "The system shall" is implied in every row.');
  const fr = (title, rows) => { h2(title); table(['ID', 'Requirement', 'Pri'], rows, [1000, 8146, 600]); };
  fr('4.1 Organization and geography', [
    ['FR-01', 'Store the operators (operating companies), each with its registration country, one or more phone numbers and an optional head-office link to another operator (never itself)', 'M'],
    ['FR-02', 'Store countries, each with one currency; store cities (holding the time zone) and districts; a country may be stored before any of its cities', 'M'],
    ['FR-03', 'Store exchange rates between two different currencies by date, unique per currency pair and date', 'M'],
    ['FR-04', 'Store tax rates per country and apply them to payments', 'M'],
    ['FR-05', 'Give each district a demand level (Low, Medium, High) set by management as an analytics label; it is stored for analysis and does not change the price', 'M'],
  ]);
  fr('4.2 Facilities and spaces', [
    ['FR-06', 'Store lots under districts, with a name, address and status, and the operator that runs each lot', 'M'],
    ['FR-07', 'Store operating hours per lot and weekday as opening and closing minutes after midnight; a lot open 24 hours has 0 to 1440, and a closed day has no row', 'M'],
    ['FR-08', 'Organize each lot as levels, then zones, then spaces; space numbers are unique within a zone', 'M'],
    ['FR-09', 'Store space types (standard, premium, accessible, EV bay), each with a price multiplier', 'M'],
    ['FR-10', 'Store gates per lot (entry, exit or both)', 'M'],
    ['FR-11', 'Keep a current status for each space (available, occupied, reserved, blocked, out of service); allowed transitions are in 5.2', 'M'],
    ['FR-12', 'Log every space status change, whether reported by a sensor or entered by staff, with its time and the source sensor, if any, for analytics', 'M'],
    ['FR-13', 'Allow planned space blocks (maintenance, event, VIP) with start, end and reason', 'M'],
    ['FR-14', 'Compute lot, level and zone capacity from the spaces; do not store it', 'M'],
    ['FR-15', 'Store amenities (covered parking, CCTV, EV charging and similar) and let customers filter lots by them', 'S'],
  ]);
  fr('4.3 Devices and maintenance', [
    ['FR-16', 'Store devices as one supertype with subtypes camera, payment kiosk, EV charger and space sensor (disjoint, partial); a sensor may be moved to another space (BR-20)', 'M'],
    ['FR-17', 'Record each ANPR event with its camera and the session it opened, if any (exit reads and refused entries open none)', 'M'],
    ['FR-18', 'Record maintenance tasks for a device or a space (exactly one)', 'M'],
    ['FR-19', 'Record each maintenance visit with the technician who did it', 'M'],
    ['FR-20', "Derive a device's last service date from the maintenance log", 'M'],
    ['FR-21', 'Record EV charging sessions with energy used and the cost at that time', 'S'],
    ['FR-22', 'Record manual gate overrides with type, reason and the employee who authorized it, linked to the session it affects, if any', 'M'],
  ]);
  fr('4.4 People and access', [
    ['FR-23', 'Store customers with one or more phone numbers; the national ID is optional so foreigners can register', 'M'],
    ['FR-24', 'Store employees with a job role and an optional supervisor; lot is optional for head-office staff', 'M'],
    ['FR-25', 'Store shifts and assign employees to shifts by date', 'M'],
    ['FR-26', 'Store GUI logins; each login belongs to exactly one employee or one customer. Merchants and corporate account managers have no login (Section 8). Five wrong passwords within 15 minutes lock the account for the rest of that window', 'M'],
    ['FR-27', 'Keep a blacklist of vehicles or customers (at least one), recording who added the entry', 'M'],
    ['FR-28', 'Store access credentials (RFID tag, card, QR) with type, serial number, expiry and status', 'M'],
    ['FR-29', 'Replace a lost credential by issuing a new one for the same permit', 'S'],
    ['FR-30', "Store corporate accounts with their country, and corporate space allocations per lot with quota, monthly fee, start and end dates and whether overflow is allowed. The monthly fee is billed each month as an invoice line on the corporate account's invoice; the quota counts the account's active monthly permits in that lot (BR-12)", 'M'],
  ]);
  fr('4.5 Vehicles', [
    ['FR-31', 'Store vehicle types and vehicle models; models carry dimensions and the type; each type has a generic "Unknown" model (BR-17)', 'M'],
    ['FR-32', 'Store vehicles with plate number and country; the pair is unique; the type comes through the model', 'M'],
    ['FR-33', 'Store customer-vehicle ownership with start date, so ownership history is kept', 'M'],
  ]);
  fr('4.6 Pricing', [
    ['FR-34', "Store merchants and validation vouchers; a voucher is valid only for the merchant's own lot", 'M'],
    ['FR-35', 'Store tariffs attached to a zone, with validity dates and a daily maximum', 'M'],
    ['FR-36', 'Store duration-based tariff rules and a fee multiplier per vehicle type; the space-type multiplier is stored on the space type (FR-09)', 'M'],
    ['FR-37', 'Store peak periods with their surcharge, holidays (unique per country and date) with their price factor, and special events', 'M'],
    ['FR-38', 'Store event allocations: spaces and flat rate per lot for each event', 'M'],
    ['FR-39', 'Store discounts (percentage or fixed, never both) and coupons', 'M'],
  ]);
  fr('4.7 Sessions and tickets', [
    ['FR-40', 'Create a session at entry for a vehicle in a space, recording the tariff valid at entry, which stays fixed for the whole stay (BR-14), and the reservation or permit the stay uses, if any (at most one). The entry gate is not recorded (BR-21)', 'M'],
    ['FR-41', 'Issue an entry ticket with a unique number and a status (Active, Void); a session may have no ticket (permit or ANPR entry)', 'M'],
    ['FR-42', "Record valet requests and bill the valet fee on the session's payment", 'S'],
    ['FR-43', 'Record a lost-ticket report against the ticket, with the employee who verified the driver and the penalty', 'M'],
    ['FR-44', 'Refuse entry to blacklisted vehicles', 'M'],
    ['FR-45', 'Compute the fee at exit using the fee formula in BR-01, BR-13, BR-14 and BR-15', 'M'],
  ]);
  fr('4.8 Reservations and monthly parking', [
    ['FR-46', prepaid ? "Store reservations of a space for a customer's vehicle (the plate is given at booking), with start and end (end after start), the quoted price paid at booking, which applies the vehicle-type and space-type multipliers of BR-01, and cancellation data (time, reason, penalty)"
      : deposit ? "Store reservations of a space for a customer's vehicle (the plate is given at booking), with start and end (end after start), the booking fee paid at booking, the quoted price, which applies the vehicle-type and space-type multipliers of BR-01, and cancellation data (time, reason, penalty)"
      : "Store reservations of a space for a customer's vehicle (the plate is given at booking), with start and end (end after start), the quoted price, which applies the vehicle-type and space-type multipliers of BR-01, and cancellation data (time, reason, penalty)", 'M'],
    ['FR-47', 'Block overlapping reservations for the same space', 'M'],
    ['FR-48', 'Treat a reservation that was not cancelled, whose end time has passed and that no session used, as a no-show', 'M'],
    ['FR-49', 'Store subscription plans, each covering one lot, and permits with start date, end date and status (active, suspended, cancelled); each permit is held by exactly one customer or one corporate account', 'M'],
    ['FR-50', 'Store the vehicles allowed on a permit (one to three), with one primary vehicle and add and remove dates', 'M'],
    ['FR-51', "Store each plan's capacity (the maximum number of active permits) and a waitlist for plans that are full", 'S'],
  ]);
  fr('4.9 Payments and finance', [
    ['FR-52', 'Record every payment with its payment method (cash, card, wallet), for exactly one of: session, reservation, permit or violation', 'M'],
    ['FR-53', 'Record each payment attempt as a transaction (declined, then approved), with the amount sent to the payment gateway', 'M'],
    ['FR-54', 'Record on each payment its base amount, a coupon or a discount (never both) with the discount value, and the tax amount', 'M'],
    ['FR-55', prepaid || deposit ? 'Store invoices and invoice lines as a legal snapshot; each line bills exactly one of a session, a reservation, a permit or one month of a corporate allocation, and the invoice total is the sum of its lines'
      : 'Store invoices and invoice lines as a legal snapshot; each line bills exactly one of a session, a permit or one month of a corporate allocation, and the invoice total is the sum of its lines', 'M'],
    ['FR-56', 'Store refunds per payment with the approving employee; a cash refund is paid at the drawer that took the payment (BR-18)', 'M'],
    ['FR-57', 'Store cashier drawer sessions: opening balance, counted balance, who reconciled; each cash payment is linked to the drawer session that took it, so the expected balance can be computed', 'M'],
    ['FR-58', 'Store kiosk cash collections (coins, bills, canister) with the collecting employee', 'M'],
  ]);
  fr('4.10 Violations, notifications and audit', [
    ['FR-59', 'Store violation types and violations, with the issuing employee, the fine amount at issue and any number of photos as evidence', 'M'],
    ['FR-60', 'Derive paid or unpaid status of a violation from its payment', 'M'],
    ['FR-61', 'Store incident types and incidents reported by an employee, each at a lot, with the vehicle involved, if any, and any number of photos', 'M'],
    ['FR-62', 'Store notifications linked to exactly one of a reservation, a permit or a violation; the recipient follows BR-19', 'M'],
    ['FR-63', 'Record in AUDIT_LOG who changed or deleted a price, fine, refund, payment amount or account status (30 tables), with Oracle user, application user and the key of the changed row; each wrong password is logged too', 'M'],
    ['FR-64', 'Enforce role-based access with Oracle roles (Section 8)', 'M'],
    ['FR-65', 'Provide views and synonyms for common reports', 'M'],
  ]);
  fr('4.11 Reporting', [
    ['FR-66', 'Produce occupancy analytics (Section 9)', 'M'],
    ['FR-67', 'Produce revenue reports by lot, country, vehicle type and period', 'M'],
    ['FR-68', 'Produce pricing and utilization reports that show where prices should change', 'M'],
  ]);
  fr('4.12 Application', [
    ['FR-69', 'Provide a desktop GUI (Python CustomTkinter with the oracledb driver) where staff and customers sign in through USER_ACCOUNT; staff run INSERT, UPDATE, DELETE and SELECT on the tables of their role (the administrator on the core tables, NFR-05), customers read their own reservations, permits and sessions; each user sees only the screens their role allows', 'M'],
    ['FR-70', 'Calculate the exit fee inside the database with a PL/SQL function that applies BR-01, so the kiosk quotes and charges exactly the fee that BR-01 defines', 'S'],
    ['FR-71', 'Provide a pay-on-foot kiosk screen: a driver without an account enters the plate or scans a QR pass, sees the fee, pays by card, cash or wallet and the exit is set. A driver can first register at the kiosk (name, e-mail, phone and plate; a plate already stored is refused) and receives the QR pass by e-mail; scanning it at entry opens the session and its ticket in a free space, or in the space of the driver\'s paid reservation. The QR text is MAKANY-QR, the customer number and the plate, separated by "|"; it is not an access credential (FR-28). The kiosk connects as its own Oracle user that can call only the kiosk package (quote, pay, register, QR entry, QR quote) and read the kiosk list; it can read or write no table', 'S'],
    ['FR-72', 'Show a read-only live lot map in the staff GUI: one tile for every space with its status now and, for users who may read vehicles (administrator, cashier, floor staff), the plate and the minutes parked; a lot manager sees only the own lot and no plates, a head-office manager sees all lots', 'S'],
  ]);

  // ---------- 5 ----------
  h1('5. Business Rules');
  h2('5.1 Pricing and payment rules');
  p('**BR-01 Fee formula.** The fee is calculated in this order:');
  steps([
    "Find the tariff of the space's zone that is valid at entry time. It stays fixed for the whole stay (BR-14).",
    'Take the duration price from the tariff rules, for each 24-hour block of the stay (BR-13).',
    'Multiply by the vehicle-type multiplier (from the vehicle-type rate) and by the space-type multiplier (stored on the space type).',
    "Event test, done once for the whole stay before any block is priced: if the stay overlaps a special event at the lot, the event's flat rate is the parking fee for the whole stay, steps 2, 3, 5 and 6 are skipped and the calculation continues at step 7 (BR-14).",
    'Apply the holiday factor, then the peak-period surcharge, as defined in BR-13.',
    "Cap each 24-hour block at the tariff's daily maximum.",
    'Add the blocks together, deduct the value of the free minutes from merchant vouchers (priced with the same tariff rules), then apply the discount or coupon.',
    'Add tax on the result and round the total to two decimal places, half up (as Oracle ROUND does).',
  ]);
  p('**Worked example 1** (illustrative values): 3 hours, SUV, holiday, premium space; the whole stay is inside a 10% peak period. No special event. The stay is one block of 180 minutes. Duration price 50.00; × 1.25 (SUV) × 1.50 (premium space) = 93.75; × 1.20 (holiday) = 112.50; peak surcharge 112.50 × 10/100 × 180/180 = 11.25, giving 123.75; below the 200.00 daily maximum; no voucher or coupon; tax at 14% is 17.33. Total = 141.08 EGP.');
  p('**Worked example 2** (partial peak): the same stay from 3:00 PM to 6:00 PM, with the peak period from 5:00 PM to 8:00 PM, so 60 of the 180 minutes are in the peak. Up to the holiday factor it is 112.50; peak surcharge 112.50 × 10/100 × 60/180 = 3.75, giving 116.25; tax at 14% is 16.28. Total = 132.53 EGP.');
  p('**Worked example 3** (special event): a 30-hour stay that overlaps a concert at the lot whose flat rate is 150.00. The event test (step 4) applies, so no blocks are priced: the parking fee is 150.00 once for the whole stay, not per block; tax at 14% is 21.00. Total = 171.00 EGP.');
  p('**BR-02 One payment per session.** A session is paid once, at exit, for everything it still owes: the parking fee not covered by a reservation or permit (BR-15), charging cost, valet fee and lost-ticket penalty. Fines are paid separately, so a payment may point to a violation.');
  p('**BR-03 Exclusive arc.** A payment pays for exactly one of session, reservation, permit or violation (CHECK constraint). All 12 exclusive-arc CHECK constraints are listed in Section 6.');
  p('**BR-04 Historical snapshots.** These 8 values are stored as they were when the event happened, so a later price or layout change does not alter an old record: PAYMENT.base_amount and PAYMENT.discount_value; VIOLATION.fine_amount; INVOICE_LINE.line_amount; RESERVATION.quoted_price; CHARGING_SESSION.charging_cost; PARKING_SESSION.tariff_id (the tariff valid at entry); SPACE_OCCUPANCY_LOG.parking_space_id (the space at the time of the event, BR-20). Two further payment values can be derived but are kept on purpose, see BR-05.');
  p("**BR-05 Derived values are not stored.** The 16 derived attributes drawn as dashed ovals in the ERD are computed by queries or views: a session's duration and its state (Open or Closed); a reservation's state; whether a permit has expired; a payment's total amount; a coupon's use count; a corporate allocation's quota used; a waitlist position; whether a ticket is lost; an invoice's total (the sum of its lines); lot, level and zone capacity; a device's last service date; a violation's payment status; and a cash drawer session's expected balance. The previous status of a space is also computed, with LAG() over the occupancy log. Four values that could be derived are stored on purpose: PARKING_SPACE.space_status and DEVICE.parking_lot_id (kept correct by triggers), PAYMENT.tax_amount (the legally rounded receipt amount; its TAX rate row is frozen by R20) and PAYMENT_TRANSACTION.amount (the amount sent to the gateway, equal to the payment total). A data check recomputes the last two for every row.");
  p('**BR-06 Reservations.** End time is after start time; two reservations for one space may not overlap.');
  p("**BR-07 Vouchers.** A merchant voucher applies only to sessions in the merchant's lot.");
  p('**BR-08 Tariff link.** A tariff belongs to a zone. A zone has one tariff valid at any time.');
  p('**BR-09 Permit vehicles.** A permit lists one to three vehicles, but only one of them may be inside at a time.');
  p('**BR-10 Blacklist.** A blacklist entry names a vehicle, a customer, or both.');
  p('**BR-11 Discounts.** A discount has a percentage or a fixed amount, never both.');
  p("**BR-12 Corporate allocation.** The space quota of an allocation is the number of the corporate account's active monthly permits whose plan is in the allocation's lot. A company may exceed its quota only when its allocation allows overflow. The allocation's monthly fee is billed each month as an invoice line on the corporate account's invoice. Allocation periods of one account in one lot do not overlap.");
  p("**BR-13 Multi-day stays.** A stay is split into consecutive 24-hour blocks counted from entry time; the last block may be shorter. The special-event test (step 4 of BR-01) is done once, before the blocks are priced; when no event applies, steps 2, 3, 5 and 6 of BR-01 are calculated for each block using the same tariff. The holiday factor applies to a block when the block's start date, in the lot's local time, is a public holiday of the lot's country. The peak-period surcharge of a block is: block price after the holiday factor × surcharge_pct / 100 × (minutes of the block inside the peak period ÷ minutes of the block); when a block touches several peak periods, their surcharges are added. The daily maximum caps each block separately. Example: a 36-hour stay from Tuesday 10:00 AM has block 1 (Tuesday 10:00 AM to Wednesday 10:00 AM) and block 2 (Wednesday 10:00 AM to 10:00 PM); if Wednesday is a holiday, only block 2 receives the holiday factor.");
  p("**BR-14 Timing of tariff and events.** The tariff valid at entry is recorded on the session and used for the whole stay, even if a newer tariff becomes valid during it. Special events and holidays are evaluated at exit against the actual entry and exit times. A special event applies when the stay overlaps the event window at any time, including an event that starts after entry or ends before exit. The event's flat rate is charged once per stay, not per block. If several events overlap the stay, only the event that starts first applies.");
  if (prepaid) {
    p("**BR-15 Covered stays.** A session that uses an active permit for its lot owes no parking fee. A session that uses a reservation owes no parking fee for the reserved window, which was paid at booking; the minutes of the stay outside the window (early arrival or overstay) are charged by BR-01 as one stay of that length: the price band follows the total of those minutes, while the holiday factor, the peak surcharge and a special event are judged at the real time of each part. Charging cost, valet fee and lost-ticket penalty are always charged. When a session owes nothing, no payment is recorded for it.");
        p('**BR-16 Booking, cancellation and no-show.** A reservation is Booked only when its booking payment has an Approved transaction; a reservation without an approved payment is not Booked and does not hold the space. A reservation cancelled before its start is refunded the amount paid (the quoted price plus tax) minus the cancellation penalty (a percentage of the quoted price, before tax), recorded as a refund of the reservation payment. A cancellation recorded after the start time (during the 30-minute grace period) releases the space but is treated as a no-show: it is not refunded. The space returns to Available 30 minutes after the window starts if no session has used the reservation (the grace period).');
    p('**Example** (illustrative values): a reservation for 10:00 AM to 1:00 PM was paid 90.00 EGP at booking. The car enters at 10:05 AM and exits at 2:00 PM. The session owes only the 60 minutes after 1:00 PM, priced by BR-01, plus any extras.');
  } else if (deposit) {
    p('**BR-15 Covered stays.** A session that uses an active permit for its lot owes no parking fee. A session that uses a reservation owes the full fee by BR-01, minus the booking fee paid at booking. Charging cost, valet fee and lost-ticket penalty are always charged. When a session owes nothing, no payment is recorded for it.');
    p('**BR-16 Booking, cancellation and no-show.** A reservation is Booked only when its booking fee has an Approved transaction. The booking fee is not refunded on cancellation or no-show. The space returns to Available 30 minutes after the window starts if no session has used the reservation (the grace period).');
  } else {
    p("**BR-15 Covered stays.** A session that uses an active permit for its lot owes no parking fee. A session that uses a reservation owes the reservation's quoted price for the reserved window, on the session payment at exit; minutes outside the window are charged by BR-01 as one stay of that length. Charging cost, valet fee and lost-ticket penalty are always charged. When a session owes nothing, no payment is recorded for it.");
    p('**BR-16 Cancellation and no-show.** A payment points to a reservation only for a cancellation penalty or a no-show charge. The space returns to Available 30 minutes after the window starts if no session has used the reservation (the grace period).');
  }
  p('**BR-17 Unknown vehicle models.** Each vehicle type has one generic model named "Unknown <type>" (for example "Unknown SUV"). A walk-in vehicle whose make or model is not in the catalogue is stored with the generic model of its vehicle type, so the type, and so the fee, is always known.');
  p("**BR-18 Cash refunds.** A refund of a cash payment is paid out at the cash drawer that took the payment, so the drawer session's expected balance is its opening balance plus its cash payments minus the cash refunds of those payments (report 14).");

  h2('5.2 Lifecycle and state rules');
  p('States marked derived are computed from dates or related rows and are not stored (BR-05). The transition rules below are enforced as follows: the rules in section 6 by database triggers (R01 to R27, except R23, which the application keeps); the rest, such as "a closed session is never reopened", "exit requires an approved payment or an override", "Lost and Void are final" and the permit and reservation status changes, by the screens of the GUI and by the kiosk package (PKG_KIOSK), which only closes a stay after its payment is saved. A person with direct UPDATE rights on a table (the cashier on PARKING_SESSION.exit_time) is trusted to follow them; making these final transitions trigger-proof is listed as a known limit in the Bonus report.');
  table(['Object', 'States', 'Allowed transitions and rules'], [
    ['Parking space', 'Available, Reserved, Occupied, Blocked, Out of service (stored)', 'Available to Reserved when a reservation window starts; Available or Reserved to Occupied on entry; Reserved back to Available on cancellation or at the end of the 30-minute grace period (BR-16); Occupied to Available on exit. Available to Blocked when a space block starts; Available to Out of service when a maintenance task for the space is opened. A space block or a maintenance task never evicts a vehicle: an occupied space keeps showing Occupied and becomes Blocked or Out of service when the vehicle exits. A block cannot be created over a space that has an active reservation in the same period until that reservation is cancelled. Blocked returns to Available when the block ends; Out of service returns to Available when the maintenance task is completed. Every change is logged (FR-12).'],
    ['Parking session', 'Open, Closed (derived from the exit time)', 'A session is Open from entry until an exit time is recorded, then Closed. Exit requires an approved payment for the session when it owes an amount (BR-02, BR-15), or a gate override recorded with an authorizing employee. A Closed session is never reopened.'],
    ['Ticket', 'Active, Void (stored); Lost (derived)', 'After a normal exit the session closes and the ticket status stays Active (the closed session shows it was used). Active to Void when cancelled by staff. A ticket with a lost-ticket report is Lost. Lost and Void are final.'],
    ['Reservation', 'Booked, Cancelled, Used, No-show (all derived)', 'A reservation counts as Booked only when its booking payment has an Approved transaction (BR-16). Cancelled when cancellation time, reason and penalty are recorded; a cancelled reservation cannot be restored. A reservation linked to a session is Used. A reservation that is not cancelled, whose end time has passed and that no session used, is a No-show; a cancellation after the start time is treated as a no-show for refunds. Otherwise it is Booked.'],
    ['Monthly permit', 'Active, Suspended, Cancelled (stored); Expired (derived from the end date)', 'Active to Suspended and Suspended back to Active are allowed until the end date; Active or Suspended to Cancelled is final. A Suspended, Cancelled or Expired permit cannot open a gate. Renewal creates a new permit.'],
    ['Payment transaction', 'Declined, Approved (stored)', 'A payment may have several Declined transactions followed by one Approved transaction; the payment is settled when one transaction is Approved. An Approved transaction is final; money is returned only through a refund record.'],
  ], [1700, 2300, 5746]);

  h2('5.3 Operational rules');
  p("**BR-19 Notification recipient.** A notification about a reservation goes to the reservation's customer; about a permit, to the permit's customer or to the corporate account's contact; about a violation, to the vehicle's current registered owner (the ownership row with no end date). If the vehicle has no registered owner, no notification is sent.");
  p('**BR-20 Sensor moves.** A sensor can be moved to another space. Each occupancy log row keeps the space of the event at the time it happened; when a sensor writes the row, a trigger checks that this is the sensor\'s current space. A row with no sensor is a manual change by staff.');
  p('**BR-21 Entry gate.** The gate a session entered through is not recorded. A gate is recorded only for a gate override and, through the camera, for a plate read.');

  // ---------- 6 ----------
  h1('6. Data Requirements');
  p('The model has 78 tables in 11 groups, all in scope: 71 entity types (4 of them weak) + 3 M:N relationship tables (LOT_AMENITY, VEHICLE_TYPE_RATE, EVENT_ALLOCATION) + 4 multivalued-attribute tables (OPERATOR_PHONE, CUSTOMER_PHONE, VIOLATION_PHOTO, INCIDENT_PHOTO) = 78. The ERD has 121 relationship types; the schema (R3) has 433 columns and 132 foreign keys.');
  table(['Group', 'Tables', '#'], [
    ['A. Company and geography', 'PARKING_OPERATOR, OPERATOR_PHONE, COUNTRY, CURRENCY, EXCHANGE_RATE, CITY, DISTRICT, TAX', '8'],
    ['B. Facility', 'PARKING_LOT, OPERATING_HOURS, PARKING_LEVEL, PARKING_ZONE, SPACE_TYPE, PARKING_SPACE, GATE, SPACE_BLOCK, AMENITY, LOT_AMENITY', '10'],
    ['C. Devices and maintenance', 'DEVICE, CAMERA, PAYMENT_KIOSK, EV_CHARGER, SENSOR, CHARGING_SESSION, PLATE_RECOGNITION_EVENT, GATE_OVERRIDE, MAINTENANCE_TASK, MAINTENANCE_LOG', '10'],
    ['D. People', 'CUSTOMER, CUSTOMER_PHONE, CORPORATE_ACCOUNT, CORPORATE_ALLOCATION, EMPLOYEE, SHIFT, EMPLOYEE_SHIFT, BLACKLIST, USER_ACCOUNT', '9'],
    ['E. Vehicles', 'VEHICLE_TYPE, VEHICLE_MODEL, VEHICLE, CUSTOMER_VEHICLE', '4'],
    ['F. Sessions and tickets', 'PARKING_SESSION, TICKET, LOST_TICKET_REPORT, VALET_REQUEST, SPACE_OCCUPANCY_LOG', '5'],
    ['G. Pricing', 'TARIFF, TARIFF_RULE, VEHICLE_TYPE_RATE, PEAK_PERIOD, HOLIDAY, SPECIAL_EVENT, EVENT_ALLOCATION, DISCOUNT, COUPON, MERCHANT, VALIDATION_VOUCHER', '11'],
    ['H. Reservations and monthly parking', 'RESERVATION, SUBSCRIPTION_PLAN, MONTHLY_PERMIT, PERMIT_VEHICLE, ACCESS_CREDENTIAL, WAITLIST', '6'],
    ['I. Payments and cash', 'PAYMENT, PAYMENT_TRANSACTION, INVOICE, INVOICE_LINE, REFUND, CASH_DRAWER_SESSION, CASH_COLLECTION', '7'],
    ['J. Violations and incidents', 'VIOLATION_TYPE, VIOLATION, VIOLATION_PHOTO, INCIDENT_TYPE, INCIDENT, INCIDENT_PHOTO', '6'],
    ['K. System', 'NOTIFICATION, AUDIT_LOG', '2'],
    ['**Total**', '', '**78**'],
  ], [2700, 6446, 600]);
  S.push({ t: 'entityCheck' });
  p('**Location hierarchy:** Country > City > District > Lot > Level > Zone > Space.');
  p('**Modeling rules adopted:**');
  bullets([
    'LEVEL and ZONE are named PARKING_LEVEL and PARKING_ZONE, because LEVEL is an Oracle reserved word.',
    'Every strong entity table has one key named <entity>_id (for example violation_type_id, audit_log_id); natural keys, such as plate number with country, are kept as UNIQUE constraints.',
    'The 11 composite primary keys follow the mapping step of each table: the 4 weak entities (OPERATING_HOURS, TARIFF_RULE, HOLIDAY, INVOICE_LINE) use the owner key plus the partial key (step 2); the 3 M:N tables (LOT_AMENITY, VEHICLE_TYPE_RATE, EVENT_ALLOCATION) use the two foreign keys together (step 5); the 4 multivalued-attribute tables (OPERATOR_PHONE, CUSTOMER_PHONE, VIOLATION_PHOTO, INCIDENT_PHOTO) use the owner key plus the value (step 1).',
    'Identifiers (table, column, constraint, index and trigger names) are at most 30 characters, for compatibility with older Oracle versions; constraint names use short forms such as FK_OCC_LOG_DEVICE.',
    'Oracle has no TIME type; times of day are stored as minutes after midnight (0 to 1440). A lot open 24 hours has opening minute 0 and closing minute 1440; there is no separate 24-hour flag.',
    'Cancellation data is stored on RESERVATION, because a reservation is cancelled at most once. Every space status change, from a sensor or from staff, is a row of SPACE_OCCUPANCY_LOG (FR-12, BR-20).',
    'AUDIT_LOG identifies the changed row by two atomic columns: record_id (the first key column) and record_key2 (the second key column, empty for one-column keys).',
    'Transitive attributes are dropped to keep 3NF (for example VEHICLE.vehicle_type_id, TARIFF.currency_id, WAITLIST.lot_id).',
    'DEVICE is a disjoint, partial specialization (EER, Elmasri ch. 4), mapped as a DEVICE table plus one table per subtype that shares the DEVICE key. A device that is not a camera, kiosk, charger or sensor (for example a barrier arm) is a plain DEVICE row.',
  ]);
  p('**Exclusive choices (12 CHECK constraints).** Each is a CHECK on one row, written with the CASE pattern (CASE WHEN a IS NOT NULL THEN 1 ELSE 0 END) + (CASE WHEN b IS NOT NULL THEN 1 ELSE 0 END) + ..., compared with = 1 (exactly one), <= 1 (at most one) or >= 1 (at least one):');
  table(['Table', 'Rule', 'Source'], [
    ['PAYMENT', 'Exactly one of session, reservation, permit, violation', 'BR-03, FR-52'],
    ['PAYMENT', 'At most one of coupon, discount', 'FR-54'],
    ['PAYMENT', 'At most one of kiosk, cash drawer session', 'FR-57'],
    ['PARKING_SESSION', 'At most one of reservation, permit', 'FR-40'],
    ['MONTHLY_PERMIT', 'Exactly one of customer, corporate account', 'FR-49'],
    ['INVOICE', 'Exactly one of customer, corporate account', 'FR-55'],
    ['INVOICE_LINE', 'Exactly one of session, reservation, permit, corporate allocation', 'FR-55, BR-12'],
    ['NOTIFICATION', 'Exactly one of reservation, permit, violation', 'FR-62'],
    ['MAINTENANCE_TASK', 'Exactly one of device, space', 'FR-18'],
    ['USER_ACCOUNT', 'Exactly one of employee, customer', 'FR-26'],
    ['BLACKLIST', 'At least one of vehicle, customer', 'BR-10, FR-27'],
    ['DISCOUNT', 'Exactly one of percentage, fixed amount', 'BR-11, FR-39'],
  ], [2400, 5546, 1800]);
  p('**Rules enforced by triggers or the application (27).** A CHECK constraint sees one row only, so rules that compare rows or tables are enforced by the triggers below; R23 is enforced by the application, which saves a parent and its first child in one transaction. The R3 report prints the same list.');
  table(['ID', 'Rule', 'Source', 'Enforced by'], [
    ['R01', 'Two reservations for one space may not overlap in time', 'BR-06, FR-47', 'TRG_RESERVATION_OVERLAP'],
    ['R02', "One tariff per zone at a time: validity periods of a zone's tariffs may not overlap", 'BR-08', 'TRG_TARIFF_OVERLAP'],
    ['R03', "A merchant voucher is redeemed only by a session in the merchant's lot", 'BR-07, FR-34', 'TRG_VOUCHER_LOT'],
    ['R04', 'Total refunds of a payment may not exceed the amount paid', 'FR-56', 'TRG_REFUND_TOTAL'],
    ['R05', 'A replacement credential belongs to the same permit as the one it replaces', 'FR-29', 'TRG_CREDENTIAL_SAME_PERMIT'],
    ['R06', "A session under a monthly permit is for a vehicle currently on that permit, in the plan's lot, while the permit is ACTIVE and inside its start and end dates", 'BR-09, FR-40, FR-50', 'TRG_SESSION_PERMIT'],
    ['R07', 'A session for a reservation uses the reserved space and the reserved vehicle, enters from 2 hours before to 30 minutes after the booked start (BR-16 grace), and the reservation is not cancelled and has an approved booking payment', 'FR-40, FR-46', 'TRG_SESSION_RESERVATION'],
    ['R08', "A session's tariff belongs to the zone of its space and is valid at entry time", 'BR-14', 'TRG_SESSION_TARIFF'],
    ['R09', 'A vehicle or customer on the blacklist cannot open a session while the entry is in force (added before the entry time and not lifted)', 'FR-44, BR-10', 'TRG_SESSION_BLACKLIST'],
    ['R10', "Active corporate permits in a lot may not exceed the allocation's quota unless overflow is allowed", 'BR-12', 'TRG_ALLOCATION_QUOTA'],
    ['R11', 'Allocations of one corporate account in one lot may not overlap in time', 'BR-12', 'TRG_ALLOCATION_OVERLAP'],
    ['R12', "Active permits of a plan may not exceed its maximum (then the customer joins the waitlist)", 'FR-51', 'TRG_PLAN_CAPACITY'],
    ['R13', "A permit covers at most the plan's maximum (at most 3) current vehicles, and a vehicle is on one current permit at a time (permits whose periods overlap)", 'BR-09, FR-50', 'TRG_PERMIT_VEHICLE_MAX'],
    ['R14', 'A coupon is used at most its maximum number of times and not after its expiry date', 'FR-39', 'TRG_COUPON_USES'],
    ['R15', "Device lot: a sensor's or EV charger's space, or a camera's gate, is in the device's lot", 'FR-16', 'TRG_DEVICE_LOT'],
    ['R16', "Disjoint specialization: a device's subclass row matches its device kind, so it is in at most one subclass", 'FR-16', 'TRG_DEVICE_SUBTYPE'],
    ['R17', "An occupancy row written by a sensor records that sensor's current space", 'FR-12', 'TRG_OCCUPANCY_SENSOR'],
    ['R18', "A charging session uses the charger of the parking session's space", 'FR-21', 'TRG_CHARGING_SPACE'],
    ['R19', 'The cached space status follows the latest occupancy row, open sessions, open maintenance tasks, active blocks and reservations; a block may not overlap a reservation', 'BR-05, FR-11', 'TRG_SPACE_STATUS + scheduled job'],
    ['R20', 'A TAX row cannot be updated once a payment refers to it (old receipts keep their rate)', 'FR-04, BR-04', 'TRG_TAX_FREEZE'],
    ['R21', "A payment's tax (valid on the payment date), kiosk and cash drawer belong to the country and lot of the item it pays; a drawer payment is in cash", 'FR-54, FR-57, FR-58', 'TRG_PAYMENT_PLACE'],
    ['R22', 'A gate override, plate read or invoice line refers to a session or item of the same lot or holder', 'FR-17, FR-22, FR-55', 'TRG_SAME_PLACE_CHECKS'],
    ['R23', 'Parents that must have children: a lot has levels, gates and opening hours; a level has zones; a zone has spaces; a tariff has rules; a payment has a transaction; an invoice has lines; a permit has a vehicle; a customer has a phone', 'FR-07, FR-08, FR-10, FR-23, FR-36, FR-50, FR-53, FR-55', 'Application + check query'],
    ['R24', "Only one of a permit's vehicles may be inside the lot at a time (no overlapping sessions on the same permit)", 'BR-09', 'TRG_PERMIT_ONE_INSIDE'],
    ['R25', 'A vehicle is in one place at a time and a space holds one vehicle at a time: sessions of the same vehicle, or of the same space, may not overlap in time, and a session without the reservation may not sit in a space during a paid reservation that has not been used, until 30 minutes after its start (BR-16)', 'FR-40, A-5', 'TRG_SESSION_OVERLAP'],
    ['R26', 'The price bands of one tariff may not overlap: a stay length falls in exactly one band (a gap is allowed and prices that length at 0, so bands should be contiguous)', 'BR-01', 'TRG_TARIFF_RULE_OVERLAP'],
    ['R27', 'Peak periods of one tariff on the same weekday may not overlap in time (a surcharge is not counted twice)', 'BR-01, BR-13', 'TRG_PEAK_OVERLAP'],
  ], [600, 3946, 1700, 3500]);
  S.push({ t: 'rulesCheck', n: 27, arcs: 12 });

  // ---------- 7 ----------
  h1('7. Non-Functional Requirements');
  const nfr = [
    'Data integrity: a primary key on every table, foreign keys for every relationship, NOT NULL on mandatory columns, and UNIQUE and CHECK constraints on every column with a restricted domain; the schema is in 3NF, and the deliberate snapshots and cached values are the ones listed in BR-04 and BR-05',
    'Passwords are stored as hashes, never as plain text (SHA-256 salted with the user name, computed inside Oracle; a production system would use a slow key-derivation function)',
    'Changes to prices, fines, refunds, payment amounts and account status are written to AUDIT_LOG by triggers on 30 tables; failed sign-ins are written by the login package',
    "Times are stored in the lot's local time (plain TIMESTAMP and DATE); CITY holds the time-zone name, used when times from different countries are shown or compared",
    'Every table holds realistic sample data (Egyptian and Saudi names, cities and addresses; EGP and SAR amounts), so every report returns results. Small reference tables hold 2 to 7 rows. The 8 core tables, which the GUI edits, hold from 4 rows (PARKING_LOT) to about 1,200 rows (PARKING_SESSION): PARKING_LOT, PARKING_SPACE, VEHICLE, CUSTOMER, PARKING_SESSION, RESERVATION, MONTHLY_PERMIT and PAYMENT',
    'Scripts run without errors on Oracle in this order: tables, constraints, indexes, triggers, sample data, exit-fee function, audit, views, roles, lot map, kiosk, optimizer statistics, users and synonyms',
    'Foreign keys and the columns used by the reports are indexed (82 foreign-key indexes and 12 query-optimization indexes); optimizer statistics are gathered after loading; the Bonus report shows 28 EXPLAIN PLAN cases (full scan against index, join methods, sorting)',
  ];
  table(['ID', 'Requirement'], nfr.map((t, i) => ['NFR-' + String(i + 1).padStart(2, '0'), t]), [1200, 8546]);

  // ---------- 8 ----------
  h1('8. Security and User Control');
  table(['Oracle role', 'Access'], [
    ['ROLE_ADMIN', 'All tables, views and procedures; manages accounts; reads AUDIT_LOG but cannot change it'],
    ['ROLE_MANAGER', 'Read and write on lot, space, staff and pricing data: tariffs, tariff rules, vehicle-type rates, peak periods, holidays, special events, event allocations, discounts and coupons. A lot manager is limited to its own lot through views; a head-office manager (no lot) sets prices for all lots'],
    ['ROLE_CASHIER', 'Sessions (also closing them), tickets, lost-ticket reports, valet requests, voucher redemption, gate overrides, payments, drawer sessions; no pricing changes'],
    ['ROLE_FLOOR', 'Gate attendants and valets, no money: read sessions; tickets, lost-ticket reports, valet requests and gate overrides; no payments, drawers, refunds or pricing'],
    ['ROLE_ENFORCEMENT', 'Violations, incidents and blacklist entries'],
    ['ROLE_MAINTENANCE', 'Maintenance tasks and logs; read on devices'],
    ['ROLE_FINANCE', 'Payments, invoices, refunds, exchange rates, tax, corporate accounts and allocations, merchants and vouchers; read on sessions'],
    ['ROLE_ANALYST', 'Read-only on report views'],
  ], [2600, 7146]);
  p('Each stakeholder signs in (or is represented) as follows. Logins are USER_ACCOUNT rows; job roles are the values of EMPLOYEE.job_role; the kind of user follows the course (Lecture 2, "Actors on the Scene").');
  table(['Stakeholder', 'Login', 'Job role', 'Oracle role', 'Kind of user'], [
    ['Customer (driver)', 'Customer account', 'None', 'None: the customer screens show only the customer\'s own rows (FR-69)', 'Parametric end user'],
    ['Corporate account manager', 'No login', 'None', 'None: represented by the finance officer', 'Indirect'],
    ['Operator management', 'Employee account', 'MANAGER (no lot) and ANALYST', 'ROLE_MANAGER (sets prices for all lots) and ROLE_ANALYST', 'Casual end user'],
    ['Lot manager', 'Employee account', 'MANAGER (with a lot)', 'ROLE_MANAGER (own lot)', 'Parametric end user'],
    ['Cashier', 'Employee account', 'CASHIER', 'ROLE_CASHIER', 'Parametric end user'],
    ['Gate attendant and valet', 'Employee account', 'ATTENDANT, VALET', 'ROLE_FLOOR', 'Parametric end user'],
    ['Driver at the kiosk', 'No login (the kiosk program connects as one fixed gateway user)', 'None', 'DEMO_KIOSK: only PKG_KIOSK and V_KIOSKS (FR-71)', 'Naive end user'],
    ['Enforcement officer', 'Employee account', 'ENFORCEMENT', 'ROLE_ENFORCEMENT', 'Parametric end user'],
    ['Maintenance technician', 'Employee account', 'TECHNICIAN', 'ROLE_MAINTENANCE', 'Parametric end user'],
    ['Finance officer', 'Employee account', 'FINANCE', 'ROLE_FINANCE', 'Parametric end user'],
    ['Merchant', 'No login', 'None', 'None: the finance officer issues its vouchers and the cashier redeems them', 'Indirect'],
    ['System administrator', 'Employee account', 'ADMIN', 'ROLE_ADMIN', 'Database administrator'],
  ], [1900, 1300, 1900, 3146, 1500]);
  p("Customers and staff log in through USER_ACCOUNT (thousands of customers cannot be Oracle users). Staff privileges use Oracle roles with GRANT and REVOKE. Views and synonyms expose report data without exposing base tables, so a role is granted SELECT on a view and reads it through a synonym without the schema prefix. Plain GRANT statements work at table and view level, not row level, so lot-level filtering is enforced through views that filter on the logged-in employee's lot, or in the application layer.");

  // ---------- 9 ----------
  h1('9. Report Requirements');
  p('Each report is written in SQL (DQL) with a screenshot of its output and its relational algebra, using the operators taught in the course: selection, projection, rename, joins (including outer joins), set operations, division and aggregate functions with grouping (ℱ). Relational algebra has no sorting operator, so an ORDER BY in a report only arranges the output and is not part of its relational algebra; computed columns (ratios, CASE labels) are noted beside the expression. There are 16 reports; report 3 has a daily and a monthly part (3a, 3b) and report 9 has a second query (9b).');
  table(['#', 'Report', 'SQL features'], [
    ['1', 'Current occupancy per lot and zone', 'JOIN, GROUP BY, COUNT'],
    ['2', 'Entries per hour of day per lot', 'JOIN, GROUP BY, COUNT, TO_CHAR'],
    ['3a', 'Daily revenue per lot, last 14 days', 'JOIN, SUM, COUNT, GROUP BY, date condition'],
    ['3b', 'Monthly revenue per lot, months above 1,000', 'JOIN, SUM, GROUP BY, HAVING'],
    ['4', 'Revenue per country in EGP', 'JOIN with exchange rates'],
    ['5', 'Revenue by vehicle type and space type', 'Multi-table JOIN'],
    ['6', 'Busiest lot(s): the lot(s) with the highest number of sessions', 'GROUP BY, COUNT, MAX in a subquery, JOIN'],
    ['7', "Sessions longer than twice their lot's average", 'Correlated subquery, AVG'],
    ['8', 'Customers with a permit and a reservation', 'INTERSECT'],
    ['9', 'Vehicles registered but never parked', 'MINUS'],
    ['9b', 'Vehicles that parked in every lot of Egypt', 'Relational division (double NOT EXISTS)'],
    ['10', 'Contact list of customers and employees', 'UNION'],
    ['11', 'Reservation no-show rate', 'Outer JOIN, CASE'],
    ['12', 'Permits expiring in 30 days', 'Date conditions'],
    ['13', 'Unpaid violations', 'NOT EXISTS'],
    ['14', 'Cashier drawer variance: counted vs expected (opening + cash payments - cash refunds, BR-18)', 'JOIN, SUM'],
    ['15', "Refunds by lot and payment method: each REFUND joined to its PAYMENT's method", 'JOIN, LEFT JOIN, GROUP BY, ratio'],
    ['16', "Under-used lots: average occupancy over the last 30 days below 40%, shown with the first-hour price of the lot's current tariff and the same price lowered by 10% (a suggestion only; no price is changed)", 'WITH step, LEFT JOIN, COUNT(DISTINCT)'],
  ], [700, 5546, 3500]);

  // ---------- 10 ----------
  h1('10. Traceability to the Official Description');
  table(['Phrase in the project description', 'Requirements', 'Main entities'], [
    ['Parking facilities, spaces', 'FR-06 to FR-14', 'PARKING_LOT, PARKING_LEVEL, PARKING_ZONE, PARKING_SPACE'],
    ['Vehicles', 'FR-31 to FR-33', 'VEHICLE_TYPE, VEHICLE_MODEL, VEHICLE'],
    ['Available and occupied spots across multiple lots, in real time', 'FR-11, FR-12, FR-16, FR-66, FR-72', 'SENSOR, SPACE_OCCUPANCY_LOG, view V_LOT_MAP'],
    ['Issues entry tickets', 'FR-40, FR-41, FR-43', 'PARKING_SESSION, TICKET'],
    ['Fees by duration and vehicle type', 'FR-35, FR-36, FR-45, BR-01', 'TARIFF, TARIFF_RULE, VEHICLE_TYPE_RATE'],
    ['Reservations for premium or monthly parking', 'FR-09, FR-46 to FR-51, BR-15, BR-16', 'SPACE_TYPE, RESERVATION, MONTHLY_PERMIT'],
    ['Records all payment transactions', 'FR-52 to FR-58', 'PAYMENT, PAYMENT_TRANSACTION'],
    ['Occupancy analytics and revenue reports', 'FR-66 to FR-68', 'SPACE_OCCUPANCY_LOG, PAYMENT'],
    ['Optimize utilization and pricing', 'FR-05, FR-37, FR-38, FR-68', 'DISTRICT, PEAK_PERIOD, SPECIAL_EVENT'],
    ['Bonus: GUI with all DML, enhancements, views and synonyms, user control', 'FR-21, FR-42, FR-63 to FR-65, FR-69 to FR-72, NFR-07', 'USER_ACCOUNT, report views, AUDIT_LOG, PKG_KIOSK, V_LOT_MAP'],
  ], [3200, 2900, 3646]);
  p('Premium parking is a space type with a higher price multiplier (FR-09). A customer reserves a premium space like any other space, and the quoted price applies its multiplier (FR-46).');

  // ---------- 11 ----------
  h1('11. Design Decisions Taken');
  const resDec = prepaid ? 'Paid at booking; the session pays only for minutes outside the window and extras; cancellation is refunded minus the penalty (BR-15, BR-16)'
    : deposit ? 'A booking fee is paid at booking and deducted from the full fee at exit (BR-15, BR-16)'
    : 'Paid at exit on the session payment; the reservation is paid directly only for penalties (BR-15, BR-16)';
  const rows11 = [
    ['Multi-country scope', 'Kept: CURRENCY and EXCHANGE_RATE stay, justified by the business story in 2.1'],
    ['Amenities', 'Kept, with FR-15'],
    ['Valet', 'Kept, with FR-42, billed on the session payment'],
    ['Reservation payment', resDec],
    ['Reservation vehicle', 'The plate is given at booking, so the quoted price applies the vehicle-type multiplier (FR-46)'],
    ['Permit holder', 'One customer or one corporate account (FR-49)'],
    ['Corporate billing', "The allocation's monthly fee is an invoice line on the corporate account's invoice (BR-12)"],
    ['Multivalued attributes', 'Operator and customer phones, violation and incident photos, each in its own table'],
  ];
  rows11.push(
    ['Performance', 'Indexes, optimizer statistics and execution plans shown in the Bonus report; no load test (NFR-07)'],
    ['GUI users', 'Staff and customers; USER_ACCOUNT keeps both links'],
    ['Plan coverage', 'One lot per plan'],
    ['Tariff link', 'Tariff belongs to a zone'],
    ['ERD notation', 'Chen notation as in Elmasri and the labs: 1, N and M ratios on the lines, double lines for total participation, a circle marked "d" for the disjoint DEVICE specialization (EER, Elmasri ch. 4); the legend on the R2 sheet explains every symbol'],
    ['Kiosk QR pass', 'The QR text holds the customer number and the plate and is not an access credential, so it needs no permit (FR-71, FR-28)'],
    ['Live lot map', 'A read-only view over the same status function the triggers use, so the map cannot disagree with the database (FR-72)'],
    ['DBMS', 'Oracle'],
    ['Team size', 'Six members, approved by the TA (A-4)'],
  );
  table(['Question', 'Decision'], rows11, [2800, 6946]);

  return S;
};
