// Screenshots of the visitor app's Join, Ready, Know before you go, Alert and End screens
// (phone v3b), plus an audit of each: console errors, a zoomed-out page, sideways overflow, text
// past the edge, targets under 44 px, contrast under 4.5:1. On the alert it also checks that the
// assertive live region says it and that nothing on it is animating.
//
// Needs the cloud (cloud/dev.ps1) with TREK1 published, and the dev server. The guide's live
// session and its alert are played by the script:
//   cd visit; npx vite --port 5199
//   node docs/design/phone-v3b/shoot.mjs --out docs/design/phone-v3b --scale 1 --modes standard,calm
//   node docs/design/phone-v3b/shoot.mjs --out <folder> --scale 2            (every mode)
//   node docs/design/phone-v3b/shoot.mjs --out <folder> --width 320
// Uses the globally installed Playwright (npm i -g playwright).
import { createRequire } from 'node:module';
import { execSync } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const globalRoot = execSync('npm root -g').toString().trim();
const { chromium } = createRequire(join(globalRoot, 'noop.js'))('playwright');

const arg = (name, fallback) => {
  const i = process.argv.indexOf(`--${name}`);
  return i > 0 ? process.argv[i + 1] : fallback;
};
const base = arg('base', 'http://localhost:5199');
const out = arg('out', 'docs/design/phone-v3b');
const scale = Number(arg('scale', '1'));
const width = Number(arg('width', '360'));
const code = arg('code', 'TREK1');
const MODES = {
  standard: { calm: false, textScale: 1, appearance: 'light' },
  calm: { calm: true, textScale: 1, appearance: 'light' },
  dark: { calm: false, textScale: 1, appearance: 'dark' },
  text200: { calm: false, textScale: 2, appearance: 'light' },
};
const modes = arg('modes', Object.keys(MODES).join(',')).split(',');
const ALERT = { type: 'evacuate', message: 'Please walk calmly to the nearest exit and follow your ranger.' };
mkdirSync(out, { recursive: true });

function audit() {
  const problems = [];
  const vw = document.documentElement.clientWidth;
  // A phone zooms the page out when anything is wider than the screen, even for a moment.
  if (innerWidth !== screen.width) problems.push(`the page was zoomed out to ${innerWidth}px`);
  if (document.documentElement.scrollWidth > vw + 1) problems.push(`page scrolls sideways (${document.documentElement.scrollWidth}px)`);
  const lum = (c) => {
    const m = c.match(/rgba?\(([^)]+)\)/);
    if (!m) return null;
    const [r, g, b, a = 1] = m[1].split(/[ ,/]+/).filter(Boolean).map(Number);
    const f = (v) => ((v /= 255) <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
    return { l: 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b), a };
  };
  const bgOf = (el) => {
    for (let e = el; e; e = e.parentElement) {
      const s = getComputedStyle(e);
      if (s.backgroundImage !== 'none') return null; // a gradient or a picture: skip
      const c = lum(s.backgroundColor);
      if (c && c.a > 0.85) return c.l;
    }
    return lum(getComputedStyle(document.body).backgroundColor)?.l ?? 1;
  };
  const visible = (el) => {
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && !el.closest('[inert], .visually-hidden, [aria-hidden="true"]');
  };
  for (const el of document.querySelectorAll('body *')) {
    if (!visible(el)) continue;
    const direct = [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
    if (!direct) continue;
    const s = getComputedStyle(el);
    if (Number(s.opacity) < 1) continue;
    const fg = lum(s.color);
    const bg = bgOf(el);
    if (!fg || bg == null) continue;
    const ratio = (Math.max(fg.l, bg) + 0.05) / (Math.min(fg.l, bg) + 0.05);
    const text = el.textContent.trim().slice(0, 30);
    if (ratio < 4.5) problems.push(`contrast ${ratio.toFixed(2)} "${text}"`);
    const r = el.getBoundingClientRect();
    if (!el.closest('.shelf') && r.right > vw + 1) problems.push(`text past the right edge: "${text}"`);
  }
  for (const el of document.querySelectorAll('button, a[href], input, [role=switch]')) {
    if (!visible(el) && !(el.type === 'radio' || el.type === 'checkbox')) continue;
    // A radio's target is its pill; a switch's target is its whole labelled row.
    const t = el.type === 'radio' ? el.nextElementSibling : el.type === 'checkbox' ? (el.closest('label') ?? el) : el;
    if (!t || t.closest('[inert]')) continue;
    const r = t.getBoundingClientRect();
    if (!r.width) continue;
    // Words inside a sentence are exempt (WCAG 2.5.8): only block-level controls count.
    if (r.height < 43.5 || r.width < 43.5) problems.push(`small target ${Math.round(r.width)}x${Math.round(r.height)} "${(el.getAttribute('aria-label') || el.textContent).trim().slice(0, 30)}"`);
  }
  // A word split across two lines ("Import / ant"): the text needs more room or a smaller size.
  // With the alert up, only the alert counts: the page behind it is covered.
  const scope = document.querySelector('.alert-overlay') ?? document.body;
  for (const el of scope.querySelectorAll('*')) {
    if (!visible(el) || el.closest('.visually-hidden')) continue;
    for (const node of el.childNodes) {
      if (node.nodeType !== 3) continue;
      const text = node.textContent;
      for (const m of text.matchAll(/\S{4,}/g)) {
        const range = document.createRange();
        range.setStart(node, m.index);
        range.setEnd(node, m.index + m[0].length);
        const tops = new Set([...range.getClientRects()].filter((r) => r.width > 0).map((r) => Math.round(r.top)));
        if (tops.size > 1) problems.push(`word split across lines: "${m[0]}"`);
      }
    }
  }
  return problems;
}

