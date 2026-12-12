// Run against a deployed static build. No Python server or user files needed.
'use strict';
const assert = require('node:assert/strict');
const { chromium } = require('playwright-core');
const { PDFDocument, PDFName, StandardFonts, rgb } = require('pdf-lib');
const { unzipSync, unzlibSync } = require('fflate');

const site = new URL(process.env.PAPERFISH_PAGES_URL || 'https://paperfish.test/PaperFish-PDF/');
assert(['http:', 'https:'].includes(site.protocol));
if (!/\/(?:index\.html)?$/.test(site.pathname)) site.pathname += '/';
site.hash = 'home';
const root = new URL('.', site).pathname;
const tools = ['merge','split','extract','delete','rotate','organize','crop','numbers','images','scan','toimg','text'];
const labels = ['ALPHA', 'BETA', 'GAMMA', 'DELTA'];
const widths = [300, 600, 354, 510];

async function fixture(name, indexes) {
  const doc = await PDFDocument.create();
  const font = await doc.embedFont(StandardFonts.Helvetica);
  for (const i of indexes) {
    const page = doc.addPage([widths[i], 420]);
    page.drawRectangle({x: 10, y: 10, width: 60, height: 80, color: rgb(.1, .6, .7)});
    page.drawText(labels[i], {x: 40, y: 300, font, size: 20});
  }
  return {name, mimeType: 'application/pdf', buffer: Buffer.from(await doc.save())};
}

// The fixtures and the page-number tool both draw Helvetica using hex strings.
// Decode the real exported content streams, including newly added page numbers.
function strings(page) {
  const contents = page.node.Contents();
  const streams = contents.asArray ? contents.asArray() : [contents];
  return streams.flatMap(ref => {
    const stream = page.doc.context.lookup(ref);
    let bytes = stream.getContents();
    if (String(stream.dict.get(PDFName.of('Filter'))) === '/FlateDecode') bytes = unzlibSync(bytes);
    const ops = Buffer.from(bytes).toString('latin1');
    return Array.from(ops.matchAll(/<([0-9a-f]+)>\s*Tj/gi), m => Buffer.from(m[1], 'hex').toString());
  });
}

async function pages(bytes, order, angles = order.map(() => 0)) {
  const list = (await PDFDocument.load(bytes)).getPages();
  assert.deepEqual(list.map(p => p.getWidth()), order.map(i => widths[i]));
  assert.deepEqual(list.map(p => strings(p)[0]), order.map(i => labels[i]));
  assert.deepEqual(list.map(p => p.getRotation().angle), angles);
  return list;
}

async function imagePages(bytes, sizes) {
  const list = (await PDFDocument.load(bytes)).getPages();
  assert.deepEqual(list.map(p => [p.getWidth(), p.getHeight()]), sizes);
  for (const page of list) {
    const images = page.node.Resources().lookup(PDFName.of('XObject'));
    assert(images.keys().some(k => String(images.lookup(k).dict.get(PDFName.of('Subtype'))) === '/Image'));
  }
}

