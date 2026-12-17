// Screenshots of the phone v3 prototype at 360 x 800, in four modes, plus a small audit
// (console errors, sideways overflow, touch targets under 44 px, text contrast under 4.5:1).
// Run the dev server first (cd visit; npx vite --port 5199), then:
//   node docs/design/phone-v3/shoot.mjs [baseUrl]
// Uses the globally installed Playwright (npm i -g playwright).
import { createRequire } from 'node:module';
import { execSync } from 'node:child_process';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { writeFileSync } from 'node:fs';

const globalRoot = execSync('npm root -g').toString().trim();
const { chromium } = createRequire(join(globalRoot, 'noop.js'))('playwright');

const base = process.argv[2] ?? 'http://localhost:5199/prototype-phone-v3.html';
const out = dirname(fileURLToPath(import.meta.url));

const MODES = [
  ['standard', 1],
  ['calm', 2],
  ['dark', 3],
  ['text200', 4],
];
const SHOTS = [
  ['1-format', 'screen=format'],
  ['2-tour-audio', 'screen=tour&fmt=audio'],
  ['2-tour-sign-reconnecting', 'screen=tour&fmt=sign&net=reconnecting'],
  ['2-stop-open-audio', 'screen=tour&fmt=audio&sheet=stop'],
  ['2-stop-open-sign', 'screen=tour&fmt=sign&sheet=stop'],
  ['3-coming-up-preview', 'screen=tour&fmt=picture&sheet=preview'],
  ['4-ask-guide', 'screen=ask&fmt=audio'],
  ['5-explore', 'screen=explore&fmt=audio'],
  ['6-settings', 'screen=settings&fmt=audio'],
];

// Runs in the page: returns a list of problems.
function audit() {
  const problems = [];
  const vw = document.documentElement.clientWidth;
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
      if (s.backgroundImage !== 'none') return null; // gradient or picture: skip
      const c = lum(s.backgroundColor);
      if (c && c.a > 0.85) return c.l;
    }
    return lum(getComputedStyle(document.body).backgroundColor)?.l ?? 1;
  };
  const inShelf = (el) => el.closest('.p3-shelf');
  for (const el of document.querySelectorAll('body *')) {
    if (el.closest('.proto-picker, .visually-hidden')) continue;
    const direct = [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
    if (!direct) continue;
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height) continue;
    const s = getComputedStyle(el);
    const fg = lum(s.color);
    const bg = bgOf(el);
    if (!fg || bg == null) continue;
    const ratio = (Math.max(fg.l, bg) + 0.05) / (Math.min(fg.l, bg) + 0.05);
    if (ratio < 4.5) problems.push(`contrast ${ratio.toFixed(2)} "${el.textContent.trim().slice(0, 30)}"`);
    if (!inShelf(el) && r.right > vw + 1) problems.push(`text past the right edge: "${el.textContent.trim().slice(0, 30)}"`);
  }
  for (const el of document.querySelectorAll('button, a, input, [role=switch]')) {
    if (el.closest('.proto-picker')) continue;
    // A radio's target is its pill; a switch's target is its whole labelled row.
    const t = el.type === 'radio' ? el.nextElementSibling : el.getAttribute('role') === 'switch' ? el.closest('label') ?? el : el;
    const r = t.getBoundingClientRect();
    if (!r.width) continue;
    if (r.height < 43.5 || r.width < 43.5) problems.push(`small target ${Math.round(r.width)}x${Math.round(r.height)} "${(el.getAttribute('aria-label') || el.textContent).trim().slice(0, 30)}"`);
  }
  return problems;
}

const browser = await chromium.launch();
const report = [];
for (const [mode, v] of MODES) {
  const ctx = await browser.newContext({ viewport: { width: 360, height: 800 }, deviceScaleFactor: 2, hasTouch: true, isMobile: true });
  const page = await ctx.newPage();
  const errors = [];
  page.on('console', (m) => m.type() === 'error' && errors.push(m.text()));
  page.on('pageerror', (e) => errors.push(e.message));
  for (const [name, q] of SHOTS) {
    errors.length = 0;
    await page.goto(`${base}?v=${v}&picker=0&${q}`);
    await page.waitForLoadState('networkidle');
    await page.waitForTimeout(700);
    const file = `${name}-${mode}.png`;
    await page.screenshot({ path: join(out, file) });
    const files = [file];
    // At 200% the tab content scrolls: also capture its end.
    if (mode === 'text200') {
      const scrolled = await page.evaluate(() => {
        const el = document.querySelector('.p3-sheet') ?? document.querySelector('.p3-main') ?? document.scrollingElement;
        if (el.scrollHeight <= el.clientHeight + 4) return false;
        el.scrollTop = el.scrollHeight;
        return true;
      });
      if (scrolled) {
        await page.waitForTimeout(200);
        const f2 = `${name}-${mode}-end.png`;
        await page.screenshot({ path: join(out, f2) });
        files.push(f2);
      }
    }
    const problems = await page.evaluate(audit);
    report.push({ shot: name, mode, files, problems: [...new Set(problems)], errors: [...errors] });
    console.log(`${file}: ${problems.length} problems, ${errors.length} errors`);
  }
  await ctx.close();
}
await browser.close();
writeFileSync(join(out, 'audit.json'), JSON.stringify(report, null, 2));
