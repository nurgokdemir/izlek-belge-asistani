// Browser-only regression test. Serve the real UI, stub all API responses.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const base = new URL('/', process.argv[2] || 'http://localhost:8765/');

(async () => {
  const browser = await chromium.launch(process.env.IZLEK_BROWSER ?
    {executablePath: process.env.IZLEK_BROWSER} : {channel: process.env.BROWSER_CHANNEL || 'msedge'});
  try {
    const page = await browser.newPage({viewport:{width:360, height:640}});
    page.setDefaultTimeout(10000);
    const errors = [], requests = [], documents = [];
    const reference = {title:'Eulerian path', url:'https://en.wikipedia.org/wiki/Eulerian_path', language:'en',
      kind:'page', engine:'DuckDuckGo'};
    const references = [reference, {title:'Euler circuits', url:'https://www.baeldung.com/cs/',
      engine:'DuckDuckGo', kind:'snippet'}];
    page.on('pageerror', e => errors.push(e.message));
    await page.route('**/*', async route => {
      const req = route.request(), url = new URL(req.url());
      if (url.origin !== base.origin) {
        errors.push('Unexpected external request: ' + url.origin);
        return route.abort();
      }
      if (!url.pathname.startsWith('/api/')) return route.continue();
      if (url.pathname === '/api/model')
        return route.fulfill({json:{model:'mock', ready:true, embedding:'mock'}});
      if (url.pathname === '/api/documents')
        return route.fulfill({json:{documents, ocr:true}});
      if (url.pathname.startsWith('/api/documents/') && url.searchParams.has('image'))
        return route.fulfill({path:path.resolve('examples/Field-Notes.png')});
      if (url.pathname === '/api/ask') {
        const body = req.postDataJSON();
        requests.push(body);
        return route.fulfill({json:{mode:body.mode, model:'mock', supported:false, sources:[],
          answer:'Test ' + requests.length, original:body.mode === 'web' ? 'Original model answer' : null,
          references:body.mode === 'web' ? references : [], reference:body.mode === 'web' ? reference : null}});
      }
      errors.push('Unexpected API: ' + url.pathname);
      return route.abort();
    });
    const open = async query => {
      await page.goto(new URL(query, base).href);
      await page.waitForFunction(() => document.querySelector('#ocr-state').textContent.includes('hazır'));
    };
    const fits = async (...selectors) => {
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      for (const selector of selectors) {
        const rect = await page.locator(selector).boundingBox();
        assert.ok(rect && rect.width > 0 && rect.x >= 0 && rect.x + rect.width <= page.viewportSize().width,
          selector + ' outside viewport: ' + JSON.stringify(rect));
      }
    };
    const send = async question => {
      await page.fill('#question', question);
      await page.click('#send');
    };
    const answered = n => page.waitForFunction(n => document.querySelectorAll('.response').length === n, n);
    await open('/');
    assert.equal(await page.inputValue('#answer-mode'), 'document');
    await page.fill('#question','Konu nedir?');
    assert.ok(await page.isDisabled('#send'));
    await open('?mode=web');
    assert.equal(await page.inputValue('#answer-mode'), 'web');
    assert.equal(requests.length, 0);
    await open('?mode=general');
    assert.equal(await page.inputValue('#answer-mode'), 'general');
    await send('Algoritma nedir?');
    await answered(1);
    assert.equal(requests[0].mode, 'general');
    assert.ok(!('web_topic' in requests[0]) && !('web_confirmed' in requests[0]));
    assert.match(await page.textContent('.origin'), /Genel bilgi/);
    await send('Bir örnek verir misin?');
    await answered(2);
    assert.equal(requests[1].history.length, 1);
    console.log('OK strict default, opt-in general mode, no upload, local history');

    const question = 'Fluery Algoritması nedir?';
    await page.selectOption('#answer-mode', 'web');
    await send(question);
    await page.waitForSelector('#web-dialog[open]');
    assert.equal(await page.inputValue('#web-topic'), 'Fluery Algoritması');
    assert.equal(await page.inputValue('#web-provider'), 'wide');
    await fits('#web-dialog','#web-topic','#web-provider','#web-form .primary');
    await page.selectOption('#web-provider','google');
    await fits('#search-key');
    assert.ok(await page.isVisible('#search-key'));
    await page.fill('#search-key', 'testonly');
    await page.selectOption('#web-provider','news');
    assert.equal(await page.inputValue('#search-key'), '');
    assert.ok(await page.isDisabled('#search-key'));
    await page.selectOption('#web-provider','wide');
    await page.click('#web-form .secondary');
    assert.equal(await page.inputValue('#question'), question);
    assert.equal(requests.length, 2);
    await page.press('#question', 'Enter');
    await page.fill('#web-topic','Fleury algorithm');
    assert.equal(await page.getAttribute('#google-open','href'), 'https://www.google.com/search?q=Fleury%20algorithm');
    assert.equal(requests.length, 2);
    await page.click('#web-form .primary');
    await answered(3);
    assert.equal(requests.length, 3);
    assert.equal(requests[2].mode, 'web');
    assert.equal(requests[2].question, question);
    assert.equal(requests[2].web_topic, 'Fleury algorithm');
    assert.equal(requests[2].web_provider, 'wide');
    assert.equal(requests[2].web_confirmed, true);
    assert.deepEqual(requests[2].history, []);
    assert.equal(await page.locator('.reference-link').count(), 2);
    assert.equal(await page.locator('.reference-link').first().getAttribute('href'), reference.url);
    assert.match(await page.textContent('.web-references'), /Arama özeti/);
    await fits('.web-references');
    await page.click('.original summary');
    assert.ok(await page.isVisible('.original p[lang="en"]'));
    await send('Başka bir örnek nedir?');
    await page.waitForSelector('#web-dialog[open]');
    await page.keyboard.press('Escape');
    assert.equal(requests.length, 3);
    await page.selectOption('#answer-mode','document');
    assert.ok(await page.isDisabled('#send'));
    console.log('OK web consent per question, cancel, edit, separate history and reference link');

    documents.push(...['a','b'].map(id => ({id, name:'Ders notları ' + id + '.png', pages:1, warnings:[]})));
    await open('/');
    await page.waitForSelector('#scope');
    for (const width of [360, 390, 1440]) {
      await page.setViewportSize({width, height:width === 360 ? 640 : 844});
      for (const mode of ['general', 'web', 'document']) {
        await page.selectOption('#answer-mode', mode);
        await fits('#attach', '#answer-mode', '#scope', '#send');
      }
    }
    await page.selectOption('#scope','b');
    await send(question);
    await answered(1);
    assert.equal(requests[3].document_id, 'b');
    assert.equal(requests[3].mode, 'document');
    assert.ok(!('web_topic' in requests[3]) && !('web_confirmed' in requests[3]));
    await page.click('.general-retry');
    assert.equal(await page.inputValue('#answer-mode'), 'general');
    assert.equal(await page.inputValue('#scope'), 'b');
    assert.deepEqual(errors, []);
    console.log('OK compact controls with two documents, scope, general retry, no external requests');
  } finally {
    await browser.close();
  }
})().catch(e => {console.error(e); process.exitCode = 1;});
