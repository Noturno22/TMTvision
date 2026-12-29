// tv.js - captura o grafico Exness/TradingView via CDP (porta 9222) SEM reload.
// Uso: node tv.js <outDir> <prefix> [url]
// Saida: <prefix>_full.png, <prefix>_chart.png, <prefix>_page.txt,
//        <prefix>_drawings.json, <prefix>_state.json
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const OUT_DIR = process.argv[2] || __dirname;
const PREFIX = process.argv[3] || 'tv';
const URL = process.argv[4] || 'https://my.exness.com/webtrading/';
const CDP = 'http://127.0.0.1:9222';

function write(name, data) {
  const p = path.join(OUT_DIR, PREFIX + name);
  fs.writeFileSync(p, data);
  console.log('WROTE ' + p);
}

const DUMP_DRAWINGS = () => {
  const unwrap = (v) => {
    try { if (typeof v === 'function') v = v(); } catch (e) { /* ignore */ }
    while (v && typeof v === 'object' && Object.prototype.hasOwnProperty.call(v, '_value')) v = v._value;
    return v;
  };
  try {
    const cw = window.chartWidget;
    const m = cw && cw._modelWV && cw._modelWV._value;
    if (!m) return { ok: false, error: 'chartWidget not ready' };
    const out = { ok: true, symbol: null, interval: null, drawings: [] };
    try {
      const ms = m.mainSeries();
      const pr = ms && ms.properties && ms.properties();
      if (pr) {
        const sym = unwrap(pr.symbol);
        if (typeof sym === 'string') out.symbol = sym;
      }
    } catch (e) { /* ignore */ }
    try { out.interval = String(unwrap(m.interval && m.interval())); } catch (e) { /* ignore */ }
    const srcs = m.orderedDataSources();
    srcs.forEach((s) => {
      try {
        const tn = (typeof s.toolname === 'function' ? s.toolname() : s.toolname) || '';
        if (!/^LineTool/.test(tn)) return;
        const pr = s.properties();
        const g = (k) => { try { return unwrap(pr[k]); } catch (e) { return null; } };
        const pts = (s._points || []).map((p) => {
          const o = {};
          if (typeof p.index === 'number') o.index = p.index;
          if (typeof p.price === 'number') o.price = p.price;
          if (typeof p.time === 'number') o.time_utc = new Date(p.time * 1000).toISOString();
          if (p.interval) o.interval = p.interval;
          return o;
        });
        out.drawings.push({
          id: (s.id && s.id()) || null,
          tool: tn,
          visible: g('visible'),
          color: g('linecolor'),
          linewidth: g('linewidth'),
          linestyle: g('linestyle'),
          points: pts
        });
      } catch (e) { /* skip broken source */ }
    });
    return out;
  } catch (e) {
    return { ok: false, error: String(e).slice(0, 300) };
  }
};

