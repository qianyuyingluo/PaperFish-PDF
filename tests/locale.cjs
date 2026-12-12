// Run with "node tests/locale.cjs" against an already running local server.
// A clean browser context and a two-page PDF kept in memory isolate the test.
const assert = require('node:assert/strict');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
const {chromium} = require('playwright-core');
const base = new URL('/', process.env.PAPERFISH_URL || 'http://127.0.0.1:18744');
assert.equal(base.hostname, '127.0.0.1');
const pdf = {
  name:'locale-test.pdf', mimeType:'application/pdf',
  buffer:execFileSync(path.resolve(__dirname, '../.venv/Scripts/python.exe'), ['-B', '-c', [
    'import pymupdf, sys',
    'd = pymupdf.open()',
    'for i in (1, 2): d.new_page().insert_text((55, 70), f"Test page {i}")',
    'sys.stdout.buffer.write(d.tobytes())',
  ].join('\n')]),
};

async function run(page) {
  const failures = new Set();
  const loc = selector => page.locator(selector);
  page.on('pageerror', error => failures.add('JavaScript error: ' + error.message));
  page.setDefaultTimeout(7500);

  async function english(label) {
    const issues = await page.evaluate(() => {
      // Skip the names of languages in the picker, not the picker's accessible name.
      const issues = [];
      const check = value => {
        if (value && /\p{Script=Han}/u.test(value)) issues.push(value.trim().slice(0,120));
      };
      check(document.title);
      for (const el of document.body.querySelectorAll('*')) {
        if (!el.getClientRects().length || getComputedStyle(el).visibility === 'hidden') continue;
        for (const attr of ['aria-label','placeholder','title','alt']) check(el.getAttribute(attr));
        if (el.closest('#language')) continue;
        if (el.matches('select')) for (const option of el.options) check(option.text);
        if (el.matches('input[type=text],textarea')) check(el.value);
        for (const node of el.childNodes) if (node.nodeType === Node.TEXT_NODE) check(node.nodeValue);
      }
      const over = document.documentElement.scrollWidth - innerWidth;
      if (over > 1) issues.push('page overflows by ' + over + 'px at ' + innerWidth + 'px');
      return [...new Set(issues)];
    });
    for (const issue of issues) failures.add(label + ' — ' + issue);
  }

  async function route(id, expected) {
    await page.goto(base.href + '#' + id);
    await page.waitForFunction(title => document.querySelector('#task h1')?.textContent === title, expected);
    assert((await page.title()).includes(expected));
  }

  async function language(code) {
    await Promise.all([page.waitForEvent('load'), loc('#language').selectOption(code)]);
    assert.equal(await loc('#language').inputValue(),code);
    assert.equal(await loc('html').getAttribute('lang'),code === 'zh' ? 'zh-CN' : 'en');
  }

  async function error(regex) {
    await loc('#error').waitFor();
    assert.match(await loc('#error').innerText(),regex);
    await english('error on ' + new URL(page.url()).hash);
  }

  await page.goto(base.href);
  assert.equal(await loc('html').getAttribute('lang'),'en');
  assert.equal(await loc('#language').inputValue(),'en');
  assert.match(await loc('#home h1').innerText(),/toolbox|tools/i);
  await english('home');
  const tools = await loc('.card a').evaluateAll(links => links.map(link => ({
    id:link.hash.slice(1), title:link.querySelector('h3').textContent,
  })));
  assert.equal(tools.length,36);
  assert.equal(new Set(tools.map(t => t.id)).size,36);
  assert.equal(await loc('[data-cat]').count(),6);
  const categories = new Set();
  for (let i=1; i<6; i++) {
    await loc('[data-cat="'+i+'"]').click();
    const ids = await loc('.card a').evaluateAll(items => items.map(a => a.hash.slice(1)));
    assert(ids.length && ids.length < tools.length);
    ids.forEach(id => categories.add(id));
    await english('category ' + i);
  }
  assert.deepEqual(categories,new Set(tools.map(t => t.id)));
  await loc('[data-cat="0"]').click();
  assert.equal(await loc('.card').count(),36);
  await loc('#search').fill('PDF to Word');
  await loc('.card a[href="#word"]').waitFor();
  await loc('#search').fill('NoMatchingTool1234');
  await loc('#cards .empty').waitFor();
  await english('empty search');
  await loc('#search').fill('');
  await loc('[data-fav=word]').click();
  assert.match(await loc('#toast').innerText(),/added/i);
  await loc('nav a[href="#favorites"]').click();
  await loc('nav a[href="#favorites"].active').waitFor();
  assert.equal(await loc('.card').count(),1);
  await english('favorites');
  await loc('.card a[href="#word"]').click();
  await loc('#task h1').waitFor();
  assert.equal(await loc('#task h1').innerText(),'PDF to Word');
  await language('zh');
  assert.equal(new URL(page.url()).hash,'#word');
  assert.equal(await loc('#task h1').innerText(),'PDF 转 Word');
  await page.reload();
  assert.equal(await loc('#language').inputValue(),'zh');
  assert.equal(await loc('#task h1').innerText(),'PDF 转 Word');
  await loc('#help').click();
  assert.match(await loc('#dialog h2').innerText(),/帮助/);
  await loc('#close').click();
  await language('en');
  await page.reload();
  assert.equal(new URL(page.url()).hash,'#word');
  assert.equal(await loc('#language').inputValue(),'en');
  assert.equal(await loc('#task h1').innerText(),'PDF to Word');
  await loc('#help').click();
  await loc('#dialog').waitFor();
  assert.match(await loc('#dialog').innerText(),/PaperFish/);
  await english('help');
  await loc('#close').click();
  await loc('nav a[href="#favorites"]').click();
  await loc('[data-fav=word].chosen').click();
  await loc('#cards .empty').waitFor();
  assert.match(await loc('#toast').innerText(),/removed/i);
  await english('empty favorites');
  console.log('English default, six categories, search, favorites, help and language persistence checked.');

  for (const {id,title} of tools) {
    await route(id,title);
    assert.match(await loc('#run').innerText(),/[a-z]/i);
    await english(id);
  }
  console.log('Checked all 36 tool screens, including field labels, options, placeholders and tooltips.');

  await route('word','PDF to Word');
  await loc('#run').click();
  await error(/choose|select/i);
  await route('split','Split PDF');
  await loc('#pick').setInputFiles({...pdf,buffer:Buffer.from('broken PDF')});
  await error(/pdf/i);
  await route('extract','Extract Pages');
  await loc('#pick').setInputFiles(pdf);
  await loc('#work .line').waitFor();
  await loc('[name=pages]').fill('3');
  await loc('#run').click();
  await error(/1.*2|2 pages/i);
  await loc('[name=pages]').fill('1');
  const [download] = await Promise.all([page.waitForEvent('download'),loc('#run').click()]);
  await loc('.success').waitFor();
  assert.match(download.suggestedFilename(),/Extract.*Pages.*\.pdf$/i);
  await english('download');
  await loc('nav a[href="#recent"]').click();
  await loc('.card a[href="#extract"]').waitFor();
  await english('recent');
  await loc('#help').click();
  await loc('#clear').click();
  await loc('#cards .empty').waitFor();
  await english('empty recent');
  console.log('English client and API errors, dynamic page limits, download and recent tools checked.');

  for (const width of [390,320]) {
    await page.setViewportSize({width,height:820});
    await loc('nav a[href="#home"]').click();
    await loc('#home').waitFor();
    await english('mobile home');
    await loc('#help').click();
    await english('mobile help');
    await loc('#close').click();
    for (const {id,title} of tools.filter(t => ['word','watermark','ppt','html','translate','protect','edit'].includes(t.id))) {
      await route(id,title);
      await english('mobile ' + id);
    }
  }
  console.log('Mobile layouts checked at 390px and 320px.');
  await page.setViewportSize({width:1360,height:890});
  for (const {id,title} of tools.filter(t => ['organize','sign','redact','forms','word'].includes(t.id))) {
    await route(id,title);
    await loc('#pick').setInputFiles(pdf);
    await loc('#work .line').waitFor();
    await english('loaded ' + id);
  }
  const samples = ['Wavefront Study', 'Quarterly Review', 'Highland Trails'];
  for (const [i, name] of samples.entries()) {
    await page.goto(base.href + '#home');
    await route('edit','Edit PDF');
    await loc('.sample-list input').nth(i).check();
    await loc('#run').click();
    await loc('#canvas').waitFor();
    await loc('.pf-busy').waitFor({state:'hidden'});
    assert((await loc('#task').innerText()).includes(name+'.pdf'));
    assert.equal(await loc('#layerList .pf-layer').count(), [2,1,2][i]);
    await english(name);
  }
  console.log('All three English examples reopened with editable objects.');
  await page.goto(base.href + '#home');
  await route('edit','Edit PDF');
  await loc('#pick').setInputFiles(pdf);
  await loc('#canvas').waitFor();
  await loc('.pf-busy').waitFor({state:'hidden'});
  await english('loaded editor');
  await loc('[data-tool=text]').click();
  await loc('#canvas').click({position:{x:115,y:150}});
  await loc('#editText').fill('Inserted');
  await loc('#editText').press('Control+Enter');
  await loc('#fontSize').waitFor();
  await english('text properties');
  await page.setViewportSize({width:390,height:820});
  await english('mobile editor');
  console.log('Loaded page controls, PDF editor and text properties checked.');
  assert.equal(failures.size,0,[...failures].join('\n'));
  console.log('Locale regression passed.');
}

(async () => {
  const browser = await chromium.launch({channel:'msedge',headless:true});
  try {
    await run(await browser.newPage({viewport:{width:1360,height:890}, locale:'zh-CN',acceptDownloads:true}));
  } finally {
    await browser.close();
  }
})().catch(error => {console.error(error);process.exitCode=1});
