import { readFile, writeFile } from 'node:fs/promises';
import puppeteer from 'puppeteer';


const [input = 'resume.json', output = 'resume.pdf', theme = 'jsonresume-theme-architects-zh'] = process.argv.slice(2);
const { render } = await import(theme);

const resume = JSON.parse(await readFile(input, 'utf-8'));
const html = await render(resume);

const browser = await puppeteer.launch();
const page = await browser.newPage();

// 与主题 Layout 的 max-width 一致，量高前先定宽
await page.setViewport({ width: 900, height: 800 });
await page.setContent(html);
// pdf() 按 print 媒体排版，测量也用 print 口径；并覆盖主题注入的 @page 0.5in 页边距
await page.emulateMediaType('print');
await page.addStyleTag({ content: '@page { margin: 0; }' });
await page.evaluate(() => document.fonts.ready);

const height = await page.evaluate(() => document.documentElement.scrollHeight);

// 单页 PDF：页高 = 内容高度；meta.pdfRenderOptions 可覆盖
const pdf = await page.pdf({
  width: '900px',
  height: `${Math.ceil(height) + 1}px`,
  printBackground: true,
  margin: { top: 0, right: 0, bottom: 0, left: 0 },
  ...resume.meta?.pdfRenderOptions,
});

await browser.close();
await writeFile(output, pdf);
console.log(`You can find your exported resume at ${output}. Nice work!`);
