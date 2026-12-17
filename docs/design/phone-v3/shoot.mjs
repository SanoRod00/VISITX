// Screenshots of the phone v3 visitor app, plus an audit of each screen: console errors,
// sideways overflow, touch targets under 44 px, text contrast under 4.5:1, and content (or a
// focused field) left under the dock at the end of the page.
//
// Needs the cloud (cloud/dev.ps1) with DEMO1 published, and the dev server. The guide's live
// session is played by the script (the guide at stop 2), so no one has to start a tour:
//   cd visit; npx vite --port 5199
//   node docs/design/phone-v3/shoot.mjs --out docs/design/phone-v3 --scale 1 --modes standard,calm
//   node docs/design/phone-v3/shoot.mjs --out <folder> --scale 2            (every mode)
//   node docs/design/phone-v3/shoot.mjs --out <folder> --width 320 --modes standard,text200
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
const out = arg('out', 'docs/design/phone-v3');
const scale = Number(arg('scale', '1'));
const width = Number(arg('width', '360'));
const code = arg('code', 'DEMO1');
const MODES = {
  standard: { calm: false, textScale: 1, appearance: 'light' },
  calm: { calm: true, textScale: 1, appearance: 'light' },
  dark: { calm: false, textScale: 1, appearance: 'dark' },
  text200: { calm: false, textScale: 2, appearance: 'light' },
};
const modes = arg('modes', Object.keys(MODES).join(',')).split(',');
mkdirSync(out, { recursive: true });

// Runs in the page: a list of problems on the screen as it is.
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

// Runs in the page: scrolled to its end, the page's last content and any focused field must sit
// fully above the dock ("Now on tour" bar and tabs).
async function endCheck() {
  const dock = document.querySelector('.dock');
  const main = document.querySelector('.tabs-page main');
  if (!dock || !main) return [];
  const problems = [];
  window.scrollTo(0, document.documentElement.scrollHeight);
  await new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok)));
  const top = dock.getBoundingClientRect().top;
  const last = [...main.querySelectorAll('*')].filter((e) => e.getBoundingClientRect().height > 0).pop();
  if (last && last.getBoundingClientRect().bottom > top + 1) problems.push(`the end of the page stays under the dock: "${(last.textContent || last.tagName).trim().slice(0, 30)}"`);
  const field = main.querySelector('input, textarea');
  if (field) {
    window.scrollTo(0, 0);
    field.focus();
    field.scrollIntoView({ block: 'nearest' });
    await new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok)));
    if (field.getBoundingClientRect().bottom > dock.getBoundingClientRect().top + 1) problems.push(`the focused field "${field.placeholder || field.name}" sits under the dock`);
    field.blur();
  }
  window.scrollTo(0, 0);
  return problems;
}

const browser = await chromium.launch();
const report = [];

async function shoot(page, name, mode, errors) {
  await page.waitForTimeout(700);
  const file = `${width === 360 ? '' : `w${width}-`}${name}-${mode}.png`;
  await page.screenshot({ path: join(out, file) });
  const problems = [...new Set([...(await page.evaluate(audit)), ...(await page.evaluate(endCheck))])];
  report.push({ shot: name, mode, width, file, problems, errors: [...errors] });
  console.log(`${file}: ${problems.length} problems, ${errors.length} errors`);
  errors.length = 0;
}

for (const mode of modes) {
  for (const format of ['audio', 'sign']) {
    const ctx = await browser.newContext({
      viewport: { width, height: 800 },
      deviceScaleFactor: scale,
      hasTouch: true,
      isMobile: true,
      reducedMotion: 'reduce', // still frames: no sheet half-way up
    });
    const settings = { format, soundAlerts: false, visitorId: 'vshoot', ...MODES[mode] };
    await ctx.addInitScript((s) => localStorage.setItem('visitx.settings', JSON.stringify(s)), settings);
    const page = await ctx.newPage();
    // The guide: live at stop 2. The stream is refused, so the phone follows by polling.
    let linkUp = true;
    await page.route('**/live/state', (r) =>
      linkUp
        ? r.fulfill({ json: { position: 2, status: 'live', seq: 2, at: new Date().toISOString() } })
        : r.abort(),
    );
    await page.route('**/live/stream*', (r) => r.abort());
    const errors = [];
    // Refused requests are part of the play, not errors.
    const real = (text) => !/ERR_FAILED|ERR_ABORTED/.test(text);
    page.on('console', (m) => m.type() === 'error' && real(m.text()) && errors.push(m.text()));
    page.on('pageerror', (e) => errors.push(e.message));

    await page.goto(`${base}/?code=${code}`);
    await page.waitForURL('**/format');
    if (format === 'audio') await shoot(page, '1-format', mode, errors);
    await page.locator(`.format-tile-item.is-${format} button`).click();
    await page.getByRole('button', { name: /start the tour/i }).click({ timeout: 30000 });
    await page.waitForURL('**/tour/stop');
    await shoot(page, `2-stop-open-${format}`, mode, errors);
    await page.keyboard.press('Escape');
    await page.waitForURL(/\/tour$/);

    if (format === 'audio') {
      await shoot(page, '2-tour-audio', mode, errors);
      await page.locator('.upcard').first().click();
      await page.waitForURL('**/tour/preview/**');
      await shoot(page, '3-coming-up-preview', mode, errors);
      await page.keyboard.press('Escape');
      for (const [tab, name] of [['Explore', '5-explore'], ['Ask guide', '4-ask-guide'], ['Settings', '6-settings']]) {
        await page.locator('.tabbar-tab', { hasText: tab }).click();
        await shoot(page, name, mode, errors);
      }
    } else {
      // Cut the link: the strip says "Reconnecting, you won't miss a stop".
      linkUp = false;
      await page.waitForSelector('.strip', { timeout: 20000 });
      await shoot(page, '2-tour-sign-reconnecting', mode, errors);
    }
    await ctx.close();
  }
}
await browser.close();
writeFileSync(join(out, `audit-${width}.json`), JSON.stringify(report, null, 2));