// Runs in the page, on the alert: the assertive live region says it, and nothing moves.
function alertCheck(message) {
  const problems = [];
  const live = document.querySelector('[role="alert"][aria-live="assertive"]');
  if (!live || !live.textContent.includes(message)) problems.push('the assertive live region does not say the alert');
  const moving = document.getAnimations().filter((a) => a.playState === 'running' && a.effect?.target?.closest?.('.alert-overlay'));
  if (moving.length) problems.push(`${moving.length} animation(s) running on the alert`);
  const overlay = document.querySelector('.alert-overlay');
  if (overlay && getComputedStyle(overlay).transitionDuration.split(',').some((d) => parseFloat(d) > 0)) problems.push('the alert has a transition');
  if (document.activeElement?.textContent?.trim() !== 'I understand') problems.push('focus is not on "I understand"');
  return problems;
}

const browser = await chromium.launch();
const report = [];

async function shoot(page, name, mode, errors, extra = []) {
  await page.waitForTimeout(500);
  const prefix = `${width === 360 ? '' : `w${width}-`}${name}-${mode}`;
  await page.screenshot({ path: join(out, `${prefix}.png`) });
  const problems = [...new Set([...(await page.evaluate(audit)), ...extra])];
  // Long pages: the end too, so nothing below the fold goes unseen.
  const tall = await page.evaluate(() => document.documentElement.scrollHeight > innerHeight + 40);
  if (tall) {
    await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
    await page.waitForTimeout(150);
    await page.screenshot({ path: join(out, `${prefix}-end.png`) });
    problems.push(...(await page.evaluate(audit)).filter((p) => !problems.includes(p)));
    await page.evaluate(() => window.scrollTo(0, 0));
  }
  report.push({ shot: name, mode, width, problems, errors: [...errors] });
  console.log(`${prefix}: ${problems.length} problems, ${errors.length} errors${problems.length ? ' ' + JSON.stringify(problems) : ''}`);
  errors.length = 0;
}