(async () => {
  let browser = null;
  let page = null;
  let ready = false;
  let needLogin = false;
  const safeUrl = () => { try { return page ? page.url() : ''; } catch (e) { return ''; } };
  try {
    let lastErr = null;
    for (let a = 0; a < 3 && !browser; a++) {
      try {
        browser = await chromium.connectOverCDP(CDP, { timeout: 10000 });
      } catch (e) {
        lastErr = e;
        console.log('CDP retry ' + (a + 1) + '/3: ' + String(e).slice(0, 120));
        await new Promise((r) => setTimeout(r, 2000));
      }
    }
    if (!browser) {
      console.log('ERR_NO_CDP: porta ' + CDP + ' fechada - rode tv.ps1 primeiro');
      process.exit(3);
    }
    const ctx = browser.contexts()[0];
    page = ctx.pages().find((p) => /my\.exness\.com/.test(p.url())) || null;
    if (!page) {
      page = await ctx.newPage();
      await page.goto(URL, { waitUntil: 'domcontentloaded', timeout: 60000 }).catch((e) => console.log('GOTO_ERR ' + String(e).slice(0, 150)));
    }
    await page.bringToFront().catch(() => {});

    // acha o frame do TradingView: qualquer frame blob: com canvas (pode haver mais de um)
    let frame = null;
    const pickFrame = async () => {
      const blobs = page.frames().filter((f) => { try { return f.url().startsWith('blob:'); } catch (e) { return false; } });
      for (const f of blobs) {
        try {
          const info = await f.evaluate(() => ({
            canvas: document.querySelectorAll('canvas').length,
            len: (document.body && document.body.innerText ? document.body.innerText : '').length
          }));
          if (info.canvas > 0 && info.len > 40) return { frame: f, info: info };
        } catch (e) { /* frame instavel */ }
      }
      if (blobs.length) {
        try {
          const info = await blobs[0].evaluate(() => ({
            canvas: document.querySelectorAll('canvas').length,
            len: (document.body && document.body.innerText ? document.body.innerText : '').length
          }));
          return { frame: blobs[0], info: info };
        } catch (e) { /* ignore */ }
      }
      return { frame: null, info: null };
    };
    for (let i = 0; i < 30; i++) {
      await page.waitForTimeout(2000);
      if (/sign-in/i.test(safeUrl())) { needLogin = true; console.log('NEED_LOGIN: faca login na janela do Chrome'); break; }
      const pick = await pickFrame();
      frame = pick.frame;
      if (pick.info) {
        console.log('[' + ((i + 1) * 2) + 's] canvas=' + pick.info.canvas + ' text=' + pick.info.len);
        if (pick.info.canvas > 0 && pick.info.len > 40) { ready = true; break; }
      } else {
        console.log('[' + ((i + 1) * 2) + 's] aguardando frame do grafico; url=' + safeUrl().slice(0, 120));
      }
    }
    console.log('CHART_READY: ' + ready);
    await page.waitForTimeout(3000);

  try { await ctx.storageState({ path: path.join(OUT_DIR, PREFIX + '_state.json') }); console.log('WROTE ' + path.join(OUT_DIR, PREFIX + '_state.json')); } catch (e) { console.log('STATE_ERR ' + String(e).slice(0, 120)); }

  await page.screenshot({ path: path.join(OUT_DIR, PREFIX + '_full.png') }).catch((e) => console.log('SHOT_FULL_ERR ' + String(e).slice(0, 120)));
  console.log('WROTE ' + path.join(OUT_DIR, PREFIX + '_full.png'));

  const box = await page.locator('iframe[src^="blob:"]').first().boundingBox().catch(() => null);
  if (box) {
    await page.screenshot({ path: path.join(OUT_DIR, PREFIX + '_chart.png'), clip: box }).catch((e) => console.log('SHOT_CHART_ERR ' + String(e).slice(0, 120)));
    console.log('WROTE ' + path.join(OUT_DIR, PREFIX + '_chart.png') + ' clip=' + JSON.stringify(box));
  } else {
    console.log('CHART_CLIP: iframe blob nao encontrado (so full salvo)');
  }

  let txt = '';
  if (frame) {
    try { txt = await frame.evaluate(() => (document.body && document.body.innerText) || ''); } catch (e) { /* fallback */ }
  }
  if (!txt) { try { txt = await page.evaluate(() => document.body.innerText); } catch (e) { /* ignore */ } }
  write('_page.txt', (txt || '').replace(/\n{2,}/g, '\n').slice(0, 8000));

  let drawings = { ok: false, error: 'frame indisponivel' };
  if (frame) {
    try { drawings = await frame.evaluate(DUMP_DRAWINGS); } catch (e) { drawings = { ok: false, error: String(e).slice(0, 300) }; }
  }
  write('_drawings.json', JSON.stringify(drawings, null, 2));
  console.log('DRAWINGS: ok=' + drawings.ok + ' n=' + (drawings.drawings ? drawings.drawings.length : 0) + (drawings.symbol ? ' symbol=' + drawings.symbol : ''));

    console.log(ready ? 'DONE' : (needLogin ? 'DONE_NEED_LOGIN' : 'DONE_SEM_CHART (ver aviso acima)'));
    process.exitCode = ready ? 0 : (needLogin ? 5 : 4);
  } catch (e) {
    console.log('FATAL ' + String(e));
    process.exitCode = 1;
  } finally {
    if (browser) { try { await browser.close(); } catch (e) { /* desconecta; nao mata o Chrome */ } }
  }
  process.exit(process.exitCode);
})().catch((e) => { console.log('FATAL ' + String(e)); process.exit(1); });
