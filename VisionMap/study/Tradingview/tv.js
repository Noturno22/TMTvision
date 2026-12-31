// tv.js - captura o grafico Exness/TradingView via CDP (porta 9222) SEM reload.
// Uso: node tv.js <outDir> <prefix> [url] [pageMatch]
// Saida: <prefix>_full.png, <prefix>_chart.png, <prefix>_page.txt,
//        <prefix>_drawings.json (inclui bars: indice do model -> time_utc),
//        <prefix>_state.json
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const OUT_DIR = process.argv[2] || __dirname;
const PREFIX = process.argv[3] || 'tv';
const URL = process.argv[4] || 'https://my.exness.com/webtrading/';
const PAGE_MATCH = process.argv[5] || '';
const CDP = 'http://127.0.0.1:9222';

fs.mkdirSync(OUT_DIR, { recursive: true });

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
  const toIso = (t) => {
    if (typeof t !== 'number' || !isFinite(t)) return null;
    const ms = t > 1e11 ? t : t * 1000;
    try { return new Date(ms).toISOString(); } catch (e) { return null; }
  };
  const readBar = (it, fallbackIdx) => {
    if (it === null || it === undefined) return null;
    if (typeof it !== 'object') {
      const iso = toIso(it);
      return iso ? { index: fallbackIdx, time_utc: iso } : null;
    }
    const idx = typeof it.index === 'number' ? it.index : fallbackIdx;
    let t = (typeof it.time === 'number') ? it.time : null;
    if (t === null && Array.isArray(it.value) && typeof it.value[0] === 'number') t = it.value[0];
    if (t === null && typeof it.timestamp === 'number') t = it.timestamp;
    const iso = toIso(t);
    return iso ? { index: idx, time_utc: iso } : null;
  };
  const extractBars = (m) => {
    const cands = [];
    try {
      if (typeof m.timeScale === 'function') {
        const ts = m.timeScale();
        if (ts) {
          if (ts._points) cands.push({ name: 'timeScale._points', obj: ts._points });
          if (typeof ts.points === 'function') cands.push({ name: 'timeScale.points()', obj: ts.points() });
        }
      }
    } catch (e) { /* ignore */ }
    try { if (m._timeScale && m._timeScale._points) cands.push({ name: '_timeScale._points', obj: m._timeScale._points }); } catch (e) { /* ignore */ }
    try {
      const ms = typeof m.mainSeries === 'function' ? m.mainSeries() : null;
      if (ms) {
        if (typeof ms.bars === 'function') cands.push({ name: 'mainSeries.bars()', obj: ms.bars() });
        if (ms._bars) cands.push({ name: 'mainSeries._bars', obj: ms._bars });
        if (typeof ms.data === 'function') cands.push({ name: 'mainSeries.data()', obj: ms.data() });
      }
    } catch (e) { /* ignore */ }
    for (const c of cands) {
      const obj = c.obj;
      if (!obj) continue;
      let arr = null;
      if (Array.isArray(obj)) arr = obj;
      else if (Array.isArray(obj._items)) arr = obj._items;
      else if (Array.isArray(obj._bars)) arr = obj._bars;
      else if (typeof obj.size === 'function' && typeof obj.valueAt === 'function') {
        let n = 0;
        try { n = obj.size(); } catch (e) { n = 0; }
        if (n > 0 && n < 200000) {
          let base = 0;
          try {
            if (typeof obj.firstIndex === 'function') base = obj.firstIndex();
            else if (typeof obj.start === 'function') base = obj.start();
          } catch (e) { /* ignore */ }
          const rows = [];
          for (let i = 0; i < n; i++) {
            let raw = null;
            try { raw = obj.valueAt(i); } catch (e) { raw = null; }
            const r = readBar(raw, base + i);
            if (r) rows.push(r);
          }
          if (rows.length) return { source: c.name, bars: rows };
        }
      }
      if (arr && arr.length) {
        const rows = [];
        for (let i = 0; i < arr.length; i++) {
          const r = readBar(arr[i], i);
          if (r) rows.push(r);
        }
        if (rows.length) return { source: c.name, bars: rows };
      }
    }
    return { source: null, bars: [] };
  };
  try {
    const cw = window.chartWidget;
    const m = cw && cw._modelWV && cw._modelWV._value;
    if (!m) return { ok: false, error: 'chartWidget not ready' };
    const out = { ok: true, symbol: null, interval: null, drawings: [], bars: [], bar_time_source: null };
    let pr = null;
    try {
      const ms = m.mainSeries();
      pr = ms && ms.properties && ms.properties();
      if (pr) {
        const sym = unwrap(pr.symbol);
        if (typeof sym === 'string') out.symbol = sym;
      }
    } catch (e) { /* ignore */ }
    try { out.interval = String(unwrap(m.interval && m.interval())); } catch (e) { /* ignore */ }
    try {
      // Estilo ativo das velas (mainSeriesProperties): o conversor usa para
      // pintar corpo/borda/wick iguais aos do TV (fallback: verde/vermelho).
      const st = unwrap(pr.style);
      const cs = pr.candleStyle;
      if (cs) {
        const gc = (k) => { try { return unwrap(cs[k]); } catch (e) { return null; } };
        out.series_style = {
          style: typeof st === 'number' ? st : null,
          upColor: gc('upColor'),
          downColor: gc('downColor'),
          borderUpColor: gc('borderUpColor'),
          borderDownColor: gc('borderDownColor'),
          wickUpColor: gc('wickUpColor'),
          wickDownColor: gc('wickDownColor'),
          drawBody: gc('drawBody'),
          drawBorder: gc('drawBorder'),
          drawWick: gc('drawWick')
        };
      }
    } catch (e) { /* ignore */ }
    try {
      const bd = extractBars(m);
      out.bars = bd.bars;
      out.bar_time_source = bd.source;
    } catch (e) { /* ignore */ }
    try {
      const ts = typeof m.timeScale === 'function' ? m.timeScale() : null;
      if (ts) {
        const bs = unwrap(ts.barSpacing ? ts.barSpacing() : (ts._barSpacing));
        if (typeof bs === 'number' && isFinite(bs)) out.bar_spacing = bs;
        // cadeia de fallbacks do range lógico visível: neste embed
        // getVisibleLogicalRange/visibleLogicalRange nao existem (§12.4.5
        // do HANDOFF-TV-MAPAS) - manter ts.logicalRange como ultima tentativa
        const lr = unwrap(ts.getVisibleLogicalRange
          ? ts.getVisibleLogicalRange()
          : (ts.visibleLogicalRange
            ? ts.visibleLogicalRange()
            : (ts._visibleLogicalRange !== undefined
              ? ts._visibleLogicalRange
              : (ts.logicalRange ? ts.logicalRange() : null))));
        if (lr && typeof lr === 'object') {
          const from = unwrap(lr.from !== undefined ? lr.from : lr[0]);
          const to = unwrap(lr.to !== undefined ? lr.to : lr[1]);
          if (typeof from === 'number' && typeof to === 'number') {
            out.visible_logical_range = { from: from, to: to };
          }
        }
      }
    } catch (e) { /* ignore */ }
    const srcs = m.orderedDataSources();
    srcs.forEach((s) => {
      try {
        const tn = (typeof s.toolname === 'function' ? s.toolname() : s.toolname) || '';
        if (!/^LineTool/.test(tn)) return;
        const pr = s.properties();
        const g = (k) => { try { return unwrap(pr[k]); } catch (e) { return null; } };
        const pickColor = (...keys) => {
          for (const k of keys) {
            const v = g(k);
            if (typeof v === 'string' && v) return v;
          }
          return null;
        };
        const pts = (s._points || []).map((p) => {
          const o = {};
          if (typeof p.index === 'number') o.index = p.index;
          if (typeof p.price === 'number') o.price = p.price;
          if (typeof p.time === 'number') o.time_utc = new Date(p.time * 1000).toISOString();
          if (p.interval) o.interval = p.interval;
          return o;
        });
        const colorKeys = tn === 'LineToolText'
          ? ['linecolor', 'color', 'textcolor']
          : (tn === 'LineToolRectangle'
            ? ['linecolor', 'color', 'bordercolor']
            : ['linecolor']);
        const item = {
          id: (s.id && s.id()) || null,
          tool: tn,
          visible: g('visible'),
          color: pickColor(...colorKeys),
          linewidth: g('linewidth'),
          linestyle: g('linestyle'),
          points: pts
        };
        if (tn === 'LineToolRectangle' || tn === 'LineToolText') {
          const fill = pickColor('backgroundcolor', 'backcolor', 'fillcolor');
          if (fill) item.fill_color = fill;
          const propsKeys = [];
          try {
            for (const k of Object.keys(pr || {})) {
              if (/color|width|style|background|border|fill/i.test(k)) {
                const v = unwrap(pr[k]);
                if (typeof v === 'string' || typeof v === 'number' || typeof v === 'boolean') {
                  propsKeys.push([k, v]);
                }
              }
              const sub = unwrap(pr[k]);
              if (sub && typeof sub === 'object' && !Array.isArray(sub)) {
                for (const sk of Object.keys(sub)) {
                  if (/color|width|style|background|border|fill/i.test(sk)) {
                    const v = unwrap(sub[sk]);
                    if (typeof v === 'string' || typeof v === 'number' || typeof v === 'boolean') {
                      propsKeys.push([k + '.' + sk, v]);
                    }
                  }
                }
              }
            }
          } catch (e) { /* ignore */ }
          item.props_keys = propsKeys;
        }
        if (tn === 'LineToolText') item.text = g('text');
        out.drawings.push(item);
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
    const cands = ctx.pages().filter((p) => /my\.exness\.com|tradingview\.com/.test(p.url()));
    if (PAGE_MATCH) {
      page = cands.find((p) => p.url().includes(PAGE_MATCH)) || null;
      if (!page) {
        console.log('ERR_PAGE_MATCH: nenhuma aba com "' + PAGE_MATCH + '" (abas: ' + cands.map((p) => p.url().slice(0, 100)).join(' | ') + ')');
        process.exitCode = 6;
        return;
      }
    } else if (cands.length) {
      for (const p of cands) {
        try {
          if ((await p.evaluate(() => document.visibilityState)) === 'visible') { page = p; break; }
        } catch (e) { /* ignore */ }
      }
      if (!page) page = cands[0];
    }
    if (!page) {
      page = await ctx.newPage();
      await page.goto(URL, { waitUntil: 'domcontentloaded', timeout: 60000 }).catch((e) => console.log('GOTO_ERR ' + String(e).slice(0, 150)));
    }
    console.log('PAGE: ' + page.url());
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
  drawings.captured_page_url = safeUrl();
  write('_drawings.json', JSON.stringify(drawings, null, 2));
  console.log('DRAWINGS: ok=' + drawings.ok + ' n=' + (drawings.drawings ? drawings.drawings.length : 0) + (drawings.symbol ? ' symbol=' + drawings.symbol : '') + ' bars=' + (drawings.bars ? drawings.bars.length : 0) + ' bar_src=' + drawings.bar_time_source);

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