async function open(mode, { media = 'ok' } = {}) {
  const ctx = await browser.newContext({
    viewport: { width, height: 800 },
    deviceScaleFactor: scale,
    hasTouch: true,
    isMobile: true,
    reducedMotion: 'reduce',
  });
  const settings = { format: 'sign', soundAlerts: false, visitorId: 'vshoot', ...MODES[mode] };
  await ctx.addInitScript((s) => localStorage.setItem('visitx.settings', JSON.stringify(s)), settings);
  const page = await ctx.newPage();
  // The guide: live at stop 1. The stream says hello, then sends the alert once.
  let alerted = false;
  page.sendAlert = false;
  await page.route('**/live/state', (r) => r.fulfill({ json: { position: 1, status: 'live', seq: 1, at: new Date().toISOString() } }));
  await page.route('**/live/stream*', (r) => {
    if (!page.sendAlert || alerted) return r.abort();
    alerted = true;
    const hello = JSON.stringify({ position: 1, status: 'live', seq: 1, at: new Date().toISOString() });
    r.fulfill({
      status: 200,
      headers: { 'Content-Type': 'text/event-stream' },
      body: `event: hello\ndata: ${hello}\n\nevent: alert\ndata: ${JSON.stringify(ALERT)}\n\n`,
    });
  });
  // Ready's states: the clips arrive, never finish arriving, or fail.
  let clips = 0;
  if (media !== 'ok')
    await page.route(/\/media\/[^/]+\.mp4/, (r) => (media === 'fail' ? r.abort() : ++clips <= 2 ? r.continue() : undefined));
  const errors = [];
  const real = (text) => !/ERR_FAILED|ERR_ABORTED|404 \(Not Found\)/.test(text);
  page.on('console', (m) => m.type() === 'error' && real(m.text()) && errors.push(m.text()));
  page.on('pageerror', (e) => errors.push(e.message));
  return { ctx, page, errors };
}

async function toReady(page) {
  await page.goto(`${base}/?code=${code}`);
  await page.waitForURL('**/format');
  await page.locator('.format-tile-item.is-sign button').click();
  await page.waitForURL('**/ready');
}

for (const mode of modes) {
  // The main walk: Join, Ready, Know before you go, the tour, the alert, End.
  {
    const { ctx, page, errors } = await open(mode);
    await page.goto(base);
    await page.waitForSelector('.join-v3');
    await shoot(page, '1-join', mode, errors);
    await page.fill('#join-code', 'NOPE9');
    await page.click('.join-v3-form button[type=submit]');
    await page.waitForSelector('#join-error');
    await shoot(page, '1-join-error', mode, errors);

    await toReady(page);
    await page.getByRole('button', { name: /start the tour/i }).waitFor();
    await page.waitForFunction(() => !document.querySelector('.v3-footer button')?.disabled, null, { timeout: 30000 });
    await shoot(page, '2-ready', mode, errors);
    await page.click('.ready-v3 .v3-card-link');
    await page.waitForURL('**/before');
    await shoot(page, '3-before', mode, errors);
    await page.click('.v3-top .tour-close');
    await page.waitForURL('**/ready');

    page.sendAlert = true;
    await page.getByRole('button', { name: /start the tour/i }).click();
    await page.waitForSelector('.alert-overlay', { timeout: 30000 });
    await page.waitForTimeout(300);
    await shoot(page, '4-alert', mode, errors, await page.evaluate(alertCheck, ALERT.message));
    await page.click('.alert-button');

    // Close the stop, then Settings > Leave the tour.
    await page.waitForTimeout(300);
    await page.keyboard.press('Escape');
    await page.waitForURL(/\/tour$/);
    await page.locator('.tabbar-tab', { hasText: 'Settings' }).click();
    await page.getByRole('button', { name: /leave the tour/i }).click();
    await page.waitForURL('**/end');
    await shoot(page, '5-end', mode, errors);
    await page.locator('.end-v3-rate.is-good').click();
    await shoot(page, '5-end-rated', mode, errors);
    await ctx.close();
  }
  // Ready while the clips are still arriving, and when they fail.
  for (const [media, name] of [['hold', '2-ready-loading'], ['fail', '2-ready-failed']]) {
    const { ctx, page, errors } = await open(mode, { media });
    await toReady(page);
    if (media === 'fail') await page.waitForSelector('.ready-v3 .error');
    else await page.waitForSelector('.pack-card-foot');
    await page.waitForTimeout(800);
    await shoot(page, name, mode, errors);
    await ctx.close();
  }
}
await browser.close();
writeFileSync(join(out, `audit-${width}.json`), JSON.stringify(report, null, 2));
