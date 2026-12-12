// Check paste, drop, replacing, autoscroll, and a picture over the form-field limit.
const path=require('node:path'), assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');
const {chromium}=require('playwright-core');
const root=path.resolve(__dirname,'..'),py=path.join(root,'.venv/Scripts/python.exe'),out=path.resolve(root,'.test-output/editor-test');
const url=new URL('/#edit',process.env.PAPERFISH_URL||'http://127.0.0.1:18744');
assert.equal(url.hostname,'127.0.0.1');
execFileSync(py,['-X','utf8',path.join(__dirname,'editor_fixture.py')]);
(async()=>{
 const b=await chromium.launch({channel:'msedge',headless:true});
 const p=await b.newPage({viewport:{width:1290,height:820}});
 const errors=[];p.on('pageerror',e=>errors.push(e.message));
 const q=s=>p.locator(s);p.setDefaultTimeout(7000);
 try{
  await p.goto(url.href);await q('#pick').setInputFiles(path.join(out,'source.pdf'));
  await q('#canvas').waitFor();await q('.pf-busy').waitFor({state:'hidden'});
  // Dispatch clipboard and file-drop events inside the test page, keeping the system clipboard untouched.
  async function insert(method){
   return p.evaluate(async method=>{
    const c=document.createElement('canvas');c.width=1120;c.height=640;
    const ctx=c.getContext('2d'),d=ctx.createImageData(c.width,c.height);
    let a=432;
    for(let i=0;i<d.data.length;i+=4){
     a=(1664525*a+1013904223)>>>0;
     d.data[i]=a&255;d.data[i+1]=(a>>>8)&255;d.data[i+2]=(a>>>16)&255;d.data[i+3]=255
    }
    ctx.putImageData(d,0,0);
    const blob=await new Promise(r=>c.toBlob(r));
    const dt=new DataTransfer();dt.items.add(new File([blob],'test.png',{type:'image/png'}));
    const target=document.querySelector('#canvas'),rect=target.getBoundingClientRect();
    target.dispatchEvent(method==='paste'?new ClipboardEvent('paste',{bubbles:true,clipboardData:dt}):
      new DragEvent('drop',{bubbles:true,clientX:rect.x+320,clientY:rect.y+280,dataTransfer:dt}));
    return blob.size
   },method)
  }
  assert(await insert('drop')>1048576);
  const sel=q('.pf-selection');await sel.waitFor();
  const [chooser]=await Promise.all([p.waitForEvent('filechooser'),q('[data-cmd=replace]').click()]);
  await chooser.setFiles(path.join(out,'insert.png'));await q('.pf-busy').waitFor({state:'hidden'});
  assert.equal(await q('.pf-layer').count(),1);
  assert(await insert('paste')>1048576);
  await q('.pf-layer').nth(1).waitFor();
  const r=await sel.boundingBox(),v=await q('.pf-viewport').boundingBox();
  await p.mouse.move(r.x+r.width/2,r.y+r.height/2);await p.mouse.down();
  await p.mouse.move(r.x+50,v.y+v.height-6,{steps:12});
  await p.waitForFunction(()=>document.querySelector('.pf-viewport').scrollTop>65);
  await p.mouse.up();
  await q('[data-cmd=fitPage]').click();
  const [download]=await Promise.all([p.waitForEvent('download'),q('#run').click()]);
  const file=path.join(out,'media.pdf');await download.saveAs(file);
  execFileSync(py,['-c',"import pymupdf as pdf,sys;d=pdf.open(sys.argv[1]); imgs=d[0].get_image_info();assert len(imgs)==3 and sorted(im['width'] for im in imgs)==[576,576,1120]",file]);
  assert.deepEqual(errors,[]);console.log('Drop, replacement, paste, autoscroll and full resolution export passed.');
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
