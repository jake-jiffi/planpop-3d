import { chromium } from 'playwright';

const SCRATCHPAD = '/private/tmp/claude-501/-Users-jakeshelley-Documents-2d-to-3d/6fb76b13-4057-4c60-8c7d-ca29d83875fd/scratchpad';
const url = process.argv[2] || 'http://localhost:3000';
const suffix = process.argv[3] || '';
const output = `${SCRATCHPAD}/screenshot${suffix}.png`;

const browser = await chromium.launch();
const page = await browser.newPage({
  viewport: { width: 1440, height: 900 },
  deviceScaleFactor: 2,
});

await page.emulateMedia({ colorScheme: 'dark' });
await page.goto(url, { waitUntil: 'networkidle', timeout: 15000 });
await page.waitForTimeout(1500);

// Debug: check actual computed dimensions
const dims = await page.evaluate(() => {
  const body = document.body;
  const sections = document.querySelectorAll('section');
  const results = { bodyHeight: body.scrollHeight };
  sections.forEach((s, i) => {
    const rect = s.getBoundingClientRect();
    const style = getComputedStyle(s);
    results[`section${i}`] = {
      height: rect.height,
      paddingTop: style.paddingTop,
      paddingBottom: style.paddingBottom,
      top: rect.top + window.scrollY,
    };
  });
  return results;
});
console.log('Page dimensions:', JSON.stringify(dims, null, 2));

await page.screenshot({ path: output, fullPage: true });
console.log(`Screenshot saved to ${output}`);
await browser.close();
