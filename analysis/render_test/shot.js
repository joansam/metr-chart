// Render index.html in headless Chromium, routing cdnjs URLs to local UMD
// builds (the sandbox can't reach the CDN). Screenshots p50 and p80 views.
const { chromium } = require('playwright-core');
const fs = require('fs');
const path = require('path');

const NM = path.join(__dirname, 'node_modules');
const LOCAL = {
  'react/18.2.0/umd/react.production.min.js': 'react/umd/react.production.min.js',
  'react-dom/18.2.0/umd/react-dom.production.min.js': 'react-dom/umd/react-dom.production.min.js',
  'prop-types/15.8.1/prop-types.min.js': 'prop-types/prop-types.min.js',
  'recharts/2.15.3/Recharts.min.js': 'recharts/umd/Recharts.js',
  'babel-standalone/7.23.9/babel.min.js': '@babel/standalone/babel.min.js',
};

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || '/opt/pw-browsers/chromium' });
  // A US timezone, so date-only strings mis-shifted by local-time formatting
  // ("2026-12-03" showing as Dec 2, before the fix) fail here rather than only for viewers.
  const page = await browser.newPage({ viewport: { width: 1100, height: 900 }, timezoneId: 'America/New_York' });
  const errors = [];
  page.on('pageerror', e => errors.push(String(e)));
  page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });

  await page.route('**cdnjs.cloudflare.com/**', route => {
    const url = route.request().url();
    const hit = Object.keys(LOCAL).find(k => url.includes(k));
    if (hit) route.fulfill({ body: fs.readFileSync(path.join(NM, LOCAL[hit])),
                             contentType: 'application/javascript' });
    else route.abort();
  });

  await page.goto('file://' + path.resolve(__dirname, '../../index.html'));
  await page.waitForTimeout(4000); // babel transform + render
  await page.screenshot({ path: 'chart_p50.png' });

  // DOM assertions (cheaper than eyeballing screenshots)
  const failures = [];
  const labelsPresent = names => page.evaluate(ns => {
    const have = new Set([...document.querySelectorAll('text')].map(t => t.textContent));
    return ns.filter(n => !have.has(n));
  }, names);
  // Screen position of a model's dot (its <g> carries data-cx/cy in SVG
  // user space), independent of where the label placer put its label.
  const dotOf = name => page.evaluate(n => {
    const g = document.querySelector(`g[data-n="${n}"]`);
    if (!g) return null;
    const svg = g.ownerSVGElement, pt = svg.createSVGPoint();
    pt.x = +g.dataset.cx; pt.y = +g.dataset.cy;
    const p = pt.matrixTransform(svg.getScreenCTM());
    return { x: p.x, y: p.y };
  }, name);
  // Permanently shown labels must never overlap one another.
  const labelOverlaps = () => page.evaluate(() => {
    const rs = [...document.querySelectorAll('g.mp.al > text.ml')]
      .map(t => ({ n: t.textContent, r: t.getBoundingClientRect() }));
    const hits = [];
    for (let i = 0; i < rs.length; i++) for (let j = i + 1; j < rs.length; j++) {
      const a = rs[i].r, b = rs[j].r;
      if (a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1)
        hits.push(`${rs[i].n} / ${rs[j].n}`);
    }
    return hits;
  });
  for (const h of await labelOverlaps()) failures.push(`TH view: labels overlap (${h})`);
  const OPEN_MODELS = ['DeepSeek-R1', 'GLM-5.2', 'Kimi K3'];
  // open-weights reference diamonds render in the TH view
  for (const n of await labelsPresent(OPEN_MODELS))
    failures.push(`TH view: missing ${n}`);
  // "ECI lab-adj" basis: labs without an ANCOVA intercept must fall back to
  // the pooled fit, not vanish with NaN coordinates
  await page.getByRole('button', { name: 'ECI lab-adj' }).click();
  await page.waitForTimeout(600);
  for (const n of await labelsPresent(OPEN_MODELS))
    failures.push(`lab-adj basis: missing ${n}`);
  await page.getByRole('button', { name: 'per-lab default' }).click();
  await page.waitForTimeout(300);

  // toggle p80 view
  await page.getByText('Show p80 (harder tasks)').click();
  await page.waitForTimeout(800);
  await page.screenshot({ path: 'chart_p80.png' });
  await page.getByText('Show p80 (harder tasks)').click(); // back to p50

  // score modes
  await page.getByRole('button', { name: 'ECI', exact: true }).click();
  await page.waitForTimeout(800);
  await page.screenshot({ path: 'chart_eci.png' });
  for (const h of await labelOverlaps()) failures.push(`ECI view: labels overlap (${h})`);
  // open-weights models carry a public ECI, so they appear in score mode too
  for (const n of await labelsPresent(OPEN_MODELS))
    failures.push(`ECI view: missing ${n}`);
  // hover Opus 4.6 in ECI mode: tooltip should show the METR horizons line
  const o46 = await dotOf('Opus 4.6');
  if (o46) {
    await page.mouse.move(o46.x, o46.y);
    await page.waitForTimeout(600);
    await page.screenshot({ path: 'chart_eci_tooltip.png' });
    await page.mouse.move(60, 60);
    await page.waitForTimeout(300);
  }
  // wheel-zoom into the 2025-26 frontier region
  await page.mouse.move(600, 400);
  await page.mouse.wheel(0, -300);
  await page.mouse.wheel(0, -300);
  await page.waitForTimeout(600);
  await page.screenshot({ path: 'chart_eci_zoom.png' });
  await page.getByText('Reset zoom').click();
  await page.waitForTimeout(400);
  await page.getByRole('button', { name: 'AECI', exact: true }).click();
  await page.waitForTimeout(800);
  await page.screenshot({ path: 'chart_aeci.png' });
  for (const h of await labelOverlaps()) failures.push(`AECI view: labels overlap (${h})`);
  await page.getByRole('button', { name: 'Time horizon' }).click();
  await page.waitForTimeout(800);

  // hover a measured dot in TH mode to check the new index line
  const opus = await dotOf('Opus 4.6');
  if (opus) {
    await page.mouse.move(opus.x, opus.y);
    await page.waitForTimeout(600);
    if (!await page.evaluate(() => document.body.innerText.includes('Jan 25, 2026 (developed), Feb 5, 2026 (released)')))
      failures.push('Opus 4.6 tooltip: developed/released date line missing or off by a day');
    await page.screenshot({ path: 'chart_tooltip_th.png' });
  }

  // hover the Mythos/Fable 5 prediction: find its registered dot position
  const pos = await dotOf('Mythos 5');
  if (pos) {
    await page.mouse.move(pos.x, pos.y);
    await page.waitForTimeout(600);
    await page.screenshot({ path: 'chart_tooltip.png' });
    await page.mouse.move(60, 60);
    await page.waitForTimeout(300);
  }

  // Model 7 has no release date: its tooltip must show both the internal
  // ("developed") date and the predicted one, not a bare date.
  const m7 = await dotOf('Model 7 (unreleased)');
  if (!m7) failures.push('Model 7 dot missing in TH view');
  else {
    await page.mouse.move(m7.x, m7.y);
    await page.waitForTimeout(600);
    if (!await page.evaluate(() => document.body.innerText.includes('Nov 10, 2026 (developed), Dec 25, 2026 (predicted, 45-day delay)')))
      failures.push('Model 7 tooltip: developed/predicted date line missing or off by a day');
    await page.screenshot({ path: 'chart_tooltip_model7.png' });
    await page.mouse.move(60, 60);
    await page.waitForTimeout(300);
  }

  // Opus 5.6: score from its own card, "developed" date from the same figure.
  const o56 = await dotOf('Opus 5.6');
  if (!o56) failures.push('Opus 5.6 dot missing in TH view');
  else {
    await page.mouse.move(o56.x, o56.y);
    await page.waitForTimeout(600);
    const txt = await page.evaluate(() => document.body.innerText);
    if (!txt.includes('Nov 6, 2026 (developed), Dec 21, 2026 (released)') || !txt.includes('AECI: 182.97'))
      failures.push('Opus 5.6 tooltip: dates or AECI missing');
    if (!/ECI: 174\.7\d* \(provisional: \d+ benchmarks\)/.test(txt))
      failures.push('Opus 5.6 tooltip: measured ECI or its provisional tag missing');
    await page.mouse.move(60, 60);
    await page.waitForTimeout(300);
  }

  // GPT-Ada's ECI rests on few benchmarks: its tooltip must say provisional.
  const ada = await dotOf('GPT-Ada');
  if (!ada) failures.push('GPT-Ada dot missing in TH view');
  else {
    await page.mouse.move(ada.x, ada.y);
    await page.waitForTimeout(600);
    if (!await page.evaluate(() => /ECI: [\d.]+ \(provisional: \d+ benchmarks\)/.test(document.body.innerText)))
      failures.push('GPT-Ada tooltip: provisional tag missing');
    await page.screenshot({ path: 'chart_tooltip_ada.png' });
    await page.mouse.move(60, 60);
    await page.waitForTimeout(300);
  }

  // Gemini Helium, same check: thin Epoch coverage must be flagged.
  const hel = await dotOf('Gemini Helium');
  if (!hel) failures.push('Gemini Helium dot missing in TH view');
  else {
    await page.mouse.move(hel.x, hel.y);
    await page.waitForTimeout(600);
    if (!await page.evaluate(() => /ECI: [\d.]+ \(provisional: \d+ benchmarks\)/.test(document.body.innerText)))
      failures.push('Gemini Helium tooltip: provisional tag missing');
    await page.mouse.move(60, 60);
    await page.waitForTimeout(300);
  }

  // Opus 4.8 is missing from the current AECI vintage: its score is converted
  // from the older one, and the tooltip must say so (score line and route).
  const o48 = await dotOf('Opus 4.8');
  if (!o48) failures.push('Opus 4.8 dot missing in TH view');
  else {
    await page.mouse.move(o48.x, o48.y);
    await page.waitForTimeout(600);
    const txt = await page.evaluate(() => document.body.innerText);
    if (!txt.includes('AECI: 164.03 (converted from older AECI)'))
      failures.push('Opus 4.8 tooltip: converted-AECI tag missing');
    if (!txt.includes('via AECI 164.03 (converted from older AECI 164.4)'))
      failures.push('Opus 4.8 tooltip: conversion route missing');
    await page.screenshot({ path: 'chart_tooltip_opus48.png' });
    await page.mouse.move(60, 60);
    await page.waitForTimeout(300);
  }

  // switch prediction basis to pooled ECI and re-hover Mythos 5
  await page.getByRole('button', { name: 'ECI pooled' }).click();
  await page.waitForTimeout(600);
  if (pos) {
    const p2 = await dotOf('Mythos 5');
    if (p2) { await page.mouse.move(p2.x, p2.y); await page.waitForTimeout(600); }
  }
  await page.screenshot({ path: 'chart_basis_eci.png' });
  await page.getByRole('button', { name: 'per-lab default' }).click();
  await page.waitForTimeout(300);

  // Slowdown scenario is off by default, so opt in to keep the decel curve
  // covered. Its toggle is labelled with the start year, which defaults to one
  // year out, hence the regex rather than a fixed string.
  await page.getByRole('button', { name: 'Time horizon' }).click();
  await page.waitForTimeout(600);
  const decelToggle = page.getByText(/^\d{4} slowdown$/).first();
  await decelToggle.click();
  await page.waitForTimeout(800);
  // Assert on the drawn curve, not the legend: the legend entry renders
  // unconditionally, while the decel <Line>'s data is null until it is enabled,
  // leaving an empty path. COL.decel is the purple used only by that series.
  const decelDrawn = () => page.evaluate(() =>
    [...document.querySelectorAll('path')].some(p =>
      (p.getAttribute('stroke') || '').toLowerCase() === '#c084fc' &&
      (p.getAttribute('d') || '').length > 10));
  if (!await decelDrawn()) failures.push('slowdown enabled: decel curve not drawn');
  await page.screenshot({ path: 'chart_decel.png' });
  await decelToggle.click(); // back to default (off)
  await page.waitForTimeout(800);
  if (await decelDrawn()) failures.push('slowdown off: decel curve still drawn');

  // tested-only toggle: TH view hides diamonds; ECI view refits to measured
  await page.getByText('Show tested models only').click();
  await page.waitForTimeout(600);
  await page.screenshot({ path: 'chart_th_tested.png' });
  await page.getByRole('button', { name: 'ECI', exact: true }).click();
  await page.waitForTimeout(800);
  await page.screenshot({ path: 'chart_eci_tested.png' });

  // ── Finance section (Epoch AI-companies data) ──
  await page.getByText('AI Lab Finance Trends').scrollIntoViewIfNeeded();
  await page.waitForTimeout(600);
  // Finance trend lines are the only paths of a given color with dasharray
  // "8 4" (prediction diamonds use "3 2"), so the checks stay unambiguous even
  // for colors the top chart also draws.
  const trendDrawn = hex => page.evaluate(h =>
    [...document.querySelectorAll('path')].some(p =>
      (p.getAttribute('stroke') || '').toLowerCase() === h &&
      (p.getAttribute('stroke-dasharray') || '') === '8 4' &&
      (p.getAttribute('d') || '').length > 10), hex);
  if (!await trendDrawn('#2fbcd3')) failures.push('finance rev: xAI trend line not drawn');
  if (!await trendDrawn('#e069a8')) failures.push('finance rev: Z.ai (pink) trend line not drawn');
  // hover an xAI revenue dot → tooltip with the dollar figure
  const finDot = await page.evaluate(() => {
    const c = [...document.querySelectorAll('circle')].find(el =>
      el.getAttribute('fill') === '#2fbcd3' && el.getAttribute('r') === '4.5');
    if (!c) return null;
    c.scrollIntoView({ block: 'center' }); // taller chart: dots can sit below the fold
    const r = c.getBoundingClientRect();
    return { x: r.x + r.width / 2, y: r.y + r.height / 2 };
  });
  if (!finDot) failures.push('finance rev: no xAI dots rendered');
  else {
    await page.mouse.move(finDot.x, finDot.y);
    await page.waitForTimeout(600);
    if (!await page.evaluate(() => document.body.innerText.includes('Annualized revenue:')))
      failures.push('finance rev: dot tooltip missing');
    await page.mouse.move(finDot.x + 200, finDot.y - 100);
    await page.waitForTimeout(300);
  }
  // hover the xAI trend LINE itself, 75% along its path (past the last xAI
  // dot, so the dots-win-over-lines priority can't intercept the hit)
  const xaiLinePt = () => page.evaluate(() => {
    const p = [...document.querySelectorAll('path')].find(el =>
      (el.getAttribute('stroke') || '').toLowerCase() === '#2fbcd3' &&
      (el.getAttribute('d') || '').length > 10);
    if (!p) return null;
    p.scrollIntoView({ block: 'center' });
    const pt = p.getPointAtLength(p.getTotalLength() * 0.75);
    const m = p.getScreenCTM();
    return { x: m.a*pt.x + m.c*pt.y + m.e, y: m.b*pt.x + m.d*pt.y + m.f };
  });
  const linePt = await xaiLinePt();
  if (!linePt) failures.push('finance rev: xAI trend path not found for line hover');
  else {
    await page.mouse.move(linePt.x, linePt.y);
    await page.waitForTimeout(600);
    if (!await page.evaluate(() => document.body.innerText.includes('xAI trend')))
      failures.push('finance rev: trend-line hover tooltip missing');
    if (!await page.evaluate(() => document.body.innerText.includes('Trend from last report')))
      failures.push('finance rev: anchored-trend reading missing from tooltip');
    await page.screenshot({ path: 'chart_fin_line_tip.png' });
    // 40px above the line is outside the 5px hit band: the tooltip should fade
    // (it stays in the DOM at opacity 0, like the main chart's, so test the
    // computed opacity rather than innerText)
    await page.mouse.move(linePt.x, linePt.y - 40);
    await page.waitForTimeout(1400);
    const tipVisible = await page.evaluate(() => {
      const d = [...document.querySelectorAll('div')].find(el =>
        el.textContent.startsWith('xAI trend') && el.style.position !== 'absolute');
      const box = d && d.closest('div[style*="absolute"]');
      return box ? parseFloat(getComputedStyle(box).opacity) > 0.05 : false;
    });
    if (tipVisible) failures.push('finance rev: trend tooltip did not fade off-line');
  }
  await page.screenshot({ path: 'chart_fin_rev.png' });
  // Valuations view: Mistral is fitted here (n=5) but not in revenue (n=2)
  await page.getByRole('button', { name: 'Valuations' }).click();
  await page.waitForTimeout(800);
  if (!await trendDrawn('#d4b24e')) failures.push('finance val: Mistral (gold) trend line not drawn');
  if (await trendDrawn('#e069a8')) failures.push('finance val: unexpected Z.ai trend (n=2, dots-only)');
  if (!await page.evaluate(() => document.body.innerText.includes('closed funding round')))
    failures.push('finance val: caption did not switch');
  await page.screenshot({ path: 'chart_fin_val.png' });
  await page.getByRole('button', { name: 'Revenue' }).click();
  await page.waitForTimeout(400);

  // wheel-zoom the finance chart (shared useZoomPan hook): Reset zoom appears,
  // and it must be the only one on the page (the main chart is not zoomed here)
  const zoomPt = await xaiLinePt(); // re-measure: view toggles may have scrolled
  if (zoomPt) {
    await page.mouse.move(zoomPt.x, zoomPt.y);
    await page.mouse.wheel(0, -300);
    await page.mouse.wheel(0, -300);
    await page.waitForTimeout(600);
    await page.screenshot({ path: 'chart_fin_zoom.png' });
    const resetBtns = page.getByText('Reset zoom');
    if (await resetBtns.count() !== 1)
      failures.push('finance zoom: expected exactly one Reset zoom button');
    else {
      await resetBtns.click();
      await page.waitForTimeout(400);
      if (await page.getByText('Reset zoom').count() !== 0)
        failures.push('finance zoom: Reset zoom did not clear');
    }
  }

  // legend chip toggle: hiding Anthropic removes exactly its trend path (the
  // top chart draws no #d97757 <path> strokes except prediction diamonds,
  // which stay — hence count-based assertions, not zero-checks)
  const anthPaths = () => page.evaluate(() =>
    [...document.querySelectorAll('path')].filter(p =>
      (p.getAttribute('stroke') || '').toLowerCase() === '#d97757' &&
      (p.getAttribute('d') || '').length > 10).length);
  const anthChip = page.getByText('Anthropic', { exact: true }).last(); // finance legend
  const nBefore = await anthPaths();
  await anthChip.click();
  await page.waitForTimeout(600);
  const nHidden = await anthPaths();
  if (nHidden !== nBefore - 1)
    failures.push(`finance toggle: expected ${nBefore - 1} anthropic paths, got ${nHidden}`);
  await page.screenshot({ path: 'chart_fin_toggle.png' });
  await anthChip.click();
  await page.waitForTimeout(600);
  if (await anthPaths() !== nBefore)
    failures.push('finance toggle: Anthropic did not restore');

  // "Trend from <last frontier point>" on the main chart's trend tooltips.
  // Re-enable derived points first: the anchor may be predicted/imputed (the
  // deliberate special case), so with everything shown TH and ECI both
  // anchor on Model 7 (unreleased) — the newest point (Dec 25), with a
  // predicted horizon and an imputed ECI (178.67, above Fable 5.2's 173.44).
  await page.getByText('Show tested models only').click();
  await page.waitForTimeout(600);
  await page.getByText('METR Time Horizon Trends').scrollIntoViewIfNeeded();
  await page.getByRole('button', { name: 'Time horizon' }).click();
  await page.waitForTimeout(800);
  await page.mouse.move(750, 300); // extrapolation region, right of every dot
  await page.waitForTimeout(600);
  if (!await page.evaluate(() => document.body.innerText.includes('Trend from Model 7 (unreleased)')))
    failures.push('TH tooltip: anchored-trend reading missing (want predicted Model 7 anchor)');
  await page.screenshot({ path: 'chart_th_anchored.png' });
  await page.getByRole('button', { name: 'ECI', exact: true }).click();
  await page.waitForTimeout(800);
  await page.mouse.move(750, 300);
  await page.waitForTimeout(600);
  if (!await page.evaluate(() => document.body.innerText.includes('Trend from Model 7 (unreleased)')))
    failures.push('ECI tooltip: anchored-trend reading missing (want imputed Model 7 anchor)');

  // ── Mobile: pinch zoom must stay continuous across a multi-step gesture ──
  // (regression test for the one-step-pinch bug: gesture state used to reset
  // on every zoom-induced re-render, so only the first touchmove applied)
  const mob = await browser.newPage({ viewport: { width: 390, height: 844 }, hasTouch: true });
  mob.on('pageerror', e => errors.push('mobile: ' + String(e)));
  await mob.route('**cdnjs.cloudflare.com/**', route => {
    const url = route.request().url();
    const hit = Object.keys(LOCAL).find(k => url.includes(k));
    if (hit) route.fulfill({ body: fs.readFileSync(path.join(NM, LOCAL[hit])),
                             contentType: 'application/javascript' });
    else route.abort();
  });
  await mob.goto('file://' + path.resolve(__dirname, '../../index.html'));
  await mob.waitForTimeout(4000);
  const mobCdp = await mob.context().newCDPSession(mob);
  const chartMid = await mob.evaluate(() => {
    const el = document.querySelector('.recharts-wrapper');
    el.scrollIntoView({ block: 'center' });
    const r = el.getBoundingClientRect();
    return { x: r.x + r.width / 2, y: r.y + r.height / 2 };
  });
  // Compare the rendered x-tick label SEQUENCE, not the count — Recharts
  // hides overlapping labels, so the count is not monotonic in zoom level.
  const tickSig = () => mob.evaluate(() => {
    const svg = document.querySelector('svg');
    return [...svg.querySelectorAll('text')]
      .filter(t => /^(20\d\d|Jul '\d\d)$/.test(t.textContent))
      .map(t => t.textContent).join(',');
  });
  const sigFull = await tickSig();
  const pts = d => [{ x: chartMid.x - d, y: chartMid.y, id: 0 },
                    { x: chartMid.x + d, y: chartMid.y, id: 1 }];
  await mobCdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: pts(40) });
  let sigAfterOne = null;
  for (let d = 60; d <= 160; d += 20) {
    await mobCdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: pts(d) });
    await mob.waitForTimeout(120);
    if (sigAfterOne === null) sigAfterOne = await tickSig();
  }
  await mobCdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  await mob.waitForTimeout(400);
  const sigAfterAll = await tickSig();
  // continuous pinch keeps shrinking the domain after the first step
  if (sigAfterOne === sigFull)
    failures.push('mobile pinch: first step did not zoom');
  if (sigAfterAll === sigAfterOne)
    failures.push(`mobile pinch: gesture died after one step (ticks stuck at "${sigAfterOne}")`);
  if (await mob.getByText('Reset zoom').count() < 1)
    failures.push('mobile pinch: Reset zoom button missing');
  await mob.screenshot({ path: 'chart_mobile_pinch.png' });
  await mob.close();

  console.log('pageerrors:', errors.length ? errors : 'none');
  console.log('assertions:', failures.length ? failures : 'all passed');
  if (errors.length || failures.length) process.exitCode = 1;
  await browser.close();
})();
