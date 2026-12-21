// Builds SRS_v<version>.docx from content.js + config.json.
// Usage: node build.js <outDir>
const fs = require('fs');
const path = require('path');
const D = require('docx');
const { Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, WidthType, ShadingType,
  AlignmentType, HeadingLevel, BorderStyle, LevelFormat, Header, Footer, PageNumber, PageBreak,
  TabStopType, TabStopPosition } = D;

const dir = __dirname;
const cfg = JSON.parse(fs.readFileSync(path.join(dir, 'config.json'), 'utf8'));
const outDir = process.argv[2] || path.join(dir, '..');
const S = require('./content.js')(cfg);
const FONT = 'Arial';
const W = 9746; // A4 width 11906 minus 2 x 1080 margins

function runs(text, opts = {}) {
  const out = [];
  text.split('**').forEach((part, i) => {
    if (part) out.push(new TextRun({ text: part, bold: i % 2 === 1 || !!opts.bold, size: opts.size, font: FONT, color: opts.color }));
  });
  return out;
}
const border = { style: BorderStyle.SINGLE, size: 4, color: '999999' };
const borders = { top: border, bottom: border, left: border, right: border };
function cell(text, width, head, opts = {}) {
  return new TableCell({
    width: { size: width, type: WidthType.DXA }, borders,
    shading: head ? { type: ShadingType.CLEAR, fill: '000000', color: 'auto' } : undefined,
    margins: { top: 60, bottom: 60, left: 100, right: 100 },
    children: [new Paragraph({ children: runs(text, { bold: head, size: opts.size || 19, color: head ? 'FFFFFF' : undefined }) })],
  });
}
function table(headers, rows, widths, opts = {}) {
  const sum = widths.reduce((a, b) => a + b, 0);
  if (sum !== W) throw new Error('widths sum ' + sum + ' for ' + headers.join('|'));
  return new Table({
    width: { size: W, type: WidthType.DXA }, columnWidths: widths,
    rows: [new TableRow({ tableHeader: true, children: headers.map((h, i) => cell(h, widths[i], true, opts)) }),
      ...rows.map(r => new TableRow({ cantSplit: true, children: r.map((c, i) => cell(c, widths[i], false, opts)) }))],
  });
}
const gap = () => new Paragraph({ spacing: { after: 0 }, children: [] });

// ---- consistency checks ----
function frNums(str) {
  const out = new Set();
  str.split(',').map(s => s.trim()).forEach(s => {
    const m = s.match(/FR-(\d+) to FR-(\d+)/);
    if (m) { for (let i = +m[1]; i <= +m[2]; i++) out.add(i); }
    else { const n = s.match(/FR-(\d+)/); if (n) out.add(+n[1]); }
  });
  return out;
}
const model = JSON.parse(fs.readFileSync(path.join(dir, '..', '..', 'r2', 'model.json'), 'utf8'));
for (const b of S) {
  if (b.t === 'entityCheck') {
    const tbl = S.find(x => x.t === 'table' && x.headers[1] === 'Tables');
    const listed = []; tbl.rows.forEach(r => r[1].split(',').map(x => x.trim()).filter(Boolean).forEach(x => listed.push(x)));
    const names = new Set(model.entities.map(e => e.name));
    const bad = listed.filter(x => !names.has(x)); const miss = [...names].filter(x => !listed.includes(x));
    if (listed.length !== 78 || model.entities.length !== 78 || bad.length || miss.length) throw new Error('table list vs model.json: ' + listed.length + ' listed, extra ' + bad + ', missing ' + miss);
  }
  if (b.t === 'rulesCheck') {
    const ids = model.rules.map(r => r.id).join(',');
    const want = Array.from({ length: b.n }, (_, i) => 'R' + String(i + 1).padStart(2, '0')).join(',');
    const arcs = model.entities.reduce((a, e) => a + (e.arcs || []).length, 0);
    if (ids !== want || arcs !== b.arcs) throw new Error('rules/arcs vs model.json: ' + ids + ' / arcs ' + arcs);
    const tbl = S.find(x => x.t === 'table' && x.headers[0] === 'ID' && x.headers[3] === 'Enforced by');
    tbl.rows.forEach((r, i) => { const m = model.rules[i]; if (r[0] !== m.id || r[2] !== m.source) throw new Error('rule row ' + r[0] + ' differs from model.json (' + m.id + ', ' + m.source + ')');
      if (m.object && !r[3].startsWith(m.object)) throw new Error('rule ' + m.id + ' trigger ' + r[3] + ' != ' + m.object); });
    const arcT = S.find(x => x.t === 'table' && x.headers[0] === 'Table' && x.headers[1] === 'Rule');
    if (arcT.rows.length !== arcs) throw new Error('arc table rows ' + arcT.rows.length);
  }
  if (b.t === 'stakeCheck') {
    const all = new Set(); b.stake.forEach(r => frNums(r[2]).forEach(n => all.add(n)));
    const missing = []; for (let i = 1; i <= 72; i++) if (!all.has(i)) missing.push(i);
    if (missing.length) throw new Error('FRs without stakeholder: ' + missing.join(','));
  }
}

