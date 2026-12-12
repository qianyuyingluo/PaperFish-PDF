// Run against a local PaperFish instance: node tests/editor.cjs
// Set PAPERFISH_URL to use a different local port. No personal documents needed.
const assert = require('node:assert/strict');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
const {chromium} = require('playwright-core');
const root = path.resolve(__dirname, '..');
const out = path.resolve(root, '.test-output/editor-test');
const python = path.join(root, '.venv', 'Scripts', 'python.exe');
const url = new URL('/#edit', process.env.PAPERFISH_URL || 'http://127.0.0.1:18744');
assert(['127.0.0.1','localhost'].includes(url.hostname));

function fixture(...args) {
  execFileSync(python, ['-X', 'utf8', path.join(__dirname, 'editor_fixture.py'), ...args],
               {stdio:'inherit', cwd:root});
}

async function check(page) {
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  page.setDefaultTimeout(12000);
  const loc = selector => page.locator(selector);
  const canvas = loc('#canvas'), selected = loc('.pf-selection:visible');
  const text = loc('#editText'), grip = loc('[data-grip=se]:visible');
  const snap = name => page.screenshot({path:path.join(out, name+'.png'), fullPage:true});

  async function load(filename) {
    // Force a fresh editor, so a reopen can't pass by retaining in-memory objects.
    await page.goto('about:blank');
    await page.goto(url.href);
    await loc('#pick').setInputFiles(path.join(out, filename));
    await loc('#canvas, #error:not([hidden])').first().waitFor();
    if (await loc('#error').isVisible()) throw Error(await loc('#error').textContent());
    await pageShape(false);
    await canvas.scrollIntoViewIfNeeded();
  }

  async function pageShape(landscape) {
    await page.waitForFunction(wide => {
      const c = document.getElementById('canvas');
      if (!c) return false;
      const r = c.getBoundingClientRect();
      return r.width > 100 && Math.abs(r.width/r.height - (wide ? 700/480 : 595/842)) < .03;
    }, landscape);
  }

  async function flip(next) {
    await loc(next ? '[data-do=next]' : '[data-do=prev]').click();
    await pageShape(next);
    await canvas.scrollIntoViewIfNeeded();
  }

  // Convert the visible selection to PDF points, independent of preview size.
  async function box() {
    await selected.waitFor();
    const [r, c] = await Promise.all([selected.boundingBox(), canvas.boundingBox()]);
    assert(r && c);
    return {x:(r.x-c.x)*595/c.width, y:(r.y-c.y)*842/c.height,
            width:r.width*595/c.width, height:r.height*842/c.height};
  }

  async function point(x, y) {
    const c = await canvas.boundingBox();
    return [c.x + x*c.width, c.y + y*c.height];
  }

  async function click(x, y) {
    await page.mouse.click(...await point(x,y));
  }

  async function center(locator) {
    await locator.scrollIntoViewIfNeeded();
    const r = await locator.boundingBox();
    return [r.x+r.width/2, r.y+r.height/2];
  }

  async function drag(locator, dx, dy) {
    const [x, y] = await center(locator);
    const c = await canvas.boundingBox();
    await page.mouse.move(x, y);
    await page.mouse.down();
    await page.mouse.move(x + dx*c.width/595, y + dy*c.height/842, {steps:12});
    await page.mouse.up();
  }

  async function insertText(x, y, value) {
    await loc('[data-tool=text]').click();
    await click(x, y);
    await text.fill(value);
    await text.press('Control+Enter');
    await text.waitFor({state:'hidden'});
  }

  async function editTextAt(x, y, previous, value) {
    await page.mouse.dblclick(...await point(x,y));
    assert.equal(await text.inputValue(), previous);
    await text.fill(value);
    await text.press('Control+Enter');
    await text.waitFor({state:'hidden'});
  }

  async function save(filename, spec) {
    const [download] = await Promise.all([
      Promise.race([
        page.waitForEvent('download', {timeout:40000}),
        loc('#error:not([hidden])').waitFor({timeout:40000}).then(async () => {
          throw Error(await loc('#error').textContent());
        }),
      ]),
      loc('#run').click(),
    ]);
    await download.saveAs(path.join(out, filename));
    fixture(filename, JSON.stringify(spec));
  }

  try {
    await load('source.pdf');
    await loc('#sticker').setInputFiles(path.join(out,'insert.png'));
    const start = await box();
    assert(Math.abs(start.width/start.height - 16/9) < .06, JSON.stringify(start));
    await snap('01-selected');
    const dx = (start.x+start.width/2 > 290 ? 205 : 370) - (start.x+start.width/2);
    const dy = 335 - (start.y+start.height/2);
    await drag(selected,dx,dy);
    const moved = await box();
    assert(Math.abs(moved.x-start.x-dx)<6 && Math.abs(moved.y-start.y-dy)<6,
           JSON.stringify({start,moved,dx,dy}));
    await drag(grip,40,22.5);
    const enlarged = await box();
    assert(enlarged.width>moved.width+15 && enlarged.height>moved.height+8);
    assert(Math.abs(enlarged.width/enlarged.height-16/9)<.06);
    await loc('#objectWidth').fill('180');
    await loc('#objectWidth').press('Tab');
    const resized = await box();
    assert(Math.abs(resized.width-180)<3, JSON.stringify(resized));

    // The image tool must stop placing copies after the initial insertion.
    await click(.85,.76);
    await selected.waitFor({state:'hidden'});
    const imgX=(resized.x+resized.width/2)/595, imgY=(resized.y+resized.height/2)/842;
    await click(imgX,imgY);
    const before = await box();
    await page.keyboard.press('ArrowRight');
    const after = await box();
    assert(after.x > before.x && after.x-before.x < 4);
    await page.keyboard.press('Control+z');
    assert(Math.abs((await box()).x-before.x)<.2);
    await page.keyboard.press('Control+y');
    assert(Math.abs((await box()).x-after.x)<.2);
    await page.keyboard.press('Delete');
    await selected.waitFor({state:'hidden'});
    await loc('[data-cmd=undo]').click();
    await click(imgX,imgY);
    const image = await box();
    assert(Math.abs(image.x-after.x)<.2);
    console.log('image placement, resize, undo and redo',image);

    await insertText(.20,.66,'Sample');
    if (!await selected.count()) await click(.21,.67);
    const initialText = await box();
    const tx = (initialText.x+10)/595, ty = (initialText.y+initialText.height/2)/842;
    await editTextAt(tx,ty,'Sample','Edited');
    if (!await selected.count()) await click(tx,ty);
    await loc('#fontSize').fill('20');
    await loc('#fontSize').press('Tab');
    await snap('02-typography');
    await flip(true);
    const second = '第二页';
    await insertText(.25,.57,second);
    await flip(false);
    await click(imgX,imgY);
    assert(Math.abs((await box()).width-image.width)<.3);
    await save('edited.pdf',{text:'Edited',old:'Sample',size:20,image,second});

    await load('edited.pdf');
    await click(imgX,imgY);
    const restored = await box();
    assert(Math.abs(restored.x-image.x)<1 && Math.abs(restored.width-image.width)<1);
    await drag(selected,25,15);
    const changed = await box();
    assert(Math.abs(changed.x-image.x-25)<5);
    await editTextAt(tx,ty,'Edited','Revised');
    await snap('03-reopened');
    await save('revised.pdf',{text:'Revised',old:'Edited',size:20,image:changed,second});
    assert.deepEqual(errors,[]);
    console.log('Editor round trip passed.');
  } catch (error) {
    await snap('failure').catch(()=>{});
    console.error('Editor page errors:',errors);
    throw error;
  }
}

(async()=>{
  fixture();
  const browser = await chromium.launch({channel:'msedge', headless:true});
  try {
    await check(await browser.newPage({viewport:{width:1440,height:1720},acceptDownloads:true}));
  } finally {
    await browser.close();
  }
})().catch(e=>{console.error(e);process.exitCode=1});
