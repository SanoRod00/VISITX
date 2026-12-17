// Phase 1 screenshots of the phone v3b prototype (visit/prototype-phone-v3b.html): Join, Ready,
// Know before you go, Alert and End, in standard, calm, dark and 200% text, with the same audit
// as docs/design/phone-v3/shoot.mjs (console errors, zoom-out, sideways overflow, text past the
// edge, targets under 44 px, contrast under 4.5:1).
//   cd visit; npx vite --port 5199
//   node docs/design/phone-v3b/shoot-prototype.mjs --out docs/design/phone-v3b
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
const scale = Number(arg('scale', '2'));
const width = Number(arg('width', '360'));
const MODES = { standard: 1, calm: 2, dark: 3, text200: 4 };
const modes = arg('modes', Object.keys(MODES).join(',')).split(',');
mkdirSync(out, { recursive: true });

// [name, query, wait ms]
const SHOTS = [
  ['1-join', 'screen=join', 300],
  ['1-join-error', 'screen=join&state=error', 300],
  ['2-ready-loading', 'screen=ready&state=loading', 300],
  ['2-ready', 'screen=ready', 2200],
  ['3-before', 'screen=before', 600],
  ['4-alert', 'screen=ready&alert=1', 2200],
  ['5-end', 'screen=end', 300],
  ['5-end-rated', 'screen=end&state=rated', 300],
];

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
  return problems;
}

const browser = await chromium.launch();
const report = [];
for (const mode of modes) {
  const ctx = await browser.newContext({
    viewport: { width, height: 800 },
    deviceScaleFactor: scale,
    hasTouch: true,
    isMobile: true,
    reducedMotion: 'reduce',
  });
  const page = await ctx.newPage();
  const errors = [];
  page.on('console', (m) => m.type() === 'error' && errors.push(m.text()));
  page.on('pageerror', (e) => errors.push(e.message));
  for (const [name, query, wait] of SHOTS) {
    await page.goto(`${base}/prototype-phone-v3b.html?v=${MODES[mode]}&picker=0&${query}`);
    await page.waitForTimeout(wait);
    const prefix = `${width === 360 ? '' : `w${width}-`}${name}-${mode}`;
    await page.screenshot({ path: join(out, `${prefix}.png`) });
    // Long pages: also the end, so nothing below the fold goes unseen.
    const tall = await page.evaluate(() => document.documentElement.scrollHeight > innerHeight + 40);
    if (tall) {
      await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
      await page.waitForTimeout(150);
      await page.screenshot({ path: join(out, `${prefix}-end.png`) });
    }
    const problems = [...new Set(await page.evaluate(audit))];
    report.push({ shot: name, mode, width, problems, errors: [...errors] });
    console.log(`${prefix}: ${problems.length} problems, ${errors.length} errors${problems.length ? ' ' + JSON.stringify(problems) : ''}`);
    errors.length = 0;
  }
  await ctx.close();
}
await browser.close();
writeFileSync(join(out, `audit-prototype-${width}.json`), JSON.stringify(report, null, 2));