// ---- body ----
fs.writeFileSync(path.join(dir, 'headings.json'), JSON.stringify(S.filter(b => b.t === 'h1' || b.t === 'h2').map(b => b.text)));
const body = [];
S.forEach((b, i) => {
  const nx = S[i + 1] || {};
  if (b.t === 'h1') body.push(new Paragraph({ heading: HeadingLevel.HEADING_1, children: runs(b.text) }));
  else if (b.t === 'h2') body.push(new Paragraph({ heading: HeadingLevel.HEADING_2, children: runs(b.text) }));
  else if (b.t === 'p') body.push(new Paragraph({ spacing: { after: 120 }, keepNext: ['table', 'steps', 'bullets', 'h2'].includes(nx.t), children: runs(b.text) }));
  else if (b.t === 'bullets') b.items.forEach(t => body.push(new Paragraph({ numbering: { reference: 'bul', level: 0 }, spacing: { after: 60 }, children: runs(t) })));
  else if (b.t === 'steps') b.items.forEach(t => body.push(new Paragraph({ numbering: { reference: 'num', level: 0 }, spacing: { after: 60 }, children: runs(t) })));
  else if (b.t === 'table') {
    body.push(table(b.headers, b.rows, b.widths));
    const last = !S.slice(i + 1).some(x => ['h1', 'h2', 'p', 'bullets', 'steps', 'table'].includes(x.t));
    // A tiny closing paragraph after the final table, so it cannot spill onto an empty last page.
    body.push(last ? new Paragraph({ spacing: { before: 0, after: 0, line: 20, lineRule: 'exact' }, children: [new TextRun({ text: '', size: 2 })] }) : gap());
  }
});

// ---- contents (page numbers filled from config.pages after a first render) ----
const toc = [];
toc.push(new Paragraph({ heading: HeadingLevel.HEADING_1, children: runs('Contents') }));
for (const b of S) {
  if (b.t !== 'h1' && b.t !== 'h2') continue;
  const pg = cfg.pages[b.text] || '';
  toc.push(new Paragraph({
    indent: { left: b.t === 'h2' ? 400 : 0 }, spacing: { after: b.t === 'h1' ? 60 : 20, before: b.t === 'h1' ? 80 : 0 },
    tabStops: [{ type: TabStopType.RIGHT, position: TabStopPosition.MAX, leader: 'dot' }],
    children: [...runs(b.text, { bold: b.t === 'h1', size: 20 }), new TextRun({ text: '\t' + pg, size: 20, font: FONT, bold: b.t === 'h1' })],
  }));
}

