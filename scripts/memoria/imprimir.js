// Imprime un HTML a PDF A4 con Chromium (Playwright para Node). Uso: node imprimir.js entrada.html salida.pdf
const { chromium } = require('playwright');
const { pathToFileURL } = require('url');
(async () => {
  const [entrada, salida, pie] = process.argv.slice(2);
  const esc = (x) => String(x || '').replace(/[&<>]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]));
  const b = await chromium.launch();
  const pg = await b.newPage();
  pg.on('console', (m) => { if (m.type() === 'error') console.error('[página]', m.text()); });
  await pg.goto(pathToFileURL(entrada).href);
  await pg.waitForFunction('window.__listo === true', null, { timeout: 60000 });
  await pg.pdf({
    path: salida, format: 'A4', printBackground: true,
    margin: { top: '18mm', bottom: '18mm', left: '18mm', right: '18mm' },
    displayHeaderFooter: true, headerTemplate: '<div></div>',
    footerTemplate: "<div style='font-size:8px;width:100%;padding:0 18mm;color:#666;display:flex;justify-content:space-between;font-family:sans-serif'><span>" + esc(pie || 'Gemelo digital atleta–barra') + "</span><span><span class='pageNumber'></span> / <span class='totalPages'></span></span></div>",
  });
  await b.close();
})().catch((e) => { console.error(e); process.exit(1); });
