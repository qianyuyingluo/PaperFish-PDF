'use strict';
// All geometry lives in PDF points. Zoom and display density are view settings.
function mountPaperEditor({root,file,first,count,back,preview,exportPdf,message}){
 const {en=true, t:tr=(zh,english)=>en?english:zh}=window.PFLocale||{};
 const pt=tr('磅','pt'),brand=tr('纸鱼','PaperFish'),goBack=tr('返回工具箱','Back to tools');
 const touch=matchMedia('(pointer:coarse)').matches;
 const properties=tr('对象属性','Object properties'),duplicateLabel=tr('创建副本 (Ctrl+D)','Duplicate (Ctrl+D)'),deleteLabel=tr('删除 (Delete)','Delete (Del)');
 const $=s=>root.querySelector(s), all=s=>[...root.querySelectorAll(s)];
 const clamp=(v,a,b)=>Math.max(a,Math.min(b,v)), round=x=>Math.round(x*10)/10;
 const icon=name=>'<i data-lucide="'+name+'"></i>';
 const btn=(id,ic,name,show=false,attr='cmd',tooltip=name)=>'<button type="button" data-'+attr+'="'+id+'" aria-label="'+tooltip+'" title="'+tooltip+'">'+icon(ic)+(show?'<span>'+name+'</span>':'')+'</button>';
 const tool=(id,ic,label)=>btn(id,ic,label,true,'tool');
 const num=(id,label,min=0)=>'<label class="pf-num"><span>'+label+'</span><input type="number" min="'+min+'" step="any" id="'+id+'" aria-label="'+label+'"><small>'+pt+'</small></label>';
 const ruler='<i class="pf-divider"></i>';
 const title={image:tr('图片','Image'),text:tr('文字','Text'),line:tr('直线','Line'),pen:tr('画笔','Pen')}, glyph={image:'image',text:'type',line:'minus',pen:'pen-line'};
 const family={sans:'"Microsoft YaHei",sans-serif',serif:'SimSun,serif',mono:'Consolas,"Microsoft YaHei",monospace',kai:'KaiTi,serif'};
 const safeId=()=>crypto.randomUUID();
 const controller=new AbortController(),listen=(el,type,fn,options={})=>el.addEventListener(type,fn,{...options,signal:controller.signal});
 let alive=true,working=false,mode='select',zoom=1,selected=null,page,drag=null,editing=null,cmdClip=null,appUrl=null;
 let originalOn=true,xScale=1,raf=0,lastOp=null,revision=0;
 const pages=new Map(), photos=new Map(),measure=document.createElement('canvas').getContext('2d');
 let textFormat={size:14,color:'#192e3b',align:'left',font:'sans',bold:false,italic:false,underline:false,lineHeight:1.35};
 let lineFormat={stroke:2,color:'#187668'};
 document.body.classList.add('pf-full');
 root.innerHTML=`
 <div class="pf-desk" lang="${en?'en':'zh-CN'}" id="work">
  <div class="line pf-head">
   <a class="pf-home" href="${back==='#recent'||back==='#favorites'?back:'#home'}" aria-label="${goBack}" title="${goBack}">${icon('chevron-left')}<img src="/logo.svg" alt=""><strong>${brand} <em>PDF</em></strong></a>
   ${ruler}
   <div class="pf-filename"><b id="docName"></b><span id="fileState" aria-live="polite"></span></div>
   <div class="pf-group pf-actions">
    ${btn('open','folder-open',tr('更换文件','Open PDF'),true)}
    <button type="button" id="run" data-cmd="save" title="${tr('保存 PDF (Ctrl+S)','Save PDF (Ctrl+S)')}">${icon('download')}<span>${tr('保存 PDF','Save PDF')}</span></button>
   </div>
  </div>
  <div class="pf-bar" aria-label="${tr('编辑工具','Editing tools')}">
   <div class="pf-group">${btn('undo','undo-2',tr('撤销 (Ctrl+Z)','Undo (Ctrl+Z)'))}${btn('redo','redo-2',tr('重做 (Ctrl+Y)','Redo (Ctrl+Y)'))}</div>
   ${ruler}
   <div class="pf-group pf-tools">
    ${tool('select','mouse-pointer-2',tr('选择','Select'))}${tool('text','type',title.text)}${btn('insert','image-plus',title.image,true)}${tool('pen','pen-line',title.pen)}${tool('line','minus',title.line)}
   </div>
   ${ruler}
   <div class="pf-group">${btn('dup','copy',duplicateLabel)}${btn('delete','trash-2',deleteLabel)}</div>
   <div class="pf-group pf-end">
    <label class="pf-switch" title="${tr('允许选中能独立编辑的原文字行和图片','Select editable text and images in the original PDF')}"><input id="originals" type="checkbox" checked><i></i>${tr('可选原文','Select original content')}</label>
    ${ruler}${btn('panel','panel-right',properties)}
   </div>
  </div>
  <div class="pf-main">
   <div class="pf-viewport" tabindex="0" aria-label="${tr('文档预览','Document preview')}" data-drop-label="${tr('松开即可插入图片','Drop to insert image')}">
    <div class="pf-mat"><div id="paper">
     <canvas id="canvas" role="img" aria-label="${tr('PDF 编辑画布','PDF editing canvas')}"></canvas><div class="pf-hover" hidden></div>
     <div id="pf-guide-x" hidden></div><div id="pf-guide-y" hidden></div>
     <textarea id="editText" aria-label="${tr('输入文字','Enter text')}" placeholder="${tr('输入文字','Type here')}" spellcheck="false" wrap="soft" hidden></textarea>
     <div class="pf-selection" hidden>${['nw','n','ne','e','se','s','sw','w'].map(dir=>'<span data-grip="'+dir+'"></span>').join('')}<div class="pf-dim" hidden></div></div>
    </div></div>
   </div>
   <aside class="pf-props" aria-label="${properties}">
    <div class="pf-inspector">
     <div class="pf-propTitle"><h2 id="objectTitle"></h2><span class="pf-type" id="sourceLabel"></span>${btn('panel','x',tr('收起属性','Close properties'))}</div>
     <div class="pf-intro">
      <p>${tr('选中内容后可拖动位置，拖动控制点调整大小。','Drag a selection to move it. Drag its handles to resize it.')}</p>
      <button type="button" data-cmd="addText">${icon('type')}<span><b>${tr('插入文字','Add text')}</b><small>${tr('点击页面输入，双击可修改',touch?'Tap to type. Double-tap to edit.':'Click to type. Double-click to edit.')}</small></span>${icon('chevron-right')}</button>
      <button type="button" data-cmd="addPicture">${icon('image-plus')}<span><b>${tr('插入图片','Insert image')}</b><small>${tr('也可直接拖入或粘贴图片',touch?'Choose an image on your device.':'Drop or paste an image on the page.')}</small></span>${icon('chevron-right')}</button>
      <p id="pf-originalHint"></p>
     </div>
     <div id="textProps" hidden>
      <div class="pf-fontRow">
       <select aria-label="${tr('字体','Font')}" id="fontFamily">
        <option value="sans">${tr('微软雅黑','Microsoft YaHei')}</option><option value="serif">${tr('宋体','SimSun')}</option><option value="kai">${tr('楷体','KaiTi')}</option><option value="mono">Consolas</option>
       </select>
       <div class="pf-step">
        ${btn('smaller','minus',tr('减小字号','Decrease font size'))}
        <input id="fontSize" aria-label="${tr('字号（磅）','Font size (pt)')}" type="number" step="any" min="1" max="512">
        ${btn('larger','plus',tr('增大字号','Increase font size'))}
       </div>
      </div>
      <div class="pf-group pf-format">
       ${btn('bold','bold',tr('加粗 (Ctrl+B)','Bold (Ctrl+B)'))}${btn('italic','italic',tr('倾斜 (Ctrl+I)','Italic (Ctrl+I)'))}${btn('underline','underline',tr('下划线 (Ctrl+U)','Underline (Ctrl+U)'))}
       ${ruler}
       ${btn('left','align-left',tr('左对齐','Align left'))}${btn('center','align-center',tr('居中','Center'))}${btn('right','align-right',tr('右对齐','Align right'))}
      </div>
     </div>
     <div id="styleProps" class="pf-duo" hidden>
      <label class="pf-color"><input type="color" id="ink" aria-label="${tr('颜色','Color')}"><span></span></label>
      <select id="lineHeight" aria-label="${tr('行距','Line spacing')}">
       <option value="1">${tr('单倍行距','Single spacing')}</option><option value="1.2">${tr('1.2 倍行距','1.2 lines')}</option><option value="1.35">${tr('1.35 倍行距','1.35 lines')}</option><option value="1.5">${tr('1.5 倍行距','1.5 lines')}</option><option value="2">${tr('双倍行距','Double spacing')}</option>
      </select>
      ${num('stroke',tr('线宽','Weight'),.1)}
     </div>
     <div class="pf-inline">${btn('edit','text-cursor-input',tr('编辑文字','Edit text'),true)}${btn('replace','replace',tr('替换图片','Replace image'),true)}</div>
     <div id="geometry" hidden>
      <div class="pf-titleRow"><b>${tr('大小与位置','Size & position')}</b><label id="lockLabel"><input type="checkbox" id="lockRatio">${tr('锁定比例','Lock ratio')}</label></div>
      <div class="pf-duo">${num('objectWidth',tr('宽','Width'),.1)}${num('objectHeight',tr('高','Height'),.1)}${num('objectX','X')}${num('objectY','Y')}</div>
      <div class="pf-group pf-stack">
       ${btn('top','bring-to-front',tr('置顶','Front'),true,'cmd',tr('置顶','Bring to front'))}${btn('bottom','send-to-back',tr('置底','Back'),true,'cmd',tr('置底','Send to back'))}
       ${ruler}${btn('dup','copy',duplicateLabel)}${btn('delete','trash-2',deleteLabel)}
      </div>
     </div>
    </div>
    <section class="pf-layers"><div class="pf-titleRow"><b>${tr('本页对象','Page objects')}</b><span id="layerCount"></span></div><div id="layerList"></div></section>
    <div class="pf-keys"><span>${tr('微调','Move')} <kbd>${tr('方向键','↑ ↓ ← →')}</kbd></span><span>${tr('复制','Duplicate')} <kbd>Ctrl D</kbd></span><span>${tr('取消','Cancel')} <kbd>Esc</kbd></span></div>
   </aside>
   <div class="pf-busy" hidden role="status"></div>
  </div>
  <div class="pf-status">
   <div class="pf-group pf-pager">
    ${btn('prev','chevron-left',tr('上一页','Previous page'),false,'do')}
    <input type="number" id="pageNo" aria-label="${tr('跳转页码','Go to page')}" min="1"><span id="pageCount"></span>
    ${btn('next','chevron-right',tr('下一页','Next page'),false,'do')}
   </div>
   <span id="pfHint" role="status"></span>
   <div class="pf-group pf-zoom">
    ${btn('out','minus',tr('缩小','Zoom out'))}<button type="button" data-cmd="fit" title="${tr('适合宽度','Fit width')}" id="zoomVal">100%</button>${btn('in','plus',tr('放大','Zoom in'))}
    ${ruler}${btn('fitPage','scan',tr('整页显示','Fit page'))}
   </div>
  </div>
  <div role="alert" class="pf-error" id="error" hidden></div>
  <input id="pick" accept=".pdf" type="file" hidden><input id="sticker" type="file" accept="image/png,image/jpeg,image/webp,image/bmp" hidden>
 </div>`;
 const desk=$('.pf-desk'),surface=$('#paper'),canvas=$('#canvas'),ctx=canvas.getContext('2d'),view=$('.pf-viewport'),editor=$('#editText'),frame=$('.pf-selection');
 lucide.createIcons();
 const narrow=()=>matchMedia('(max-width:820px)').matches;
 // Keep the selection switch accessible without crowding the phone toolbar.
 const compact=matchMedia('(max-width:580px)'),originalSwitch=$('.pf-switch');
 function positionSwitch(){
  if(compact.matches)$('.pf-propTitle').after(originalSwitch);
  else $('.pf-end').prepend(originalSwitch)
 }
 positionSwitch();listen(compact,'change',positionSwitch);
 let panelOpen=!narrow();
 const isInput=el=>!!el?.closest('input,textarea,select,[contenteditable]');
 const active=()=>page?.objects.find(o=>o.id===selected)||page?.native.find(o=>o.id===selected&&!page.remove.includes(o.id));
 const dirty=()=>[...pages.values()].some(p=>p.ver!==p.saved)||!!editing&&editor.value!==editing.initial;
 function notice(err){
  if(!alive)return;
  $('#error').textContent=err?.message||String(err);
  $('#error').hidden=false;
  clearTimeout(notice.timer);notice.timer=setTimeout(()=>$('#error').hidden=true,5500)
 }
 function wait(on,label=tr('正在加载页面…','Loading page…')){
  working=on;desk.classList.toggle('pf-loading',on);$('.pf-busy').textContent=label;$('.pf-busy').hidden=!on;
  for(const s of ['.pf-bar','.pf-props','.pf-viewport','.pf-head','.pf-status'])$(s).inert=on;
 }
 function photo(data){
  if(!photos.has(data)){
   const img=new Image();img.src=data;photos.set(data,img);
   img.decode().then(schedule).catch(()=>{if(alive)notice(tr('有一张图片无法显示，请重新选择。','Could not display this image. Choose a different one.'))})
  }
  return photos.get(data)
 }
 function loadBackground(img){
  const image=new Image();
  image.src='data:image/jpeg;base64,'+img;
  return image.decode().then(()=>image)
 }
 async function makePage(data){
  const base=await loadBackground(data.img);
  const p={n:data.n,w:data.w,h:data.h,base,bg:base,native:data.native||[],objects:data.objects||[],remove:[],ver:0,saved:0,undo:[],redo:[],bgKey:'',bgToken:0};
  for(const o of p.objects)if(o.image)photo(o.image);
  return p
 }
 async function background(p){
  const key=p.remove.join('|');
  if(key===p.requested)return;
  p.requested=key;const token=++p.bgToken;
  try{
   if(key===p.bgKey)return;
   let img=p.base;
   if(key){
    const reply=await preview(file,{from:p.n,remove:p.remove.slice()});
    img=await loadBackground(reply.pages[0].img)
   }
   if(!alive||token!==p.bgToken)return;
   p.bg=img;p.bgKey=key;p.bgError=false;
   if(p===page)schedule()
  }catch(e){
   if(alive&&token===p.bgToken){p.requested=null;p.bgError=true;notice(tr('原文底图更新失败，请撤销或重新加载。','Could not refresh the original page. Undo the change or reload the PDF.'))}
  }
 }
 function switchTo(p){
  page=p;selected=null;mode='select';drag=null;editing=null;lastOp=null;
  $('#docName').textContent=file.name;$('#docName').title=file.name;
  $('#pageNo').max=count;$('#pageNo').value=p.n+1;$('#pageCount').textContent=tr('/ '+count+' 页','of '+count);
  $('[data-do=prev]').disabled=!p.n;$('[data-do=next]').disabled=p.n>=count-1;
  $('.pf-hover').hidden=true;editor.hidden=true;
  layout();view.scrollTop=0;view.scrollLeft=Math.max(0,(view.scrollWidth-view.clientWidth)/2);
  sync();view.focus({preventScroll:true})
 }
 async function changePage(n){
  if(working||!page||drag)return;
  finishText();
  n=clamp(Math.round(n),0,count-1);
  $('#pageNo').value=page.n+1;
  if(n===page.n)return;
  try{
   wait(true);
   if(!pages.has(n)){
    const data=(await preview(file,{from:n})).pages[0];
    const p=await makePage(data);if(!alive)return;pages.set(n,p)
   }
   switchTo(pages.get(n))
  }catch(e){notice(e)}finally{wait(false)}
 }


 // A revision is a list of object references. Mutations always replace the changed
 // object, so large image data and stroke arrays are shared between history entries.
 const snapshot=()=>({objects:page.objects,remove:page.remove,ver:page.ver,selected});
 function restore(state){
  Object.assign(page,{objects:state.objects,remove:state.remove,ver:state.ver});
  selected=state.selected;lastOp=null;mode='select';background(page);sync();
 }
 function commit(before,merge=''){
  const now=Date.now();
  if(!merge||!lastOp||lastOp.key!==merge||now-lastOp.time>550||page.ver===page.saved){
   page.undo.push(before);
   if(page.undo.length>70)page.undo.shift()
  }
  lastOp={key:merge,time:now};page.redo=[];page.ver=++revision;
  sync()
 }
 function historyStep(redo=false){
  finishText();
  const [a,b]=redo?[page.redo,page.undo]:[page.undo,page.redo];
  if(a.length){b.push(snapshot());restore(a.pop())}
 }
 function promote(obj){
  if(!obj.native)return obj;
  const copy={...obj,id:safeId()};
  if(copy.type==='text')copy.widths=[copy.w];
  delete copy.native;
  page.remove=page.remove.concat(obj.id);
  page.objects=page.objects.concat(copy);selected=copy.id;
  if(copy.image)photo(copy.image);
  background(page);
  return copy
 }
 function replace(o){page.objects=page.objects.map(old=>old.id===o.id?o:old)}
 function ensureBounds(o){
  const x=clamp(o.x,0,Math.max(0,page.w-o.w)),y=clamp(o.y,0,Math.max(0,page.h-o.h));
  return x===o.x&&y===o.y?o:transform(o,{x,y})
 }
 function transform(o,change){
  const n={...o,...change};
  if(o.points)n.points=o.points.map(([x,y])=>[n.x+(x-o.x)*n.w/o.w,n.y+(y-o.y)*n.h/o.h]);
  return n
 }
 const fontFor=o=>(o.italic?'italic ':'')+(o.bold?'bold ':'')+o.size+'px '+(family[o.font]||family.sans);
 function typeset(o){
  const size=clamp(o.size,1,Math.min(page.h/o.lineHeight,page.w,512));
  o={...o,size,w:clamp(o.w,Math.min(page.w,Math.max(size,14)),page.w)};
  measure.font=fontFor(o);
  const width=s=>measure.measureText(s).width;
  const lines=[];
  // Use a single measured line layout for the preview and the exported PDF.
  for(const para of o.text.replace(/\r/g,'').split('\n')){
   if(!para||width(para)<=o.w+.1){lines.push(para);continue}
   let line='';
   for(const piece of para.match(/[a-zA-Z0-9_]+|./gu)||[]){
    if(line&&width(line+piece)>o.w+.1){lines.push(line);line=''}
    if(width(piece)<=o.w+.1)line+=piece;
    else for(const ch of piece){
     if(line&&width(line+ch)>o.w+.1){lines.push(line);line=''}
     line+=ch
    }
   }
   lines.push(line)
  }
  const h=lines.length*size*o.lineHeight;
  return ensureBounds({...o,lines,widths:lines.map(width),baseline:size*(.88+(o.lineHeight-1)/2),h})
 }
 function mutate(factory,key=''){
  if(!active())return;
  const before=snapshot(),o=promote(active()),n=ensureBounds(factory(o));
  if(n.h>page.h+.01||n.w>page.w+.01){
   restore(before);message(tr('内容超出页面，请调小字号或尺寸','This object exceeds the page. Reduce its size or font size.'));return
  }
  replace(n);commit(before,key?key+n.id:'')
 }
 function removeCurrent(){
  const o=active();if(!o)return;
  const before=snapshot();
  if(o.native){page.remove=page.remove.concat(o.id);background(page)}
  else page.objects=page.objects.filter(v=>v.id!==o.id);
  selected=null;commit(before)
 }
 function addObject(o){
  const before=snapshot();
  page.objects=page.objects.concat(ensureBounds(o));selected=o.id;mode='select';commit(before)
 }
 function duplicate(o){
  if(!o)return;
  let n={...o,id:safeId()};delete n.native;
  const k=Math.min(1,page.w/n.w,page.h/n.h);
  n=transform(n,{x:n.x+14,y:n.y+14,w:n.w*k,h:n.h*k});
  if(n.type==='text'&&k<1)n=typeset({...n,size:n.size*k});
  if(n.image)photo(n.image);
  addObject(n);reveal(n)
 }
 function select(id){
  selected=id;mode='select';lastOp=null;sync()
 }
 function chooseTool(t){
  finishText();selected=null;mode=t;sync();
  if(narrow())showPanel(false);
  view.focus({preventScroll:true})
 }
 function layout(){
  if(!page)return;
  const padding=narrow()?24:56;
  const fit=Math.max(80,Math.min(view.clientWidth-padding,1000))/page.w;
  xScale=fit*zoom;
  const w=page.w*xScale,h=page.h*xScale;
  const density=Math.min(Math.max(window.devicePixelRatio,1.55),4600/Math.max(w,h),Math.sqrt(12500000/(w*h)));
  surface.style.width=w+'px';surface.style.height=h+'px';
  canvas.width=Math.max(1,Math.round(w*density));canvas.height=Math.max(1,Math.round(h*density));
  $('#zoomVal').textContent=Math.round(zoom*100)+'%';
  $('.pf-hover').hidden=true;paint()
 }
 function setZoom(value){
  if(!page||drag)return;
  const v=view.getBoundingClientRect(),r=canvas.getBoundingClientRect();
  const x=(v.left+v.width/2-r.left)/r.width,y=(v.top+v.height/2-r.top)/r.height;
  zoom=clamp(value,.25,3.5);layout();
  const nr=canvas.getBoundingClientRect();
  view.scrollLeft+=nr.left+nr.width*x-v.left-v.width/2;
  view.scrollTop+=nr.top+nr.height*y-v.top-v.height/2
 }
 function reveal(o){
  const v=view.getBoundingClientRect(),c=canvas.getBoundingClientRect();
  const x=c.left+(o.x+o.w/2)*xScale,y=c.top+(o.y+o.h/2)*xScale;
  if(x<v.left+15||x>v.right-15)view.scrollLeft+=x-v.left-v.width/2;
  if(y<v.top+15||y>v.bottom-15)view.scrollTop+=y-v.top-v.height/2
 }
 function showPanel(open){
  panelOpen=open;desk.classList.toggle('pf-open',open);
  $('.pf-bar [data-cmd=panel]').setAttribute('aria-pressed',String(open));
  layout()
 }
 function point(e){
  const r=canvas.getBoundingClientRect();
  return {x:clamp((e.clientX-r.left)/r.width*page.w,0,page.w),y:clamp((e.clientY-r.top)/r.height*page.h,0,page.h)}
 }
 function draw(o){
  if(o.type==='image'){
   const img=photo(o.image);
   if(img.complete&&img.naturalWidth)ctx.drawImage(img,o.x,o.y,o.w,o.h);
   return
  }
  ctx.save();ctx.fillStyle=ctx.strokeStyle=o.color;
  if(o.type==='text'){
   ctx.font=fontFor(o);ctx.textBaseline='alphabetic';ctx.textAlign='left';
   const lines=o.lines||o.text.split('\n');
   lines.forEach((s,i)=>{
    const w=o.widths?.[i]??ctx.measureText(s).width;
    const x=o.x+(o.align==='center'?(o.w-w)/2:o.align==='right'?o.w-w:0);
    const y=o.y+o.baseline+i*o.size*o.lineHeight;
    if(s&&w>0)ctx.fillText(s,x,y,w);
    if(o.underline)ctx.fillRect(x,y+o.size*.095,w,o.size*.054);
   })
  }else{
   ctx.lineWidth=o.stroke;ctx.lineCap='round';ctx.lineJoin='round';
   ctx.beginPath();ctx.moveTo(...o.points[0]);for(let i=1;i<o.points.length;i++)ctx.lineTo(...o.points[i]);ctx.stroke();
  }
  ctx.restore()
 }
 function position(el,o){
  Object.assign(el.style,{left:o.x*xScale+'px',top:o.y*xScale+'px',width:o.w*xScale+'px',height:o.h*xScale+'px'})
 }
 function showFrame(o){
  frame.hidden=!o;
  if(!o)return;
  position(frame,o);frame.classList.toggle('pf-small',Math.min(o.w,o.h)*xScale<35);
  frame.classList.toggle('pf-typing',!!editing);
  frame.dataset.kind=o.type;
  const dims=$('.pf-dim');
  dims.hidden=!drag||drag.kind!=='resize';
  if(!dims.hidden)dims.textContent=round(o.w)+' × '+round(o.h)+' '+pt;
  if(editing){
   position(editor,o);
   Object.assign(editor.style,{fontFamily:family[o.font],fontSize:o.size*xScale+'px',fontWeight:o.bold?'700':'400',fontStyle:o.italic?'italic':'normal',lineHeight:(o.lineHeight*o.size*xScale)+'px',color:o.color,textAlign:o.align,textDecoration:o.underline?'underline':'none'})
  }
 }
 function schedule(){
  if(alive&&!raf)raf=requestAnimationFrame(()=>{raf=0;paint()})
 }
 function paint(){
  if(!page||!alive)return;
  ctx.setTransform(canvas.width/page.w,0,0,canvas.height/page.h,0,0);
  ctx.drawImage(page.bg,0,0,page.w,page.h);
  if(page.bgKey!==page.remove.join('|')){
   // Hide the old location for the brief time needed to render the clean page.
   ctx.fillStyle='white';
   const removed=new Set(page.bgKey.split('|'));
   for(const o of page.native)if(page.remove.includes(o.id)&&!removed.has(o.id))ctx.fillRect(o.x,o.y,o.w,o.h)
  }
  for(const o of page.objects)if(o.id!==editing?.id)draw(o);
  if(drag?.kind==='draw')draw(drag.stroke);
  const o=active();showFrame(o);
  if(drag&&o)dimensions(o)
 }
 function hit(p){
  const m=4/xScale;
  function includes(o){
   const pad=o.native?0:m;
   if(p.x<o.x-pad||p.y<o.y-pad||p.x>o.x+o.w+pad||p.y>o.y+o.h+pad)return false;
   if(!o.points||o.id===selected)return true;
   return o.points.some(([x,y],i,arr)=>{
    if(i===0)return false;
    const [a,b]=arr[i-1],dx=x-a,dy=y-b,t=clamp(((p.x-a)*dx+(p.y-b)*dy)/(dx*dx+dy*dy||1),0,1);
    return Math.hypot(p.x-a-t*dx,p.y-b-t*dy)<m+o.stroke/2
   })
  }
  return page.objects.findLast(includes)||(originalOn&&page.native.findLast(o=>!page.remove.includes(o.id)&&includes(o)))||null
 }


 function dimensions(o){
  for(const [k,v] of Object.entries({Width:o.w,Height:o.h,X:o.x,Y:o.y})){
   const el=$('#object'+k);if(document.activeElement!==el)el.value=round(v)
  }
 }
 function stateLabel(){
  const changed=dirty();
  $('#fileState').textContent=changed?tr('有未保存的修改','Unsaved changes'):appUrl?tr('已下载副本','Copy downloaded'):tr('本地编辑','Editing locally');
  $('#fileState').classList.toggle('pf-modified',changed)
 }
 function sync(){
  if(!page||!alive)return;
  const o=active(),type=o?.type||mode,isText=type==='text',isImg=type==='image',isLine=type==='pen'||type==='line';
  const model=o||(isText?textFormat:lineFormat);
  stateLabel();
  showFrame(o);surface.classList.toggle('pf-touch-active',!!o||mode!=='select');
  $('.pf-hover').hidden=true;
  canvas.style.cursor=mode==='select'?'default':isText?'text':'crosshair';
  all('[data-tool]').forEach(b=>b.setAttribute('aria-pressed',String(mode===b.dataset.tool)));
  $('[data-cmd=undo]').disabled=!page.undo.length&&!editing;
  $('[data-cmd=redo]').disabled=!page.redo.length;
  all('[data-cmd=delete],[data-cmd=dup]').forEach(b=>b.disabled=!o);
  $('#objectTitle').textContent=o?title[type]+tr('属性',' properties'):mode==='select'?tr('编辑属性','Properties'):title[type]+tr('设置',' settings');
  $('#sourceLabel').textContent=o?(o.native?tr('原文','Original'):tr('可编辑','Editable')):'';
  $('#sourceLabel').hidden=!o;
  $('.pf-intro').hidden=!!o||mode!=='select';
  $('#pf-originalHint').textContent=!page.native.length?
   tr('本页没有可单独选中的原文，可添加新的文字或图片。','No selectable content on this page. You can still add text and images.'):
   originalOn?tr('悬停查看可选范围。原文按行编辑，字体会就近匹配。扫描页无法直接改字。',(touch?'Tap to select an item. ':'Hover to see editable areas. ')+'Edit one line at a time with the closest available font. Scanned text stays in the image.'):
   tr('已关闭原文选择，现在只会选中上层对象。','Original content is locked. You can select objects you added or changed.');
  $('#textProps').hidden=!isText;$('#styleProps').hidden=!isText&&!isLine;
  $('#lineHeight').hidden=!isText;$('#stroke').parentElement.hidden=!isLine;
  $('[data-cmd=replace]').hidden=!isImg;
  $('[data-cmd=edit]').hidden=!isText||!o||!!editing;
  $('#geometry').hidden=!o;
  if(o){
   dimensions(o);$('#lockLabel').hidden=!isImg;
   $('#lockRatio').checked=model.locked!==false;
   $('#objectHeight').disabled=isText;
   $('[data-cmd=top]').disabled=!o.native&&o===page.objects.at(-1);
   $('[data-cmd=bottom]').disabled=o.native||o===page.objects[0]
  }
  if(isText||isLine){
   $('#ink').value=model.color;$('.pf-color span').textContent=model.color.toUpperCase();
   if(isText){
    $('#fontFamily').value=model.font;
    $('#fontSize').value=round(model.size);
    $('#lineHeight').value=String(model.lineHeight);
    for(const c of ['bold','italic','underline','left','center','right']){
     $('[data-cmd='+c+']').setAttribute('aria-pressed',String(!!model[c]||model.align===c))
    }
   }else $('#stroke').value=round(model.stroke)
  }
  $('#pfHint').textContent=editing?tr('Ctrl + Enter 完成输入　·　Esc 取消','Ctrl+Enter to finish · Esc to cancel'):
   o?isText?tr('双击修改文字　·　拖动边缘调整文本框','Double-click to edit · Drag an edge to resize the text box'):
   tr('按住 Ctrl 拖动复制　·　Alt 暂停吸附　·　Delete 删除','Ctrl+drag to duplicate · Hold Alt to ignore guides · Delete to remove'):
   ({text:tr('在页面上点击输入文字，或拖出文本框','Click to type or drag to draw a text box'),
     pen:tr('按住并拖动绘制，完成后自动选中','Drag to draw. Release to select the stroke.'),
     line:tr('拖动绘制直线，按住 Shift 限制角度','Drag to draw a line · Hold Shift to constrain the angle'),
     select:tr('拖入或粘贴图片　·　双击文字进行编辑','Drop or paste an image · Double-click text to edit')})[mode];
  const list=$('#layerList');
  $('#layerCount').textContent=page.objects.length;
  list.replaceChildren();
  if(!page.objects.length){
   const hint=document.createElement('p');hint.textContent=tr('新增和修改的对象会显示在这里','Objects you add or change appear here.');list.append(hint)
  }
  for(const obj of page.objects.slice().reverse()){
   const row=document.createElement('button');
   row.type='button';row.dataset.layer=obj.id;row.className='pf-layer';row.setAttribute('aria-pressed',String(obj.id===selected));
   if(obj.image){const img=new Image();img.src=obj.image;img.alt='';row.append(img)}
   else row.innerHTML=icon(glyph[obj.type]);
   const t=document.createElement('span');t.textContent=obj.text?.slice(0,80)||title[obj.type];row.append(t);list.append(row)
  }
  if(page.objects.length)lucide.createIcons();
  schedule()
 }
 function startText(o,pos,w){
  const before=snapshot(),creating=!o;lastTap=null;
  if(o) o=promote(o);
  else{
   const width=Math.min(page.w,Math.max(32,w||Math.min(220,page.w*.37)));
   o=typeset({...textFormat,id:safeId(),type:'text',x:pos.x,y:pos.y,w:width,text:''});
   page.objects=page.objects.concat(o)
  }
  selected=o.id;mode='select';
  editing={id:o.id,before,creating,initial:o.text,modified:false};
  editor.value=o.text;editor.hidden=false;
  if(narrow())showPanel(false);
  sync();paint();editor.focus({preventScroll:true});
  editor.setSelectionRange(o.text.length,o.text.length);
 }
 function finishText(cancel=false){
  if(!editing)return;
  const session=editing,o=active();
  editing=null;editor.hidden=true;
  if(cancel||!o||(!session.creating&&!session.modified&&o.text===session.initial)||(session.creating&&!o.text.trim())){
   restore(session.before);return
  }
  if(!o.text.trim()){
   page.objects=page.objects.filter(t=>t.id!==o.id);selected=null
  }
  commit(session.before)
 }
 listen(editor,'input',()=>{
  if(!editing||!active())return;
  const o=active(),n=typeset({...o,text:editor.value});
  if(n.h>page.h+.01){
   if(!editor.matches(':focus'))return;
   editor.value=o.text;message(tr('文字超出本页，请分成多个文本框或减小字号','Text exceeds the page. Split it into shorter text boxes or use a smaller font.'));return
  }
  replace(n);stateLabel();paint()
 });
 function format(change,merge=''){
  const isText=(active()?.type||mode)==='text';
  if(isText)textFormat={...textFormat,...change};else lineFormat={...lineFormat,...change};
  const fn=o=>{
   if(!isText)return {...o,...change};
   const n={...o,...change};
   if(o.lines?.length===1&&o.text&&('font' in change||'size' in change||'bold' in change)){
    measure.font=fontFor(n);
    n.w=Math.max(n.w,Math.min(page.w-n.x,measure.measureText(n.text).width+1))
   }
   return typeset(n)
  };
  if(editing){
   const n=fn(active());
   if(n.h>page.h){message(tr('文字超出页面，请减小字号','Text exceeds the page. Use a smaller font.'));sync();return}
   editing.modified=true;replace(n);sync();paint()
  }else if(active())mutate(fn,merge);
  else sync()
 }
 function resize(o,dir,dx,dy,unlock=false){
  const west=dir.includes('w'),north=dir.includes('n'),horizontal=west||dir.includes('e'),vertical=north||dir.includes('s');
  const maxW=west?o.x+o.w:page.w-o.x,maxH=north?o.y+o.h:page.h-o.y;
  let w=horizontal?clamp(o.w+(west?-dx:dx),4,maxW):o.w;
  let h=vertical?clamp(o.h+(north?-dy:dy),4,maxH):o.h;
  if(o.type==='image'&&(o.locked!==false)!==unlock){
   const factor=horizontal&&vertical?(w*o.w+h*o.h)/(o.w**2+o.h**2):horizontal?w/o.w:h/o.h;
   const k=Math.min(maxW/o.w,maxH/o.h,Math.max(factor,4/Math.min(o.w,o.h)));
   w=o.w*k;h=o.h*k
  }
  if(o.type==='text'){
   const n=typeset({...o,w,size:vertical?clamp(o.size*h/o.h,1,512):o.size});
   if(n.h>page.h||n.w>maxW+.1)return o;
   return ensureBounds({...n,x:west?o.x+o.w-n.w:o.x,y:north?o.y+o.h-n.h:o.y})
  }
  return ensureBounds(transform(o,{w,h,x:west?o.x+o.w-w:o.x,y:north?o.y+o.h-h:o.y}))
 }
 function guide(axis,pos){
  const el=$('#pf-guide-'+axis);el.hidden=pos==null;
  if(pos!=null)el.style[axis==='x'?'left':'top']=pos*xScale+'px'
 }
 function snap(o,axis,value,disabled){
  const edge=axis==='x'?'w':'h',span=o[edge],targets=[page[edge]/2];
  for(const item of page.objects)if(o.id!==item.id)targets.push(item[axis],item[axis]+item[edge],item[axis]+item[edge]/2);
  let best=4/xScale,delta=0,line=null;
  if(!disabled)for(const target of targets)for(const offset of [0,span/2,span]){
   const d=target-value-offset;
   if(Math.abs(d)<best){delta=d;line=target;best=Math.abs(d)}
  }
  guide(axis,line);return value+delta
 }
 function down(e){
  if(!page||working||drag||e.button!==0||!e.isPrimary||e.target===editor)return;
  const grip=e.target.dataset.grip;
  if(e.target!==canvas&&!grip)return;
  e.preventDefault();finishText();
  const p=point(e),o=grip?active():hit(p);
  if(!grip&&e.pointerType==='mouse'&&e.ctrlKey&&o&&mode==='select'){
   const before=snapshot();
   const copy={...o,id:safeId()};delete copy.native;
   if(copy.image)photo(copy.image);
   page.objects=page.objects.concat(copy);selected=copy.id;
   drag={start:p,pointer:e.pointerId,kind:'move',moved:true,before,original:copy};
   surface.setPointerCapture(e.pointerId);view.focus({preventScroll:true});sync();return
  }
  view.focus({preventScroll:true});$('.pf-hover').hidden=true;
  surface.setPointerCapture(e.pointerId);
  const d={start:p,pointer:e.pointerId,kind:'move',moved:false};
  if(!grip&&mode==='text'){
   drag={...d,kind:'text'};return
  }
  if(!grip&&['line','pen'].includes(mode)){
   const stroke={id:safeId(),type:mode,...lineFormat,points:[[p.x,p.y]]};
   drag={...d,kind:'draw',stroke};return
  }
  if(!o){select(null);if(narrow())showPanel(false);return}
  if(selected!==o.id)select(o.id);
  drag={...d,kind:grip?'resize':'move',before:snapshot(),original:o,dir:grip};
  canvas.style.cursor=grip?'default':'grabbing'
 }
 function pointerMove(e){
  if(working||!page)return;
  const p=point(e);
  if(!drag){
   if(mode!=='select'||editing||e.target!==canvas){$('.pf-hover').hidden=true;return}
   const target=hit(p);
   canvas.style.cursor=target?'move':'default';
   const hover=$('.pf-hover');hover.hidden=!target||target.id===selected;
   if(!hover.hidden)position(hover,target);
   return
  }
  if(drag.pointer!==e.pointerId)return;
  const dx=p.x-drag.start.x,dy=p.y-drag.start.y;
  if(!drag.moved&&Math.hypot(dx,dy)*xScale<2)return;
  if(!drag.moved&&drag.original)drag.original=promote(drag.original);
  drag.moved=true;
  if(drag.kind==='text'){
   const box={x:Math.min(p.x,drag.start.x),y:Math.min(p.y,drag.start.y),w:Math.abs(dx),h:Math.max(textFormat.size*textFormat.lineHeight,Math.abs(dy))};
   $('.pf-hover').hidden=false;position($('.pf-hover'),box);return
  }
  if(drag.kind==='draw'){
   const {stroke}=drag;
   if(stroke.type==='line'){
    if(e.shiftKey){
     const angle=Math.round(Math.atan2(dy,dx)/(Math.PI/4))*Math.PI/4;
     p.x=clamp(drag.start.x+Math.cos(angle)*Math.hypot(dx,dy),0,page.w);
     p.y=clamp(drag.start.y+Math.sin(angle)*Math.hypot(dx,dy),0,page.h)
    }
    stroke.points[1]=[p.x,p.y]
   }else stroke.points.push([p.x,p.y])
  }else{
   const o=drag.original;
   const n=drag.kind==='resize'?resize(o,drag.dir,dx,dy,e.shiftKey):
    ensureBounds(transform(o,{x:snap(o,'x',o.x+dx,e.altKey),y:snap(o,'y',o.y+dy,e.altKey)}));
   replace(n)
  }
  schedule()
 }
 function release(e,cancel=false){
  if(!drag||e&&drag.pointer!==e.pointerId)return;
  if(e&&!cancel)pointerMove(e);
  const d=drag;drag=null;lastMove=null;
  if(edgeTimer)cancelAnimationFrame(edgeTimer);edgeTimer=0;
  if(surface.hasPointerCapture(d.pointer))surface.releasePointerCapture(d.pointer);
  guide('x');guide('y');$('.pf-hover').hidden=true;
  if(cancel){if(d.before)restore(d.before);else sync();return}
  if(d.kind==='text'){
   const p=point(e);
   if(d.moved&&Math.abs(p.x-d.start.x)>15)startText(null,{x:Math.min(d.start.x,p.x),y:Math.min(d.start.y,p.y)},Math.abs(p.x-d.start.x));
   else startText(null,d.start);
   return
  }
  if(d.kind==='draw'){
   if(!d.moved)return;
   const a=d.stroke,pts=a.points;
   let left=page.w,right=0,top=page.h,bottom=0;
   for(const [x,y]of pts){left=Math.min(left,x);right=Math.max(right,x);top=Math.min(top,y);bottom=Math.max(bottom,y)}
   addObject({...a,x:left,y:top,w:Math.max(.25,right-left),h:Math.max(.25,bottom-top)});
   return
  }
  if(d.moved){lastTap=null;commit(d.before);}
  else if(!d.dir&&d.original?.type==='text'&&(e.detail>=2||lastTap?.id===selected&&performance.now()-lastTap.when<450&&Math.hypot(e.clientX-lastTap.x,e.clientY-lastTap.y)<6)){
   lastTap=null;startText(active());editor.select();return
  }else sync();
  lastTap=!d.moved?{id:selected,when:performance.now(),x:e.clientX,y:e.clientY}:null
 }
 let lastTap=null,edgeTimer=0,lastMove=null;
 // Scroll the document, not the entire window, while dragging beyond the visible sheet.
 function trackEdge(e){
  if(!drag||!drag.moved||!['move','resize'].includes(drag.kind))return;
  lastMove=e;
  if(!edgeTimer)edgeTimer=requestAnimationFrame(scrollAtEdge)
 }
 function scrollAtEdge(){
  edgeTimer=0;
  if(!alive||!drag||!lastMove||lastMove.pointerId!==drag.pointer)return;
  const b=view.getBoundingClientRect();
  const speed=(v,a,b)=>v<a+28?-clamp((a+28-v)*.45,0,19):v>b-28?clamp((v-b+28)*.45,0,19):0;
  const x=view.scrollLeft,y=view.scrollTop;
  view.scrollLeft+=speed(lastMove.clientX,b.left,b.right);
  view.scrollTop+=speed(lastMove.clientY,b.top,b.bottom);
  if(view.scrollLeft!==x||view.scrollTop!==y){
   pointerMove(lastMove);edgeTimer=requestAnimationFrame(scrollAtEdge)
  }
 }
 listen(surface,'pointerdown',down);listen(surface,'pointermove',e=>{pointerMove(e);trackEdge(e)});
 listen(surface,'pointerleave',()=>{$('.pf-hover').hidden=true});
 listen(surface,'pointerup',e=>release(e));listen(surface,'pointercancel',e=>release(e,true));
 listen(surface,'lostpointercapture',e=>{if(drag)release(e,true)});


 function visibleCenter(){
  const r=canvas.getBoundingClientRect(),v=view.getBoundingClientRect();
  return point({clientX:(Math.max(v.left,r.left)+Math.min(v.right,r.right))/2,clientY:(Math.max(v.top,r.top)+Math.min(v.bottom,r.bottom))/2})
 }
 async function insertImage(f,pos,replaceId){
  if(!f||working||!page)return;
  finishText();wait(true,tr('正在读取图片…','Loading image…'));
  try{
   if(!/^image\/(png|jpeg|webp|bmp)$/i.test(f.type)&&!/\.(png|jpe?g|webp|bmp)$/i.test(f.name))throw Error(tr('请使用 PNG、JPG、BMP 或 WebP 图片。','Choose a PNG, JPG, BMP or WebP image.'));
   let image=await new Promise((ok,no)=>{const fr=new FileReader();fr.onload=()=>ok(fr.result);fr.onerror=()=>no(Error(tr('无法读取图片。','Could not read the image.')));fr.readAsDataURL(f)});
   let img=photo(image);await img.decode();if(!alive)return;
   const w=img.naturalWidth,h=img.naturalHeight;
   if(!(w&&h)||w*h>48000000)throw Error(tr('请选择不超过 4800 万像素的图片。','Choose an image up to 48 megapixels.'));
   if(f.type!=='image/png'&&f.type!=='image/jpeg'||f.type==='image/jpeg'&&await hasOrientation(f)){
    const layer=document.createElement('canvas');layer.width=w;layer.height=h;layer.getContext('2d').drawImage(img,0,0);image=layer.toDataURL('image/png');await photo(image).decode()
   }
   if(replaceId&&active()?.id===replaceId){
    mutate(o=>{
     const width=Math.min(o.w,page.h*w/h);
     return {...o,image,w:width,h:width*h/w,locked:true}
    })
   }else{
    const c=pos||visibleCenter();
    const k=Math.min(.75,page.w*.4/w,page.h*.35/h,view.clientHeight*.64/(h*xScale));
    const width=w*k,height=h*k;
    addObject({id:safeId(),type:'image',image,locked:true,x:c.x-width/2,y:c.y-height/2,w:width,h:height})
   }
   if(narrow())showPanel(false)
  }catch(e){notice(e)}finally{wait(false);view.focus({preventScroll:true})}
 }
 async function hasOrientation(f){
  // Browsers respect camera EXIF orientation. Match that orientation on export.
  const data=new Uint8Array(await f.slice(0,65536).arrayBuffer());
  return data.some((v,i)=>v===69&&data[i+1]===120&&data[i+2]===105&&data[i+3]===102)
 }
 async function save(){
  if(!page||working||drag)return;
  finishText();$('#error').hidden=true;
  const changed=[...pages.values()].filter(p=>p.ver!==0).map(p=>({page:p.n,objects:p.objects,remove:p.remove}));
  wait(true,tr('正在生成可重新编辑的 PDF…','Preparing an editable PDF…'));
  try{
   const blob=changed.length?await exportPdf(file,{version:1,pages:changed}):file;
   if(!alive)return;
   if(appUrl)URL.revokeObjectURL(appUrl);
   appUrl=URL.createObjectURL(blob);
   const a=document.createElement('a');a.href=appUrl;a.download=file.name.replace(/(?:_已编辑|_edited)?\.pdf$/i,'')+tr('_已编辑.pdf','_edited.pdf');
   document.body.append(a);a.click();a.remove();
   for(const p of pages.values())p.saved=p.ver;
   stateLabel();message(tr('已生成 PDF 副本，可继续编辑','PDF copy downloaded. You can keep editing.'))
  }catch(e){notice(e)}finally{wait(false)}
 }
 let replaceId=null;
 function command(c){
  if(!page||working||drag)return;
  const o=active();
  if(['bold','italic','underline'].includes(c)){
   format({[c]:!(o||textFormat)[c]});
   if(editing)editor.focus({preventScroll:true});return
  }
  if(['left','center','right'].includes(c)){format({align:c});return}
  if(['smaller','larger'].includes(c)){format({size:clamp((o||textFormat).size+(c==='larger'?1:-1),1,512)},'fontSize');return}
  if(c==='panel'){showPanel(!panelOpen);return}
  if(c==='in'||c==='out'){setZoom(zoom+(c==='in'?.1:-.1));return}
  if(c==='fit'){setZoom(1);return}
  if(c==='fitPage'){setZoom(Math.min(1,(view.clientHeight-48)*zoom/(page.h*xScale)));return}
  finishText();
  switch(c){
   case 'save':save();break;
   case 'open':$('#pick').click();break;
   case 'addText':chooseTool('text');break;
   case 'addPicture':case 'insert':case 'replace':
    replaceId=c==='replace'?active()?.id:null;
    $('#sticker').click();break;
   case 'edit':if(active()?.type==='text')startText(active());break;
   case 'delete':removeCurrent();break;
   case 'dup':duplicate(active());break;
   case 'undo':historyStep();break;
   case 'redo':historyStep(true);break;
   case 'top':case 'bottom':{
    if(!active())return;
    const before=snapshot(),item=promote(active());
    const others=page.objects.filter(o=>o.id!==item.id);
    page.objects=c==='top'?[...others,item]:[item,...others];commit(before);break
   }
  }
 }
 listen(desk,'click',e=>{
  const target=e.target.closest('button');
  if(working||!target||target.disabled||!page)return;
  const data=target.dataset;
  if(data.cmd)command(data.cmd);
  else if(data.tool)chooseTool(data.tool);
  else if(data.do)changePage(page.n+(data.do==='prev'?-1:1));
  else if(data.layer){
   finishText();select(data.layer);if(active())reveal(active());
   if(narrow())showPanel(false);view.focus({preventScroll:true})
  }
 });
 listen(view,'pointerdown',e=>{
  if(e.target===view||e.target.classList.contains('pf-mat')){
   finishText();select(null);if(narrow())showPanel(false)
  }
 });
 listen($('#originals'),'change',e=>{
  finishText();originalOn=e.target.checked;
  if(!originalOn&&active()?.native)selected=null;sync()
 });
 listen($('#sticker'),'change',e=>{
  const f=e.target.files[0];e.target.value='';
  insertImage(f,null,replaceId);replaceId=null
 });
 async function changeFile(f){
  if(!f||working)return;
  if(!/\.pdf$/i.test(f.name)){notice(tr('请打开 PDF 文档。','Choose a PDF file.'));return}
  finishText();
  if(dirty()&&!confirm(tr('还有修改没有下载。要打开其他文件吗？','You have unsaved changes. Discard them and open another PDF?')))return;
  wait(true);
  try{
   const info=await preview(f,{from:0}),p=await makePage(info.pages[0]);if(!alive)return;
   if(appUrl)URL.revokeObjectURL(appUrl);
   appUrl=null;file=f;count=info.count;pages.clear();photos.clear();cmdClip=null;pages.set(0,p);zoom=1;switchTo(p)
  }catch(e){notice(e)}finally{wait(false)}
 }
 listen($('#pick'),'change',e=>{const f=e.target.files[0];e.target.value='';changeFile(f)});
 listen(desk,'dragover',e=>{
  if(!e.dataTransfer.types.includes('Files'))return;e.preventDefault();view.classList.add('pf-drag')
 });
 listen(desk,'dragleave',e=>{if(!desk.contains(e.relatedTarget))view.classList.remove('pf-drag')});
 listen(desk,'drop',e=>{
  e.preventDefault();view.classList.remove('pf-drag');
  if(!page||working)return;
  const f=e.dataTransfer.files[0];if(!f)return;
  if(/\.pdf$/i.test(f.name))changeFile(f);
  else insertImage(f,surface.contains(e.target)?point(e):null)
 });
 listen($('#fontFamily'),'change',e=>format({font:e.target.value}));
 listen($('#lineHeight'),'change',e=>format({lineHeight:+e.target.value}));
 listen($('#ink'),'input',e=>format({color:e.target.value},'ink'));
 listen($('#lockRatio'),'change',e=>mutate(o=>({...o,locked:e.target.checked})));
 function applyNumber(el){
  const v=el.valueAsNumber;
  if(!page||working)return;
  if(!Number.isFinite(v)){sync();return}
  switch(el.id){
   case 'pageNo':changePage(v-1);break;
   case 'fontSize':format({size:clamp(v,1,512)},el.id);break;
   case 'stroke':format({stroke:clamp(v,.1,100)},el.id);break;
   case 'objectWidth':case 'objectHeight':{
    const width=el.id==='objectWidth';finishText();
    mutate(o=>resize(o,width?'e':'s',width?v-o.w:0,width?0:v-o.h),el.id);break
   }
   case 'objectX':case 'objectY':{
    finishText();mutate(o=>transform(o,{[el.id==='objectX'?'x':'y']:v}),el.id);break
   }
  }
 }
 for(const el of all('input[type=number]')){
  listen(el,'change',()=>applyNumber(el));
  listen(el,'blur',()=>{if(page&&!working){if(el.id==='pageNo')el.value=page.n+1;else sync()}});
  listen(el,'keydown',e=>{if(e.key==='Enter'){e.preventDefault();el.blur();(editing?editor:view).focus({preventScroll:true})}})
 }
 function clipboard(e){
  if(working||!page||isInput(e.target)||drag)return;
  if(editing)finishText();
  if(e.type==='paste'){
   const data=e.clipboardData;
   const f=[...data.files].find(f=>f.type.startsWith('image/'));
   if(f){e.preventDefault();insertImage(f);return}
   const tag=data.getData('application/x-paperfish-id');
   if(cmdClip&&tag===cmdClip.id){e.preventDefault();duplicate(cmdClip);return}
   const text=data.getData('text/plain');
   if(text&&text.trim()){
    e.preventDefault();const c=visibleCenter();
    startText(null,{x:Math.max(0,c.x-page.w*.2),y:c.y},page.w*.4);
    editor.value=text;editor.dispatchEvent(new Event('input'))
   }
  }else if(active()){
   e.preventDefault();cmdClip=active();
   e.clipboardData.setData('application/x-paperfish-id',cmdClip.id);
   e.clipboardData.setData('text/plain',cmdClip.type==='text'?cmdClip.text:brand+' PDF · '+title[cmdClip.type]);
   if(e.type==='cut')removeCurrent()
  }
 }
 for(const op of ['copy','paste','cut'])listen(document,op,clipboard);
 listen(document,'keydown',e=>{
  if(working||!page||e.isComposing||e.keyCode===229)return;
  const key=e.key.toLowerCase(),ctrl=e.ctrlKey||e.metaKey;
  if(key==='escape'){
   e.preventDefault();if(drag)release(null,true);else if(editing)finishText(true);else select(null);
   view.focus({preventScroll:true});return
  }
  if(drag)return;
  if(ctrl&&key==='s'){e.preventDefault();save();return}
  if(editing&&ctrl&&key==='enter'){e.preventDefault();finishText();view.focus({preventScroll:true});return}
  if(ctrl&&['b','i','u'].includes(key)&&(active()?.type==='text'||mode==='text')){
   e.preventDefault();command(({b:'bold',i:'italic',u:'underline'})[key]);return
  }
  if(isInput(e.target))return;
  if(ctrl&&['z','y','d'].includes(key)){e.preventDefault();command(key==='d'?'dup':key==='y'||e.shiftKey?'redo':'undo');return}
  if(!active())return;
  if(key==='delete'||key==='backspace'){e.preventDefault();command('delete');return}
  if(key==='enter'&&active().type==='text'){e.preventDefault();command('edit');return}
  const step=e.shiftKey?10:1,dir={arrowleft:[-1,0],arrowright:[1,0],arrowup:[0,-1],arrowdown:[0,1]}[key];
  if(dir){e.preventDefault();finishText();mutate(o=>transform(o,{x:o.x+dir[0]*step,y:o.y+dir[1]*step}),'nudge');if(active())reveal(active())}
 });
 listen(window,'beforeunload',e=>{if(dirty()){e.preventDefault();e.returnValue=''}});
 listen(view,'wheel',e=>{
  if(!e.ctrlKey||!page)return;
  e.preventDefault();setZoom(zoom+(e.deltaY<0?.1:-.1))
 },{passive:false});
 const observer=new ResizeObserver(layout);observer.observe(view);
 showPanel(panelOpen);wait(true);
 makePage(first).then(p=>{
  if(!alive)return;pages.set(p.n,p);wait(false);switchTo(p)
 }).catch(e=>{wait(false);notice(e)});
 return {dirty,dispose(){
  alive=false;controller.abort();observer.disconnect();clearTimeout(notice.timer);
  if(raf)cancelAnimationFrame(raf);if(edgeTimer)cancelAnimationFrame(edgeTimer);
  if(appUrl)URL.revokeObjectURL(appUrl);
  document.body.classList.remove('pf-full');pages.clear();photos.clear()
 }}
}
