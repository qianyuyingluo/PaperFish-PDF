const {chromium}=require('playwright-core');
const path=require('path'),fs=require('fs');
const base=new URL('/',process.env.PAPERFISH_URL||'http://127.0.0.1:18744');
if(base.hostname!=='127.0.0.1')throw Error('Use a local PaperFish server');
const out=path.resolve(__dirname,'../.test-output/fish'),src=path.join(out,'paper.pdf');
(async()=>{
 if(!fs.existsSync(src)||!fs.existsSync(path.join(out,'forms.pdf')))throw Error('Run python tests/sample.py first');
 const b=await chromium.launch({channel:'msedge',headless:true});
 try{
 const p=await b.newPage({viewport:{width:1370,height:890}});
 p.on('pageerror',e=>console.error('Page error',e.message));p.on('console',m=>{if(['error','warning'].includes(m.type()))console.log(m.text().slice(0,130))});
 p.setDefaultTimeout(12000);
 const snap=async s=>p.screenshot({path:path.join(out,s+'.png')});
 await p.goto(base.href);
 await snap('home');
 console.log('cards',await p.locator('.card').count());
 await p.locator('[data-fav=word]').click();await p.locator('nav a[href="#favorites"]').click();console.log('favorites',await p.locator('.card').count());
 await p.setViewportSize({width:390,height:850});await p.locator('nav a[href="#home"]').click();await p.waitForSelector('a[href="#merge"]');await snap('mobile');
 await p.setViewportSize({width:1370,height:900});
 const pdf=async(id,file=src)=>{
  await p.goto(base.href+'#'+id);
  await p.locator('#pick').setInputFiles(file);
  await p.waitForSelector('#work .line,#canvas,#error:not([hidden])');
  if(await p.locator('#error').isVisible())throw Error(await p.locator('#error').textContent())
  if(id==='edit')await p.locator('.pf-busy').waitFor({state:'hidden'});
 };
 const run=async(id)=>{
  const dl=p.waitForEvent('download',{timeout:90000});
  await p.locator('#run').click();
  const item=await Promise.race([dl,p.locator('#error:not([hidden])').waitFor({timeout:90000}).then(async()=>{throw Error(await p.locator('#error').textContent())})]);
  console.log(item.suggestedFilename());await item.saveAs(path.join(out,'web-'+id+path.extname(item.suggestedFilename())));
 };
 await pdf('word');await snap('task');await p.fill('[name=pages]','1');await run('word');
 await pdf('excel');await p.fill('[name=pages]','1');await run('excel');
 await pdf('word');await p.locator('[name=bundle]').check();await p.fill('[name=pages]','1');await run('both');
 await pdf('excel');await p.locator('[name=bundle]').check();await p.fill('[name=pages]','1');await run('bothExcel');
 const html=path.join(out,'plot.html');
 fs.writeFileSync(html,'<!doctype html><meta charset=utf-8><canvas width=250 height=90></canvas><script>document.querySelector("canvas").getContext("2d").fillRect(9,10,120,48);document.body.append("JS PDF TEST")</script>');
 await pdf('html',html);await p.selectOption('[name=html_layout]','screen');await run('browser');
 await pdf('merge',[src,src]);await run('merge');
 await pdf('organize');await p.locator('[data-do=turn]').first().click();await p.locator('[data-do=right]').first().click();await run('organize');
 await pdf('edit');await p.locator('[data-tool=text]').click();await p.locator('#canvas').click({position:{x:75,y:140}});await p.fill('#editText','测试编辑');await p.locator('#editText').press('Control+Enter');await run('edit');
 await pdf('redact');await p.waitForFunction(()=>document.querySelector('#canvas')?.onpointerdown!=null);
 let box=await p.locator('canvas').boundingBox();await p.mouse.move(box.x+10,box.y+10);await p.mouse.down();await p.mouse.move(box.x+box.width*.95,box.y+box.height*.15);await p.mouse.up();await run('redact');
 await pdf('protect');await p.fill('[name=key]','test');await p.fill('[name=confirm]','test');await run('protect');
 await pdf('unlock',path.join(out,'web-protect.pdf'));await p.fill('[name=password]','test');await run('unlock');
 await p.goto(base.href+'#tex');await p.fill('textarea','\\int_0^a x^2 dx');await run('tex');
 await pdf('word');await p.fill('[name=pages]','1');await p.locator('#review').click();
 await p.waitForSelector('#proof textarea',{timeout:60000});await snap('review');
 console.log('proof rows',await p.locator('#proof textarea').count());
 await p.locator('#proof textarea').last().fill('F = ma');await run('corrected');
 await pdf('ppt');await run('ppt');
 await pdf('forms',path.join(out,'forms.pdf'));await p.locator('#work input[type=text]').fill('Changed');await run('forms');
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