// ---- cover ----
const members = cfg.members;
const cover = [
  new Paragraph({ spacing: { before: 1600, after: 120 }, alignment: AlignmentType.CENTER, children: runs('Egypt-Japan University of Science and Technology (E-JUST)', { size: 22 }) }),
  new Paragraph({ spacing: { after: 600 }, alignment: AlignmentType.CENTER, children: runs('Database Systems Course | Mini-Project (Fall 2026) | CNC Section 2', { size: 22 }) }),
  new Paragraph({ spacing: { after: 120 }, alignment: AlignmentType.CENTER, children: runs('Makany Parking Lot Management System', { bold: true, size: 44 }) }),
  new Paragraph({ spacing: { after: 120 }, alignment: AlignmentType.CENTER, children: runs('R1: Business and System Requirements Specification', { size: 24 }) }),
  new Paragraph({ spacing: { after: 500 }, alignment: AlignmentType.CENTER, children: runs(`Version ${cfg.version}  |  ${cfg.date}`, { size: 18, color: '555555' }) }),
  table(['No.', 'Team Member', 'Role', 'Student ID', 'Lab'],
    members.map((m, i) => [String(i + 1), m.name, m.role === 'Team Leader' ? '**Team Leader**' : (m.role || 'Member'), m.id, cfg.lab]),
    [600, 3846, 1700, 2000, 1600], { size: 20 }),
  new Paragraph({ spacing: { before: 200 }, alignment: AlignmentType.CENTER, children: runs(
    `Approved team of six: TA ${cfg.ta || '____________________'}, date ${cfg.ta_date || '______________'}`, { size: 20 }) }),
];

const doc = new Document({
  creator: 'PLMS team', title: `Makany Parking Lot Management System: SRS v${cfg.version}`,
  styles: {
    default: { document: { run: { font: FONT, size: 21 } } },
    paragraphStyles: [
      { id: 'Heading1', name: 'Heading 1', basedOn: 'Normal', next: 'Normal', quickFormat: true, run: { font: FONT, size: 30, bold: true }, paragraph: { spacing: { before: 300, after: 140 }, keepNext: true, outlineLevel: 0 } },
      { id: 'Heading2', name: 'Heading 2', basedOn: 'Normal', next: 'Normal', quickFormat: true, run: { font: FONT, size: 24, bold: true }, paragraph: { spacing: { before: 200, after: 100 }, keepNext: true, outlineLevel: 1 } },
    ],
  },
  numbering: { config: [
    { reference: 'bul', levels: [{ level: 0, format: LevelFormat.BULLET, text: '•', alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 500, hanging: 260 } } } }] },
    { reference: 'num', levels: [{ level: 0, format: LevelFormat.DECIMAL, text: '%1.', alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 500, hanging: 300 } } } }] },
  ] },
  sections: [{
    properties: { titlePage: true, page: { size: { width: 11906, height: 16838 }, margin: { top: 1080, bottom: 1080, left: 1080, right: 1080 } } },
    headers: {
      first: new Header({ children: [new Paragraph({ children: [] })] }),
      default: new Header({ children: [new Paragraph({
        border: { bottom: { style: BorderStyle.SINGLE, size: 4, color: '999999', space: 4 } },
        tabStops: [{ type: TabStopType.RIGHT, position: TabStopPosition.MAX }],
        children: [new TextRun({ text: 'Makany Parking Lot Management System', size: 16, font: FONT, color: '555555' }), new TextRun({ text: '\tBusiness and System Requirements Specification', size: 16, font: FONT, color: '555555' })] })] }),
    },
    footers: {
      first: new Footer({ children: [new Paragraph({ children: [] })] }),
      default: new Footer({ children: [new Paragraph({
        tabStops: [{ type: TabStopType.RIGHT, position: TabStopPosition.MAX }],
        children: [new TextRun({ text: `Version ${cfg.version} | ${cfg.date}`, size: 16, font: FONT, color: '555555' }), new TextRun({ children: ['\tPage ', PageNumber.CURRENT], size: 16, font: FONT, color: '555555' })] })] }),
    },
    children: [...cover, new Paragraph({ children: [new PageBreak()] }), ...toc, new Paragraph({ children: [new PageBreak()] }), ...body],
  }],
});

const out = path.join(outDir, `Makany_SRS_v${cfg.version}.docx`);
Packer.toBuffer(doc).then(buf => { fs.writeFileSync(out, buf); console.log(out); });
