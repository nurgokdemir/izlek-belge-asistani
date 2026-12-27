const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
require('fs').mkdirSync('browser-results', { recursive: true });
const url = process.argv[2] || 'http://127.0.0.1:8765';
(async () => {
  const browser = await chromium.launch({
    ...(process.env.IZLEK_BROWSER ? { executablePath: process.env.IZLEK_BROWSER }
      : { channel: process.env.BROWSER_CHANNEL || 'msedge' }),
    headless: true,
  });
  for (const [width, height] of [
    [1440, 900],
    [390, 844],
    [360, 640],
  ]) {
    const page = await browser.newPage({ viewport: { width, height }, acceptDownloads: true });
    const errors = [];
    page.on('pageerror', (e) => errors.push(e.message));
    page.on('console', (m) => {
      if (m.type() === 'error') errors.push(m.text());
    });
    page.setDefaultTimeout(180000);
    await page.goto(url, { waitUntil: 'networkidle' });
    const ss = async (n) => page.screenshot({ path: 'browser-results/' + n + width + '.png' });
    await ss('start');
    const click = async (s) => page.locator(s).last().click();
    const q = async (text, partial) => {
      await page.fill('#question', text);
      await page.press('#question', 'Enter');
      await page.getByText(partial, { exact: false }).last().waitFor({ state: 'visible' });
    };
    await click('#sample');
    await page.waitForSelector('#suggestions button');
    await click('#suggestions button:nth-child(2)');
    await page.waitForSelector('.evidence button');
    await click('.evidence button');
    assert.match(await page.innerText('mark'), /250 TL/);
    await ss('mark');
    await click('#original');
    await page.waitForFunction(() => document.querySelector('#preview img')?.naturalWidth > 0);
    await ss('original');
    await click('#prev');
    await page.waitForFunction(() => document.querySelector('#page-no').innerText.includes('1 / 2'));
    await page.keyboard.press('Escape');
    await q('Atölye koordinatörü kim?', 'Ece Akın');
    await q('Öğle yemeğinde ne servis edilecek?', 'yeterli bilgi');
    await ss('refusal');
    await page.setInputFiles(
      '#file',
      ['Field-Notes.png', 'Teslim-Fisi.jpg', 'Tarama.pdf'].map((s) => path.resolve('examples', s))
    );
    await page.waitForFunction(() => document.getElementById('count').textContent === '4', null, {
      timeout: 180000,
    });
    await page.selectOption('#scope', { label: 'Teslim-Fisi.jpg' });
    await q('Seri numarası nedir?', 'MK-4821');
    await page.selectOption('#scope', { label: 'Tüm belgeler' });
    await q('Where is the collection point?', 'Pier 7, North Gate');
    await q('What is the archive access code?', '7316');
    await ss('all');
    await page.selectOption('#scope', { label: 'Kiyi-Atolyesi.pdf' });
    await q('What is the archive access code?', "couldn't find enough");
    const download = page.waitForEvent('download');
    await click('#export');
    const data = await (await download).path();
    assert.match(require('fs').readFileSync(data, 'utf8'), /MK-4821/);
    await click('#reset');
    await click('#accept');
    assert.equal(await page.locator('.turn').count(), 0);
    await click('#help');
    await ss('help');
    await page.keyboard.press('Escape');
    if (width < 850) await click('#menu');
    await click('#clear');
    await click('#accept');
    await page.waitForFunction(() => document.getElementById('count').textContent === '0');
    assert.deepEqual(errors, []);
    console.log(width, '✓ all smoke checks');
    await page.close();
  }
  await browser.close();
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
