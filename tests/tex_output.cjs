// Run against a running local PaperFish service: node tests/tex_output.cjs
const assert = require('node:assert/strict');
const {spawnSync} = require('node:child_process');
const path = require('node:path');
const {chromium} = require('playwright-core');
const {origin,hostname} = new URL(process.env.PAPERFISH_URL || 'http://127.0.0.1:18744');
assert.equal(hostname, '127.0.0.1');

async function validate(download,extension) {
  assert(download.suggestedFilename().endsWith('.'+extension), download.suggestedFilename());
  const data=[];
  for await (const chunk of await download.createReadStream()) data.push(chunk);
  const bytes=Buffer.concat(data);
  const check=spawnSync(path.resolve(__dirname,'../.venv/Scripts/python.exe'),['-c', [
    'import sys,io,zipfile,pymupdf as pdf',
    'data=sys.stdin.buffer.read()',
    'if sys.argv[1]=="docx":',
    '    with zipfile.ZipFile(io.BytesIO(data)) as z:',
    '        assert b"<m:oMath>" in z.read("word/document.xml")',
    'else:',
    '    with pdf.open(stream=data,filetype="pdf") as d:',
    '        assert len(d)>0 and d[0].get_text().strip()',
  ].join('\n'),extension],{input:bytes,windowsHide:true});
  assert.equal(check.status,0,check.stderr?.toString());
  console.log(download.suggestedFilename(),bytes.length,'bytes');
}

(async()=>{
 const browser=await chromium.launch({channel:'msedge',headless:true});
 try {
  const p=await browser.newPage({viewport:{width:1366,height:860},acceptDownloads:true});
  p.setDefaultTimeout(12000);
  const errors=[],calls=[];
  let officeError=false;
  p.on('pageerror',err=>errors.push(err.message));
  await p.route('**/*',async route=>{
   const u=new URL(route.request().url());
   if(u.origin!==origin){errors.push('Unexpected request to '+u.origin);return route.abort()}
   if(u.pathname.startsWith('/run/'))calls.push(u.pathname);
   if(officeError&&u.pathname==='/run/docx'){
    return route.fulfill({status:400,json:{error:'Office 未能导出，请检查对应软件是否可用，文件是否受保护。'}});
   }
   return route.continue();
  });
  const open=async lang=>{
   await p.goto('about:blank');
   await p.goto(origin+'/?lang='+lang+'#tex');
   await p.waitForSelector('#tex-source');
   assert(await p.isChecked('#tex-word'));
   assert(!await p.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth+1));
  };
  const success=async(expected,exts)=>{
   calls.length=0;
   const downloads=[];
   const collect=d=>downloads.push(d);
   p.on('download',collect);
   try{
    await p.click('#run');
    await p.waitForSelector('.tex-result #save, #error:not([hidden])',{timeout:140000});
    assert(!await p.isVisible('#error'),await p.locator('#error').textContent({timeout:100}).catch(()=>''));
    assert.deepEqual(calls,expected);
    if(exts.length>1)assert(await p.isVisible('#save-pdf'));
    for(const ext of exts){
     let download=downloads.find(d=>d.suggestedFilename().endsWith('.'+ext));
     if(!download){
      const next=p.waitForEvent('download',{predicate:d=>d.suggestedFilename().endsWith('.'+ext)});
      await p.click(ext==='pdf'&&exts.length>1?'#save-pdf':'#save');
      download=await next;
     }
     await validate(download,ext)
    }
   }finally{p.off('download',collect)}
  };
  await open('en');
  await p.click('#run');
  assert.match(await p.textContent('#error'),/LaTeX/);
  await p.fill('textarea','\\sqrt{x}+\\int_0^a x^2 dx');
  await success(['/run/tex'],['docx']);
  await open('en');
  await p.click('#tex-example');
  await p.waitForFunction(()=>document.querySelector('#tex-source').value.includes('\\begin{document}'));
  await p.click('label[for=tex-pdf]');
  assert.match(await p.textContent('#tex-info'),/Microsoft Word/);
  await success(['/run/tex','/run/docx'],['pdf']);
  await p.setViewportSize({width:390,height:840});
  await open('zh');
  await p.setInputFiles('#pick',{name:'样例.tex',mimeType:'text/plain',buffer:Buffer.from('\\frac{x}{y}')});
  await p.waitForSelector('#work .filename');
  await p.check('#tex-both');
  assert.match(await p.textContent('#run'),/导出/);
  await success(['/run/tex','/run/docx'],['docx','pdf']);
  await open('en');
  officeError=true;
  await p.fill('#tex-source','\\sqrt{a}');
  await p.check('#tex-pdf');
  await p.click('#run');
  await p.waitForSelector('#error #save');
  assert.match(await p.textContent('#error'),/PDF export failed/);
  assert.equal(await p.inputValue('#tex-source'),'\\sqrt{a}');
  assert(await p.isEnabled('#run'));
  const fallback=p.waitForEvent('download');
  await p.click('#error #save');
  await validate(await fallback,'docx');
  assert.deepEqual(errors,[]);
  console.log('LaTeX outputs, sample, Chinese and English, mobile layout and Word fallback OK');
 }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
