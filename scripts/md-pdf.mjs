// 极简 md → 信件 PDF。用法: node scripts/md-pdf.mjs in.md out.pdf
import { readFile } from 'node:fs/promises';
import puppeteer from 'puppeteer';

const [input, output] = process.argv.slice(2);
const md = await readFile(input, 'utf-8');

// 跳过开头的 # 标题和 > 注释块（内部标注，不进成品）
const lines = md.split(/\r?\n/);
let i = 0;
while (i < lines.length && (lines[i].startsWith('# ') || lines[i].startsWith('>') || lines[i].trim() === '')) i++;
const body = lines.slice(i).join('\n');

const esc = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const inline = s => esc(s)
  .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
  .replace(/\*([^*]+)\*/g, '<em>$1</em>');

let html = '', inList = false;
for (const raw of body.split('\n')) {
  const t = raw.trim();
  const closeList = () => { if (inList) { html += '</ul>'; inList = false; } };
  if (!t) { closeList(); continue; }
  if (t === '---') { closeList(); html += '<hr/>'; continue; }
  if (t.startsWith('### ')) { closeList(); html += `<h3>${inline(t.slice(4))}</h3>`; continue; }
  if (t.startsWith('## ')) { closeList(); html += `<h2>${inline(t.slice(3))}</h2>`; continue; }
  if (t.startsWith('- ')) { if (!inList) { html += '<ul>'; inList = true; } html += `<li>${inline(t.slice(2))}</li>`; continue; }
  closeList(); html += `<p>${inline(t)}</p>`;
}
if (inList) html += '</ul>';

const page = `<!doctype html><html><head><meta charset="utf-8"><style>
@page { margin: 2.2cm 2.4cm; }
body { font-family: "Segoe UI", "Helvetica Neue", Arial, sans-serif; font-size: 11.5pt; line-height: 1.65; color: #1a1a1a; max-width: 720px; margin: 0 auto; }
h2 { font-size: 13pt; margin: 1.1em 0 0.4em; color: #111; }
h3 { font-size: 12pt; margin: 1em 0 0.3em; }
p { margin: 0.55em 0; }
ul { margin: 0.4em 0 0.4em 1.3em; padding: 0; }
li { margin: 0.3em 0; }
hr { border: none; border-top: 1px solid #ddd; margin: 1em 0; }
strong { color: #000; }
</style></head><body>${html}</body></html>`;

const browser = await puppeteer.launch();
const pg = await browser.newPage();
await pg.setContent(page);
await pg.emulateMediaType('print');
await pg.evaluate(() => document.fonts.ready);
await pg.pdf({ path: output, format: 'A4', printBackground: true });
await browser.close();
console.log('written:', output);