async function test(context) {
  const violations = [], errors = [], downloads = [];
  await context.route('**/*', async route => {
    const req = route.request(), u = new URL(req.url());
    if (['data:', 'blob:'].includes(u.protocol)) return route.continue();
    const asset = u.pathname === site.pathname || /\.(?:html|css|m?js|svg|png|jpe?g|ico|webp|bcmap|wasm|ttf|otf|pfb|woff2?|json)$/i.test(u.pathname);
    if (['GET','HEAD'].includes(req.method()) && u.origin === site.origin && u.pathname.startsWith(root) &&
        !/\/(?:ping|run)(?:\/|$)/i.test(u.pathname) && asset && (!u.search || u.search === site.search)) {
      if (!process.env.PAPERFISH_PAGES_URL) {
        // Resolve the local build through Playwright, without opening a listening port.
        const path = require('node:path');
        const dist = path.resolve(__dirname, '../dist');
        const file = path.resolve(dist, u.pathname.slice(root.length) || 'index.html');
        if (!file.startsWith(dist + path.sep)) return route.abort();
        const type = file.endsWith('.mjs') ? 'text/javascript' : undefined;
        return route.fulfill({path:file,contentType:type});
      }
      return route.continue();
    }
    violations.push(req.method() + ' ' + u.origin + u.pathname);
    return route.abort();
  });
  await context.routeWebSocket('**/*', ws => {
    violations.push('WebSocket');
    return ws.close();
  });
  const page = await context.newPage();
  page.setDefaultTimeout(30000);
  const loc = s => page.locator(s);
  const field = name => loc('#settings [name="' + name + '"]');
  const error = loc('#error:not([hidden])');
  const run = loc('#run');
  page.on('pageerror', e => {console.error(e.message);errors.push(e.message)});
  page.on('console', e=>{if(e.type()==='error')console.error(e.text().slice(0,200))});
  page.on('download', item => downloads.push(item));
  const primary = await fixture('three-pages.pdf', [0,1,2]);
  const annex = await fixture('appendix.pdf', [3]);
  const completed = [];
  let current;
  async function open(id, files = primary) {
    current = id;
    if (completed.length) await loc('nav a[href="#home"]').click();
    await loc('#cards a[href="#' + id + '"]').click();
    await loc('#pick').setInputFiles(files);
    await loc('#work .line, #error:not([hidden])').first().waitFor();
    if (await error.isVisible()) throw Error(id + ': ' + await error.innerText());
  }
  async function reject(pattern) {
    const count = downloads.length;
    await run.click();
    await error.waitFor();
    assert.match(await error.innerText(), pattern);
    assert.equal(downloads.length, count);
  }
  async function download(extension = 'pdf') {
    const index = downloads.length;
    await run.click();
    await loc('#save, #error:not([hidden])').first().waitFor();
    if (await error.isVisible()) throw Error(current + ': ' + await error.innerText());
    const item = downloads[index] || await page.waitForEvent('download');
    assert(item.suggestedFilename().endsWith('.' + extension), item.suggestedFilename());
    const chunks = [];
    for await (const chunk of await item.createReadStream()) chunks.push(chunk);
    assert.equal(downloads.length, index + 1);
    completed.push(current);
    return Buffer.concat(chunks);
  }
  try {
    const response = await page.goto(site.href);
    assert(response?.ok(), 'Static site unavailable at ' + site.href);
    await loc('#cards a').first().waitFor();
    const cards = await loc('#cards a').evaluateAll(links => links.map(a => a.hash.slice(1)));
    assert.deepEqual(cards.sort(), [...tools].sort());

    await open('merge', [primary, annex]);
    await loc('[data-do=right]').first().click();
    await pages(await download(), [3,0,1,2]);

    await open('split');
    await field('groups').fill('1-2,3');
    const parts = unzipSync(await download('zip'));
    assert.deepEqual(Object.keys(parts).sort(), ['part_001.pdf','part_002.pdf']);
    await pages(parts['part_001.pdf'], [0,1]);
    await pages(parts['part_002.pdf'], [2]);

    await open('extract');
    await field('pages').fill('4');
    await reject(/out of range/i);
    await field('pages').fill('3,1');
    await pages(await download(), [2,0]);

    await open('delete');
    await field('pages').fill('1-3');
    await reject(/delete every page/i);
    await field('pages').fill('2');
    await pages(await download(), [0,2]);

    await open('rotate');
    await field('angle').selectOption('270');
    await field('pages').fill('2');
    await pages(await download(), [0,1,2], [0,270,0]);

    await open('organize');
    await loc('[data-do=turn]').first().click();
    await loc('[data-do=right]').first().click();
    await loc('[data-do=remove]').last().click();
    await pages(await download(), [1,0], [0,90]);

    await open('crop');
    await field('pages').fill('1');
    for (const [side, mm] of Object.entries({left: 4, right: 8, top: 6, bottom: 10})) {
      await field(side).fill(String(mm));
    }
    const cropped = await pages(await download(), [0,1,2]);
    const box = cropped[0].getCropBox(), k = 72 / 25.4;
    for (const [key, value] of Object.entries({x: 4*k, y: 10*k, width: 300-12*k, height: 420-16*k})) {
      assert(Math.abs(box[key]-value) < .01, 'Incorrect crop ' + key);
    }
    assert.deepEqual(cropped[1].getCropBox(), cropped[1].getMediaBox());

    await open('numbers');
    await field('pages').fill('2-3');
    await field('start').fill('7');
    await field('style').selectOption('total');
    const numbered = await pages(await download(), [0,1,2]);
    assert.deepEqual(numbered.map(strings), [['ALPHA'], ['BETA','8 / 9'], ['GAMMA','9 / 9']]);

    await open('text');
    await field('pages').fill('3-2');
    assert.deepEqual((await download('txt')).toString('utf8').trim().split(/\s+/), ['GAMMA','BETA']);

    // Feed two real rasters back through both image tools, testing both orientations.
    await open('toimg');
    await field('pages').fill('1-2');
    await field('format').selectOption('png');
    await field('dpi').selectOption('96');
    const images = Object.entries(unzipSync(await download('zip'))).sort(([a],[b]) => a.localeCompare(b)).map(([name, data]) => ({
      name, mimeType: 'image/png', buffer: Buffer.from(data)
    }));
    assert.equal(images.length, 2);
    for (const [i,{buffer}] of images.entries()) {
      assert.equal(buffer.subarray(0,8).toString('hex'), '89504e470d0a1a0a');
      assert.equal(buffer.readUInt32BE(16), [400,800][i]);
      assert.equal(buffer.readUInt32BE(20), 560);
    }
    await open('images', images);
    await imagePages(await download(), [[300,420],[600,420]]);
    await open('scan', images);
    await imagePages(await download(), [[595,842],[842,595]]);
    assert.deepEqual(completed.sort(), [...tools].sort());
    assert.equal(downloads.length, tools.length);
  } catch (err) {
    console.error('Failed during', current || 'site loading', {violations, errors});
    throw err;
  }
  assert.deepEqual(violations, [], 'Unexpected network requests: ' + violations.join(', '));
  assert.deepEqual(errors, []);
  console.log('Passed 12 static tools, 12 real downloads, two invalid ranges and the network checks.');
}

(async () => {
  const browser = await chromium.launch({channel: 'msedge', headless: true});
  try {
    await test(await browser.newContext({
      acceptDownloads: true, serviceWorkers: 'block', viewport: {width: 1440, height: 960}
    }));
  } finally {
    await browser.close();
  }
})().catch(error => {console.error(error); process.exitCode = 1});
