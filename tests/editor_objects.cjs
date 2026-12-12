// Native items, clipboard actions, zoom and layout. Generated PDF only.
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const {execFileSync}=require('node:child_process');
const {chromium}=require('playwright-core');
const url=new URL('/#edit',process.env.PAPERFISH_URL||'http://127.0.0.1:18744');
assert.equal(url.hostname,'127.0.0.1');
const out=path.resolve(__dirname,'../.test-output/editor-test');
const py=path.resolve(__dirname,'../.venv/Scripts/python.exe');
execFileSync(py,['-X','utf8',path.resolve(__dirname,'editor_fixture.py')]);
async function check(browser){
 const p=await browser.newPage({viewport:{width:1360,height:865},acceptDownloads:true});
 p.setDefaultTimeout(5500);
 const errors=[];p.on('pageerror',e=>errors.push(e.message));
 const q=sel=>p.locator(sel),screen=name=>p.screenshot({path:path.join(out,name+'.png')});
 const point=async(x,y)=>{const b=await q('#canvas').boundingBox();return [b.x+x*b.width/595,b.y+y*b.height/842]};
 async function drag(x,y,u,v){
  await p.mouse.move(...await point(x,y));await p.mouse.down();
  await p.mouse.move(...await point(u,v),{steps:9});await p.mouse.up();
 }
 const cmd=c=>q('[data-cmd="'+c+'"]:visible').first().click();
 const checkNum=async(id,n)=>assert(Math.abs(Number(await q('#'+id).inputValue())-n)<1.1,id);
 try{
  await p.goto(url.href);await q('#pick').setInputFiles(path.join(out,'source.pdf'));
  await q('#canvas').waitFor();await q('.pf-busy').waitFor({state:'hidden'});
  await screen('start');
  await drag(452,69,322,200);await checkNum('objectX',255);await checkNum('objectY',163);
  await cmd('undo');await checkNum('objectX',385);await cmd('redo');
  await checkNum('objectY',163);await screen('moved');
  await p.mouse.dblclick(...await point(83,78));
  assert.equal(await q('#editText').inputValue(),'Baseline measurement');
  await q('#editText').fill('光学测量');
  await q('#editText').press('Control+b');await q('#editText').press('Control+Enter');
  await q('#fontSize').fill('19');await q('#fontSize').press('Enter');
  await cmd('underline');await cmd('italic');await screen('native-text');
  await p.keyboard.press('Control+c');await p.keyboard.press('Control+v');
  await q('#layerList .pf-layer').nth(2).waitFor();
  await p.keyboard.press('Delete');assert.equal(await q('#layerList .pf-layer').count(),2);
  await q('[data-tool=line]').click();await drag(45,295,201,295);
  await q('[data-tool=pen]').click();await drag(72,270,150,247);
  await cmd('in');
  await p.mouse.click(...await point(354,190));
  await checkNum('objectX',255);await checkNum('objectY',163);
  await q('#lockRatio').uncheck();
  await q('#objectHeight').fill('115');await q('#objectHeight').press('Enter');
  await checkNum('objectWidth',160);await checkNum('objectHeight',115);
  await cmd('fit');await cmd('top');await screen('style');
  const [dl]=await Promise.all([p.waitForEvent('download'),cmd('save')]);
  const saved=path.join(out,'native-changes.pdf');await dl.saveAs(saved);
  execFileSync(py,['-X','utf8','-c',String.raw`
import pymupdf as pdf,sys
d=pdf.open(sys.argv[1]);p=d[0];txt=p.get_text()
assert len(d)==2 and 'Baseline measurement' not in txt and '光学测量' in txt and 'Optical network study' in txt,txt
assert len(p.get_image_info())==1
r=p.get_image_info()[0]['bbox']
assert all(abs(x-y)<1.2 for x,y in zip(r,(255,163,415,278))),r
assert len(p.get_drawings())>=4
p.get_pixmap(matrix=pdf.Matrix(1.25,1.25)).save(sys.argv[2])
`,saved,path.join(out,'native-preview.png')]);
  await p.setViewportSize({width:390,height:790});
  await screen('phone');await cmd('panel');await screen('phone-props');
  const fits=await p.evaluate(()=>document.body.scrollWidth<=innerWidth);
  assert(fits);assert.deepEqual(errors,[]);console.log('Native text + picture, clipboard, zoom, history, drawing and export passed.');
 }catch(e){
  await screen('objects-fail');console.log(errors,await q('#error').textContent());throw e
 }
}
(async()=>{
 const b=await chromium.launch({channel:'msedge',headless:true});
 try{await check(b)}finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
