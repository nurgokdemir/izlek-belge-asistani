// Run from the repository root with a live server. All uploads use an isolated session.
const { chromium } = require('playwright');
const path = require('node:path');
const fs = require('node:fs');
const assert = require('node:assert/strict');
const img = path.resolve('examples/Field-Notes.png');
const jpg = path.resolve('examples/Teslim-Fisi.jpg');
const pdf = path.resolve('examples/Kiyi-Atolyesi.pdf');
const url = process.argv[2] || 'http://localhost:8765/';
fs.mkdirSync('browser-results', { recursive: true });
(async () => {
  const browser = await chromium.launch(process.env.IZLEK_BROWSER ?
    {executablePath: process.env.IZLEK_BROWSER} : {channel: process.env.BROWSER_CHANNEL || 'msedge'});
  try {
    const page = await browser.newPage({viewport:{width:390,height:844}});
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    page.setDefaultTimeout(60000);
    await page.goto(url);
    const count = async n => page.waitForFunction(n => !document.querySelector('#attach').disabled &&
      document.querySelectorAll('#attachments .ready').length === n, n);
    const choose = async files => {
      const next = page.waitForEvent('filechooser');
      await page.click('#attach');
      await (await next).setFiles(files);
    };
    const screenshot = name => page.screenshot({path:'browser-results/attach-' + name + '.png'});
    const loaded = () => page.waitForFunction(() => [...document.querySelectorAll('#attachments .ready')]
      .every(el => el.querySelector('img')?.naturalWidth > 0));
    const verify = async () => {
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),true);
      const x = await page.locator('#attachments .detach').first().boundingBox();
      assert.ok(x && x.y > 0 && x.x+x.width <= page.viewportSize().width && x.y+x.height <= page.viewportSize().height);
    };
    await page.fill('#question','Where is the collection point?');
    await choose([img]);
    await page.waitForSelector('#attachments .pending img');
    await count(1);
    await loaded();
    await verify();
    await screenshot('phone');
    await page.click('#attachments .thumbnail');
    await page.waitForSelector('#reader[open] #preview img');
    await page.keyboard.press('Escape');
    await page.click('#attachments .detach');
    await count(0);
    assert.equal(await page.inputValue('#question'),'Where is the collection point?');
    assert.equal(await page.textContent('#count'),'0');
    assert.ok(await page.isDisabled('#send'));
    console.log('OK plus, thumbnail, full preview, remove, keep question');
    await choose([jpg,pdf]);
    await page.locator('#attachments .pending .detach').last().click();
    await count(1);
    assert.equal(await page.textContent('#count'),'1');
    assert.match(await page.textContent('#files'), /Teslim-Fisi/);
    await page.click('#attachments .detach');
    await count(0);
    console.log('OK cancel queued file');
    await choose([img]);
    await count(1);
    await loaded();
    await page.setViewportSize({width:1440,height:900});
    await verify();
    await screenshot('desktop');
    let rejectOnce = true;
    await page.route('**/api/ask', async route => {
      if (rejectOnce) {
        rejectOnce = false;
        return route.fulfill({status:400,json:{error:'Test retry'}});
      }
      return route.continue();
    });
    await page.click('#send');
    await page.waitForSelector('#ask-error:not([hidden])');
    await count(1);
    assert.equal(await page.inputValue('#question'),'Where is the collection point?');
    await page.click('#ask-retry');
    await page.waitForSelector('.evidence');
    await count(0);
    assert.match(await page.textContent('.response'),/Pier 7/);
    assert.equal(await page.locator('.sent-attachments img').count(),1);
    await screenshot('sent');
    console.log('OK retry, sent image, real response');
    await page.setViewportSize({width:360,height:640});
    await choose([jpg,pdf]);
    await count(2);
    await loaded();
    await verify();
    await screenshot('multi');
    assert.equal(await page.locator('#attachments .pdf-label').count(),1);
    await page.fill('#question','Next question');
    await page.locator('#attachments .detach').first().click();
    await count(1);
    await page.click('#attachments .detach');
    await count(0);
    assert.equal(await page.textContent('#count'),'1');
    assert.equal(await page.locator('.turn').count(),1);
    assert.equal(await page.inputValue('#question'),'Next question');
    await page.click('.sent-attachments .thumbnail');
    await page.waitForSelector('#reader[open] #preview img');
    await page.keyboard.press('Escape');
    // Exercise the browser's paste/drop handlers with in-memory sample files.
    const transfer = (file, type) => page.evaluate(({data, name, type}) => {
      const bytes = Uint8Array.from(atob(data), c => c.charCodeAt(0));
      const payload = new DataTransfer();
      payload.items.add(new File([bytes], name, {type:name.endsWith('.pdf') ? 'application/pdf' : 'image/jpeg'}));
      const e = type === 'paste' ? new ClipboardEvent(type, {clipboardData:payload}) :
        new DragEvent(type, {dataTransfer:payload});
      document.dispatchEvent(e);
    }, {data:fs.readFileSync(file).toString('base64'),name:path.basename(file),type});
    await transfer(jpg,'paste');
    await count(1);
    await transfer(pdf,'drop');
    await count(2);
    await loaded();
    assert.equal(await page.inputValue('#question'),'Next question');
    assert.equal(await page.locator('.sent-attachments img').count(),1);
    console.log('OK paste, drop, consecutive additions');
    assert.deepEqual(errors,[]);
    console.log('OK multi file, PDF, keep conversation and sent preview at 360px');
  } finally {
    await browser.close();
  }
})().catch(e=>{console.error(e);process.exitCode=1;});
