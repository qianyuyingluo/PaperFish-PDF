'use strict';
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const ui=()=>lucide.createIcons(),icon=s=>'<i data-lucide="'+s+'"></i>';
const escapeHTML=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const colors=['#f25e50','#4384ec','#13aa91','#9270e5','#f29a36','#12a5c5','#259e68','#ea6792'];
const {en:mainEnglish,t:mainT}=window.PFLocale;
const cats=[mainT('全部工具','All Tools'),mainT('整理页面','Organize'),mainT('格式转换','Convert'),
 mainT('编辑标注','Edit & Sign'),mainT('优化与安全','Optimize & Protect'),mainT('论文与 AI','Research & AI')];
// Keep both languages in the search index, even when only one is displayed.
const tools=[
 ["merge",1,0,"combine",["合并 PDF","Merge PDF"],["将多个 PDF 按顺序合为一个文件","Combine PDFs in the order you choose."],["合并 PDF","Merge PDFs"],"拼接 join combine concatenate"],
 ["split",1,1,"scissors",["拆分 PDF","Split PDF"],["按页码范围或固定页数拆分文件","Split by page range or number of pages."],["拆分 PDF","Split PDF"],"分割 divide separate"],
 ["compress",4,2,"minimize-2",["压缩 PDF","Compress PDF"],["减小文件体积，保留清晰内容","Reduce file size while keeping text sharp."],["压缩 PDF","Compress PDF"],"缩小 shrink reduce size optimize"],
 ["word",2,1,"W",["PDF 转 Word","PDF to Word"],["提取正文、表格与可编辑数学公式","Extract text, tables and editable equations."],["转换为 Word","Convert to Word"],"论文 docx latex 公式识别 docx paper research math equations"],
 ["excel",2,6,"X",["PDF 转 Excel","PDF to Excel"],["提取表格与可复制的 LaTeX 源码","Extract tables and editable LaTeX formulas."],["转换为 Excel","Convert to Excel"],"论文 xlsx 公式识别 xlsx spreadsheet research"],
 ["latex",5,3,"ƒx",["公式识别","Equation Recognition"],["识别论文公式，导出 LaTeX 源码","Convert equations in papers to LaTeX."],["导出 LaTeX","Export LaTeX"],"数学 tex math OCR formulas equations"],
 ["images",2,4,"image",["图片转 PDF","Images to PDF"],["将 JPG、PNG 等图片合成 PDF","Combine JPG, PNG and other images into one PDF."],["生成 PDF","Create PDF"],"照片 jpeg photos pictures JPEG JPG PNG"],
 ["toimg",2,5,"image-down",["PDF 转图片","PDF to Images"],["将每页导出为 JPG 或 PNG 图片","Save each page as a JPG or PNG image."],["导出图片","Export Images"],"jpg png pictures extract photos JPEG"],
 ["docx",2,1,"W",["Word 转 PDF","Word to PDF"],["将 DOCX 文档转换为 PDF","Turn a DOCX document into a PDF."],["转换为 PDF","Convert to PDF"],"office Microsoft Word"],
 ["xlsx",2,6,"X",["Excel 转 PDF","Excel to PDF"],["将 XLSX 工作簿转换为 PDF","Turn an XLSX workbook into a PDF."],["转换为 PDF","Convert to PDF"],"office Microsoft Excel spreadsheet"],
 ["pptx",2,4,"P",["PPT 转 PDF","PowerPoint to PDF"],["将 PPTX 演示文稿转换为 PDF","Turn a PPTX presentation into a PDF."],["转换为 PDF","Convert to PDF"],"office ppt slides"],
 ["ppt",2,0,"P",["PDF 转 PPT","PDF to PowerPoint"],["导出可编辑文字或整页图片幻灯片","Create slides with editable text or full-page images."],["转换为 PPT","Convert to PowerPoint"],"PowerPoint ppt pptx slides"],
 ["organize",1,3,"layout-grid",["整理页面","Organize PDF"],["拖动排序、旋转或删除页面","Drag to reorder, rotate or remove pages."],["保存页面","Save Pages"],"重排 sort rearrange"],
 ["extract",1,5,"files",["提取页面","Extract Pages"],["按指定顺序另存部分页面","Save selected pages in the order you choose."],["提取页面","Extract Pages"],"save pages"],
 ["delete",1,0,"trash-2",["删除页面","Delete Pages"],["移除不需要的页面","Remove unwanted pages from a PDF."],["删除页面","Delete Pages"],"remove pages"],
 ["rotate",1,2,"rotate-cw",["旋转 PDF","Rotate PDF"],["调整全部或部分页面方向","Rotate all pages or just the ones you select."],["旋转页面","Rotate Pages"],"orientation"],
 ["edit",3,1,"pencil",["编辑 PDF","Edit PDF"],["拖动图片、修改文字、调整字号和排版","Move images, edit text and change font sizes."],["保存修改","Save Changes"],"annotate resize layout draw"],
 ["watermark",3,5,"droplets",["添加水印","Add Watermark"],["自定义水印文字、角度和透明度","Set the text, angle and opacity of a watermark."],["添加水印","Add Watermark"],"stamp image"],
 ["numbers",3,3,"hash",["添加页码","Add Page Numbers"],["自定义起始编号、样式和位置","Choose a starting number, style and position."],["添加页码","Add Page Numbers"],"pagination header footer"],
 ["crop",3,4,"crop",["裁剪 PDF","Crop PDF"],["按毫米调整四周的页面边距","Trim page margins in millimeters."],["裁剪页面","Crop Pages"],"trim margins"],
 ["ocr",5,2,"scan-text",["OCR 文字识别","OCR PDF"],["识别中英文扫描件，生成可搜索文件","Make Chinese and English scans searchable."],["开始识别","Run OCR"],"recognize characters scanned text"],
 ["tex",5,1,"∑",["LaTeX 转 Word 或 PDF","LaTeX to Word or PDF"],["生成含可编辑公式的 Word 文档或导出 PDF","Create editable Word equations or export a PDF."],["转换为 Word","Convert to Word"],"tex 数学 论文 math formula paper LaTeX 转 PDF LaTeX to PDF"],
 ["md",5,3,"M",["PDF 转 Markdown","PDF to Markdown"],["导出正文、表格和 LaTeX 公式","Export text, tables and LaTeX equations."],["导出 Markdown","Export Markdown"],"md 论文 paper research"],
 ["text",2,5,"text",["PDF 转文本","PDF to Text"],["按阅读顺序提取可选文字","Extract selectable text in reading order."],["导出 TXT","Export TXT"],"txt plain text"],
 ["summary",5,3,"sparkles",["AI 摘要","AI Summary"],["用本地语义模型提取关键原句","Find key sentences with an on-device model."],["生成摘要","Create Summary"],"总结 summarize"],
 ["translate",5,2,"languages",["PDF 翻译","Translate PDF"],["本地中英互译，导出 Word 译文","Translate between English and Chinese locally, then export to Word."],["开始翻译","Translate PDF"],"英文 translation language"],
 ["compare",4,4,"columns-2",["比较 PDF","Compare PDFs"],["并排查看两个版本的页面差异","See changes between two versions side by side."],["比较文件","Compare PDFs"],"对比 differences revisions"],
 ["redact",4,0,"eye-off",["涂黑敏感内容","Redact PDF"],["移除框选位置的可见文字与图像","Remove visible text and images in selected areas."],["应用遮盖","Apply Redactions"],"密文 脱敏 black out hide sensitive information"],
 ["protect",4,3,"lock",["PDF 加密","Protect PDF"],["设置打开文档所需的密码","Require a password to open a PDF."],["加密 PDF","Set Password"],"保护 encrypt security"],
 ["unlock",4,2,"lock-open",["PDF 解密","Unlock PDF"],["使用已知密码移除打开限制","Remove a password you already know."],["解密 PDF","Remove Password"],"解锁 decrypt"],
 ["sign",3,7,"signature",["PDF 签名","Sign PDF"],["手写签字或放置签名图片","Draw your signature or add a signature image."],["保存签名","Save Signature"],"handwriting"],
 ["forms",3,1,"list-checks",["填写表单","Fill PDF Forms"],["填写 PDF 中已有的交互式表单","Complete existing interactive PDF fields."],["保存表单","Save Form"],"fill in fields"],
 ["pdfa",4,0,"archive",["PDF 转 PDF/A","PDF to PDF/A"],["转换为 PDF/A-2 归档格式","Create a PDF/A-2b file for archiving."],["生成归档文件","Create PDF/A"],"archive archival"],
 ["repair",4,4,"wrench",["修复 PDF","Repair PDF"],["重新构建可读取的受损 PDF","Rebuild a damaged PDF that can still be opened."],["修复文件","Repair PDF"],"recover fix"],
 ["scan",2,6,"scan",["扫描为 PDF","Scan to PDF"],["将扫描图片整理到标准 A4 页面","Arrange scanned images on A4 pages."],["生成 PDF","Create PDF"],"jpg png 扫描件 scanner documents photos"],
 ["html",2,5,"code-xml",["HTML 转 PDF","HTML to PDF"],["浏览器渲染网页、图表与动态画布","Render web pages, charts and canvas graphics in a browser."],["转换为 PDF","Convert to PDF"],"网页 webpage website htm"]
].map(([id,cat,col,symbol,title,desc,action,tags])=>({
 id,cat,col,symbol,title:mainT(...title),desc:mainT(...desc),action:mainT(...action),
 tags:[...title,...desc,...action,tags].join(' ')
}));
const browserMode=window.PaperFishBrowser;
if(browserMode)browserMode.configure(tools,cats);
const byId=id=>tools.find(t=>t.id===id);
function docicon(t){
 const c=colors[t.col];
 const badge=/^[A-Zƒ∑]/.test(t.symbol)?t.symbol:icon(t.symbol);
 return '<span class="docicon" style="--c:'+c+'"><svg viewBox="0 0 54 54" fill="'+c+'">'+
 '<path d="M6 7Q6 2 11 2H31L44 15V45Q44 50 39 50H11Q6 50 6 45Z" opacity=".16"/>'+
 '<path d="M6 7Q6 2 11 2H31L44 15V45Q44 50 39 50H11Q6 50 6 45Z" stroke="'+c+'" stroke-width="1.7" fill="none"/>'+
 '<path d="M30 2V12Q30 16 34 16H44Z" opacity=".86"/>'+
 '<path d="M14 21H34M14 28H26M14 35H21" stroke="'+c+'" stroke-linecap="round" stroke-width="2.7"/></svg><b>'+badge+'</b></span>'
}
let cat=0,view=localStorage.view||'grid',active,files=[],order=[],thumbs={},current=0,total=0,fields=[],marks=[],resultURL,version=0,busy=false;
let fav=JSON.parse(localStorage.favorites||'[]'),recent=JSON.parse(localStorage.recent||'[]');
const route=()=>{
 const id=location.hash==='#edit-demo'?'edit':location.hash.slice(1);
 return id && (byId(id)||id==='favorites'||id==='recent') ? id : 'home'
};
function message(s){$('#toast').textContent=s;$('#toast').hidden=false;clearTimeout(message.timer);message.timer=setTimeout(()=>$('#toast').hidden=true,2200)}
function cards(){
 let section=route(), q=$('#search').value.trim().toLowerCase().replaceAll(' ','');
 let list=section==='recent'?recent.map(byId).filter(Boolean):section==='favorites'?tools.filter(t=>fav.includes(t.id)):tools;
 list=list.filter(t=>(!cat||t.cat===cat||(cat===5&&['word','excel'].includes(t.id)))&&[t.title,t.desc,t.tags,t.id].join('').toLowerCase().replaceAll(' ','').includes(q));
 $('#cats').innerHTML=cats.map((c,i)=>'<button data-cat="'+i+'" class="'+(cat===i?'active':'')+'">'+c+'</button>').join('');
 $$('.views button').forEach(el=>el.classList.toggle('active',view===el.dataset.view));
 $('#cards').className=view;
 $('#cards').innerHTML=list.map(t=>'<article class="card"><a href="#'+t.id+'">'+docicon(t)+'<div><h3>'+t.title+'</h3><p>'+t.desc+'</p></div></a><button class="star '+(fav.includes(t.id)?'chosen':'')+'" data-fav="'+t.id+'" aria-label="'+(fav.includes(t.id)?mainT('取消收藏'+t.title,'Remove '+t.title+' from Favorites'):mainT('收藏'+t.title,'Add '+t.title+' to Favorites'))+'">'+icon('star')+'</button></article>').join('')||'<div class="empty">'+icon('inbox')+'<p>'+(q||cat?mainT('没有匹配的工具，试试其他关键词','No tools found. Try a different search.'):section==='recent'?mainT('用过的工具会显示在这里','Tools you use will appear here.'):mainT('点击工具右上角的星标即可收藏','Select the star on a tool to add it to Favorites.'))+'</p></div>';
 ui()
}
$('#home').onclick=e=>{
 const b=e.target.closest('button'); if(!b)return;
 if(b.dataset.fav){let id=b.dataset.fav;fav=fav.includes(id)?fav.filter(x=>x!==id):[...fav,id];localStorage.favorites=JSON.stringify(fav);message(fav.includes(id)?mainT('已添加到我的收藏','Added to Favorites'):mainT('已取消收藏','Removed from Favorites'))}
 if(b.dataset.cat){cat=+b.dataset.cat;$('#search').value=''}
 if(b.dataset.view)view=localStorage.view=b.dataset.view;
 cards()
};
$('#search').oninput=()=>{cat=0;cards()};
window.addEventListener('keydown',e=>{if(e.key==='/'&&!active&&!$('#dialog').open&&e.target!==$('#search')){e.preventDefault();$('#search').focus()}});
$('#help').onclick=()=>$('#dialog').showModal();$('#close').onclick=()=>$('#dialog').close();
$('#clear').onclick=()=>{recent=[];localStorage.removeItem('recent');$('#dialog').close();if(!active)cards();message(mainT('已清除最近使用','Recent tools cleared'))};
let lastHome='home',editor=null,texPDFURL=null;
function render(){
 if(editor){
  if(editor.dirty()&&!confirm(mainT('还有修改没有下载。要退出编辑吗？','You have unsaved changes. Leave the editor without downloading your PDF?'))){
   history.replaceState(null,'','#edit');return
  }
  editor.dispose();editor=null
 }
 if(resultURL){URL.revokeObjectURL(resultURL);resultURL=null}
 if(texPDFURL){URL.revokeObjectURL(texPDFURL);texPDFURL=null}
 version++;active=byId(route());files=[];order=[];thumbs={};marks=[];current=total=0;fields=[];busy=false;
 $('#home').hidden=!!active;$('#task').hidden=!active;
 $$('nav a').forEach(a=>a.classList.toggle('active',a.hash==='#'+(active?'home':route())));
 document.title=(active?active.title:mainT('本地工具箱','PDF Tools'))+mainT(' · 纸鱼 PDF',' · PaperFish PDF');
 if(!active){lastHome=route();$('#task').innerHTML='';cat=0;$('#search').value='';cards()}
 else task();
 window.scrollTo(0,0)
}
window.onhashchange=render;
const input=(k,title,def='',type='text',attrs='')=>'<label class="field"><span>'+title+'</span><input name="'+k+'" type="'+type+'" value="'+escapeHTML(def)+'" '+attrs+'></label>';
const select=(k,title,items)=>'<label class="field"><span>'+title+'</span><select name="'+k+'">'+items.map(([v,t])=>'<option value="'+escapeHTML(v)+'">'+escapeHTML(t)+'</option>').join('')+'</select></label>';
const num=(k,title,def,min,max)=>input(k,title,def,'number','required min="'+min+'" max="'+max+'"');
const note=s=>'<p class="note">'+s+'</p>';
const pageField=input('pages',mainT('页码范围','Page range'),'','text',mainT('placeholder="全部页面，例如 1,3-5"','placeholder="All pages or a range, e.g. 1,3-5"'));
const mathFields=(canSkip=true)=>select('math',mainT('识别公式','Equation recognition'),[['all',mainT('行内与独立公式','Inline and display equations')],['display',mainT('仅独立公式','Display equations only')],...(canSkip?[['off',mainT('跳过公式识别','Skip equation recognition')]]:[])])+select('confidence',mainT('检测灵敏度','Detection sensitivity'),[['0.36',mainT('标准','Standard')],['0.20',mainT('较高 · 减少漏检','High · Find more equations')],['0.6',mainT('较低 · 减少误检','Low · Fewer false positives')]]);
const tableField=select('table',mainT('表格检测','Table detection'),[['lines',mainT('自动 · 框线与文本对齐','Auto · Borders and alignment')],['text',mainT('加强无框表格检测','Improve borderless table detection')]]);
const bundleField='<label class="bundle"><input type="checkbox" name="bundle" value="both">'+mainT('同时导出 Word 和 Excel（ZIP）','Export both Word and Excel (ZIP)')+'</label>';
const paperNote=note(mainT('自动按栏阅读、合并段落并保留插图。Word 按单栏重排，公式可直接编辑。识别不确定的符号请对照原图核查。','PaperFish reads columns in order, joins paragraphs and keeps figures. Word uses a single column with editable equations. Check uncertain symbols against the original.'));
const officeNote=note(mainT('调用本机 Microsoft Office，仅处理可信的无宏文档。请先关闭该文件的编辑窗口。','Uses Microsoft Office on this computer. Close the document first and choose only trusted files without macros.'));
const editorExamples=mainEnglish?[
 {file:'editor-sample-en',title:'Wavefront Study',tip:'Move and resize images'},
 {file:'editor-report-en',title:'Quarterly Review',tip:'Edit a headline'},
 {file:'editor-guide-en',title:'Highland Trails',tip:'Draw on the page'}
]:[{file:'editor-sample',title:'纸鱼编辑练习'}];
const samplePanel=mainEnglish
 ? '<div class="sample-list">'+editorExamples.map(({file,title,tip},i)=>
    '<label><input type="radio" name="sample" value="'+i+'" '+(i===0?'checked':'')+'>'+
    '<img alt="" src="/'+file+'.jpg"><span><strong>'+title+'</strong><small>'+tip+'</small></span></label>'
   ).join('')+'</div>'
 : '<img class="pf-demo-cover" src="/editor-sample.jpg" alt="示例页面，含可选中的标题和光场示意图"><p class="muted">拖动光场图，或双击标题修改文字。保存后还能重新打开，接着调整。</p>';
const settings={
 merge:note(mainT('按文件缩略图顺序合并。拖动文件或点击箭头调整顺序，至少选择两个 PDF。','Add two or more PDFs. Drag the thumbnails or use the arrows to change their order.')),
 split:input('groups',mainT('自定义分组','Custom page groups'),'','text',mainT('placeholder="例如 1-3,4-6,7"','placeholder="e.g. 1-3,4-6,7"'))+num('step',mainT('未指定分组时，每份页数','Pages per file (if ungrouped)'),1,1,99999)+note(mainT('每组导出为独立的 PDF，一起打包下载为 ZIP。','Each group becomes a separate PDF. Download them together in a ZIP file.')),
 compress:select('mode',mainT('压缩程度','Compression level'),[['medium',mainT('均衡 · 图片降至 150 DPI','Balanced · Images up to 150 DPI')],['strong',mainT('强力 · 图片降至 90 DPI','High · Images up to 90 DPI')],['lossless',mainT('无损 · 仅优化存储','Lossless · Optimize storage only')]])+note(mainT('优先保留原文字与矢量图。文件已经过优化时，体积可能不会变化。','PaperFish preserves text and vector graphics where possible. An optimized file may stay the same size.')),
 word:select('layout',mainT('转换方式','Conversion mode'),[['paper',mainT('论文模式 · 原生可编辑公式','Research · Editable equations')],['original',mainT('版式优先 · 保留原排版','Preserve original layout')]])+pageField+'<div id="math">'+mathFields()+tableField+bundleField+paperNote+'</div>',
 excel:pageField+tableField+mathFields()+bundleField+note(mainT('按表格分工作表，数字可编辑。另附公式 LaTeX 源码、原式截图、页码及正文。扫描表格可能无法分列。','Each table gets its own sheet with editable numbers. The workbook also includes LaTeX source, equation images, page numbers and text. Scanned tables may need manual column breaks.')),
 latex:pageField+mathFields(false)+paperNote,
 tex:'<fieldset class="tex-formats"><legend>'+mainT('导出格式','Output format')+'</legend><div>'+
  [['word','Word'],['pdf','PDF'],['both','Word + PDF']].map(([value,label])=>
   '<label for="tex-'+value+'"><input type="radio" id="tex-'+value+'" name="texOutput" value="'+value+'" '+(value==='word'?'checked':'')+'><span>'+label+'</span></label>'
  ).join('')+'</div></fieldset><p id="tex-info" class="note" aria-live="polite"></p>',
 md:pageField+mathFields()+paperNote,docx:officeNote,xlsx:officeNote,pptx:officeNote,
 images:select('size',mainT('页面大小','Page size'),[['auto',mainT('适合图片尺寸','Match image dimensions')],['a4',mainT('A4 自动横竖向','A4 · Auto orientation')]])+num('margin',mainT('留白（磅）','Margins (pt)'),0,0,100),
 scan:'<input type="hidden" name="size" value="a4">'+num('margin',mainT('A4 页面留白（磅）','A4 margins (pt)'),12,0,100)+note(mainT('选择照片或扫描件，按顺序合成文档。如需识别文字，请继续使用 OCR。','Combine photos or scans in the order shown. Use OCR afterward to recognize text.')),
 toimg:pageField+select('format',mainT('图片格式','Image format'),[['jpg',mainT('整页 JPG','Full-page JPG')],['png',mainT('整页 PNG','Full-page PNG')],['embedded',mainT('提取独立原图（ZIP）','Extract embedded images (ZIP)')]])+select('dpi',mainT('分辨率','Resolution'),[[150,mainT('标准 · 150 DPI','Standard · 150 DPI')],[300,mainT('高清 · 300 DPI','High · 300 DPI')],[96,mainT('轻量 · 96 DPI','Compact · 96 DPI')]])+note(mainT('多页图片自动打包为 ZIP。','Multiple pages download as a ZIP file.')),
 ppt:pageField+select('layout',mainT('转换方式','Conversion mode'),[['editable',mainT('可编辑文字 · 保留背景','Editable text with background')],['image',mainT('高清图片 · 原始版面','Images with original layout')]])+note(mainT('可编辑模式将水平文字放入文本框，版式可能变化。扫描件中的文字仍为图片。','Editable mode converts horizontal text to text boxes. Layout may shift. Text in scans stays part of the image.')),
 extract:input('pages',mainT('提取哪些页面？','Pages to extract'),'','text',mainT('required placeholder="例如 3,1,4-6"','required placeholder="e.g. 3,1,4-6"'))+note(mainT('按输入顺序合成一个新文档。','The new PDF follows the order you enter.')),delete:input('pages',mainT('删除哪些页面？','Pages to delete'),'','text',mainT('required placeholder="例如 1,3-5"','required placeholder="e.g. 1,3-5"')),
 rotate:select('angle',mainT('旋转角度','Rotation'),[[90,mainT('顺时针 90°','90° clockwise')],[180,'180°'],[270,mainT('逆时针 90°','90° counterclockwise')]])+pageField,
 crop:pageField+['left','right','top','bottom'].map((s,i)=>num(s,mainT('左右上下'[i]+'侧裁剪（毫米）',['Left','Right','Top','Bottom'][i]+' trim (mm)'),5,0,1000)).join('')+note(mainT('仅更改可见区域，裁剪不能永久移除敏感内容。','Cropping only changes what is visible. Use Redact PDF to remove sensitive content.')),
 watermark:'<label class="field"><span>'+mainT('图片水印（可选，优先于文字）','Image watermark (overrides text)')+'</span><input type="file" accept=".jpg,.jpeg,.png,.webp" id="wm"></label>'+input('text',mainT('文字水印','Watermark text'),mainT('仅供参考','For reference only'),'text','maxlength="80"')+input('color',mainT('文字颜色','Text color'),'#336b67','color')+num('opacity',mainT('不透明度（%）','Opacity (%)'),25,1,100)+num('angle',mainT('旋转角度（°）','Rotation (°)'),30,-90,90)+num('size',mainT('字号（磅）','Font size (pt)'),48,6,200)+pageField,
 numbers:select('position',mainT('页码位置','Page number position'),[['bottom',mainT('底部居中','Bottom center')],['bottomright',mainT('右下角','Bottom right')],['top',mainT('顶部居中','Top center')],['topright',mainT('右上角','Top right')]])+select('style',mainT('显示样式','Number format'),[['normal','1, 2, 3…'],['total','1 / 10, 2 / 10…']])+num('start',mainT('第一页编号','Starting number'),1,0,99999)+pageField,
 protect:input('key',mainT('设置打开密码','Set a password'),'','password','required autocomplete="new-password"')+input('confirm',mainT('再次输入密码','Confirm password'),'','password','required autocomplete="new-password"')+note(mainT('使用 AES-256 加密。请妥善保存密码，工具不会记录密码。','Uses AES-256 encryption. Keep your password safe. PaperFish does not store it.')),
 unlock:input('password',mainT('原文件打开密码','Current PDF password'),'','password','required autocomplete="off"')+note(mainT('仅适用于你有权处理并已知打开密码的 PDF。','Use only with PDFs you have permission to unlock and for which you know the password.')),
 ocr:pageField+select('format',mainT('识别结果','Output format'),[['pdf',mainT('可搜索 PDF','Searchable PDF')],['txt',mainT('纯文字 TXT','Plain text (TXT)')]])+note(mainT('支持中文与英文。可搜索 PDF 模式会保留现有文本层。','Supports English and Chinese. Searchable PDFs retain the existing text layer.')),
 translate:select('lang',mainT('翻译方向','Translation direction'),[['en_zh',mainT('英语 → 简体中文','English → Simplified Chinese')],['zh_en',mainT('简体中文 → 英语','Simplified Chinese → English')]])+pageField+note(mainT('本地模型仅翻译文字，结果按来源页码整理为 DOCX，不保留原排版。','Translation runs locally. The Word file groups translated text by source page and omits the original layout.')),
 summary:num('count',mainT('提取关键句数量','Number of key sentences'),6,1,50)+pageField+note(mainT('在本地计算句子语义相似度，摘选有代表性的原句，保存为 TXT。','A local model compares sentence meanings and saves key sentences from the original as a TXT file.')),
 text:pageField+note(mainT('没有文字层的扫描件请使用 OCR。','Use OCR for scans without selectable text.')),
 organize:note(mainT('拖动页面调整顺序，或用下方按钮移动、旋转和删除。缩略图下方为原文页码。','Drag pages to reorder them or use the buttons to move, rotate and remove pages. Thumbnails show original page numbers.')),
 compare:note(mainT('按顺序放入两个 PDF。输出左右并排的图片版 PDF，红色和绿色标出不同像素。','Choose two PDFs in order. The comparison PDF shows page images side by side and highlights changed pixels in red and green.')),
 repair:note(mainT('尝试修复可打开文件的交叉引用和对象结构。严重损坏、缺失的数据可能无法恢复。','Rebuilds cross-references and objects in PDFs that still open. Severely damaged or missing data may be unrecoverable.')),
 pdfa:note(mainT('使用 Ghostscript 生成 PDF/A-2b。正式归档前请用专业校验器验证合规性。','Ghostscript creates a PDF/A-2b file. Check compliance with a dedicated validator before archiving.')),
 html:select('html_layout',mainT('页面布局','Page layout'),[['auto',mainT('自动 · 短页完整保留，长页 A4','Auto · Fit short pages, split long pages')],['screen',mainT('整页保留网页宽高','Keep original web page size')],['a4',mainT('A4 纵向分页','A4 portrait')],['landscape',mainT('A4 横向分页','A4 landscape')]])+num('html_wait',mainT('额外等待（秒）','Extra wait time (seconds)'),0,0,30)+note(mainT('使用本机浏览器离线执行内嵌脚本，等待动态画布和字体就绪。请选择可信的独立 HTML 文件。不会加载外链或电脑上的其他文件，PDF 保留静态画面。','Choose a trusted, self-contained HTML file. Your browser runs embedded scripts offline and waits for graphics and fonts. External links and other local files stay blocked. The PDF captures a static view.')),
 forms:note(mainT('支持填写现有文本框、复选框和下拉选项。请检查导出后的字体和显示。','Fill existing text boxes, checkboxes and drop-down lists. Check the fonts and layout in the exported PDF.')),
 sign:note(mainT('在预览上手写，或插入签名图片。仅用于添加可见签名，不具备数字证书和远程签署功能。','Draw on the preview or insert a signature image. This adds a visible signature. Digital certificates and remote signing are unavailable.')),
 edit:samplePanel,
 redact:note(mainT('拖动框选要移除的区域。请核对导出文件，附件、隐藏图层和表单等内容仍需单独检查。','Drag a rectangle around each area to remove. Review the exported file and check attachments, hidden layers and forms separately.'))
};
const multiple=()=>['images','scan','merge','compare'].includes(active.id);
const drawing=()=>['sign','redact'].includes(active.id);
const accept=()=>({images:'.jpg,.jpeg,.png,.webp,.bmp',scan:'.jpg,.jpeg,.png,.webp,.bmp',tex:'.tex,.txt',docx:'.docx',xlsx:'.xlsx',pptx:'.pptx',html:'.html,.htm'}[active.id]||'.pdf');
const pageLabel=n=>mainT('第 '+n+' 页','Page '+n);
const itemCount=(n,zh,en)=>mainT(n+' '+zh,n+' '+en+(n===1?'':'s'));
const asSize=n=>n>1048576?(n/1048576).toFixed(2)+' MB':(n/1024).toFixed(1)+' KB';
const button=(action,title,ic,kind='minor')=>'<button type="button" class="'+kind+'" data-do="'+action+'">'+(ic?icon(ic):'')+title+'</button>';
function task(){
 const t=active;
 const review=['word','excel','md','latex'].includes(t.id)?'<button type="button" class="minor" id="review">'+icon('scan-line')+mainT('识别并校对公式','Review Equations')+'</button>':'';
 $('#task').innerHTML='<a class="back" href="#'+lastHome+'">'+icon('chevron-left')+mainT('返回工具箱','Back to Tools')+'</a><div class="titled">'+docicon(t)+'<div><h1>'+t.title+'</h1><p class="muted">'+t.desc+'</p></div></div>'+
 '<div class="workspace"><div class="panel" id="work"></div><form class="panel side" id="settings"><div class="settingTitle">'+icon('sliders-horizontal')+mainT('处理设置','Settings')+'</div>'+settings[t.id]+review+'<div role="alert" class="error" hidden id="error"></div><button class="primary" id="run">'+t.action+icon('arrow-right')+'</button></form></div>'+
 '<input hidden id="pick" type="file" accept="'+accept()+'" '+(multiple()?'multiple':'')+'>';
 if(browserMode)browserMode.settings(t.id);
 $('#pick').onchange=e=>{add([...e.target.files]);e.target.value=''};
 $('#settings').onsubmit=e=>{e.preventDefault();if(t.id==='edit')trySample();else run()};
 if(t.id==='tex')setupTex();
 if(t.id==='edit'){
  $('.settingTitle').innerHTML=icon('file-pen-line')+mainT('用示例练习','Try a sample');
  $('#run').innerHTML=mainT('试用示例','Open Sample')+icon('arrow-right');
  if(location.hash==='#edit-demo')trySample()
 }
 if($('#review'))$('#review').onclick=reviewMath;
 $('#settings').oninput=()=>{
  $('#error').hidden=true;
  if(t.id==='tex')updateTexOutput();
  if(t.id==='word')$('#math').hidden=$('[name=layout]').value==='original';
  if($('#review')){
   $('#review').hidden=$('[name=layout]')?.value==='original'||$('[name=math]')?.value==='off';
   $('#proof')?.remove();
  }
 };
 $('#work').ondragover=e=>{e.preventDefault();if(e.dataTransfer.types.includes('Files'))$('#work').classList.add('dragover')};
 $('#work').ondragleave=()=>$('#work').classList.remove('dragover');
 $('#work').ondrop=e=>{e.preventDefault();$('#work').classList.remove('dragover');if(e.dataTransfer.files.length)add([...e.dataTransfer.files])};
 paint()
}
function setupTex(){
 const work=$('#work'), source=document.createElement('div');
 source.className='panel tex-source-panel';
 work.replaceWith(source);work.classList.remove('panel');source.append(work);
 source.insertAdjacentHTML('beforeend','<div class="tex-heading"><label for="tex-source">'+mainT('LaTeX 源码','LaTeX source')+'</label>'+
  '<button type="button" class="minor" id="tex-example">'+icon('file-code-2')+mainT('使用示例','Use Example')+'</button></div>'+
  '<textarea id="tex-source" name="source" form="settings" spellcheck="false" autocomplete="off" aria-describedby="tex-tip" placeholder="'+
  mainT('粘贴 LaTeX 公式或文档，例如','Paste an equation or a LaTeX document, e.g.')+'&#10;&#10;&#92;frac{a}{b} + &#92;sqrt{x}"></textarea>'+
  '<p class="muted" id="tex-tip">'+mainT('支持 UTF-8 文件和常见数学环境。此处的源码优先于已选文件。','Use a UTF-8 file or paste LaTeX here. Text in this box takes priority over the file.')+'</p>');
 $('#tex-example').onclick=loadTexExample;
 $('#tex-source').oninput=()=>{$('#error').hidden=true};
 updateTexOutput()
}
function updateTexOutput(){
 const mode=$('[name=texOutput]:checked').value;
 const text=mode==='word'?active.action:mode==='pdf'?mainT('转换为 PDF','Convert to PDF'):mainT('导出 Word 和 PDF','Export Word & PDF');
 $('#run').innerHTML=escapeHTML(text)+icon('arrow-right');
 $('#tex-info').textContent=mode==='word'
  ?mainT('生成含原生公式的 DOCX 文件。复杂宏包或自定义命令可能需要调整。','Create a DOCX with native, editable equations. Custom commands and complex packages may need adjustments.')
  :mainT('先在本机生成 Word 文档，再通过已安装的 Microsoft Word 导出 PDF。排版可能与 LaTeX 编译结果不同。请仅使用可信的源码。','PDF export uses Microsoft Word on this computer. The layout may differ from a LaTeX compilation. Use trusted sources only.');
 ui()
}
async function loadTexExample(){
 if(busy)return;
 const v=version,btn=$('#tex-example'),source=$('#tex-source');
 btn.disabled=true;$('#error').hidden=true;
 try{
  const response=await fetch('/equations.tex',{mode:'same-origin',redirect:'error'});
  if(!response.ok)throw Error();
  const sample=await response.text();
  if(!sample.trim())throw Error();
  if(v!==version||busy)return;
  if(source.value.trim()&&source.value!==sample&&!confirm(mainT('用示例替换当前源码？','Replace the current source with the example?')))return;
  source.value=sample;source.scrollTop=0;source.focus({preventScroll:true});source.setSelectionRange(0,0)
 }catch{if(v===version&&!busy)fail(mainT('无法载入示例，请粘贴源码或选择本机文件。','The example could not be loaded. Paste LaTeX or choose a local file.'))}
 finally{btn.disabled=false}
}
async function trySample(){
 if(busy||editor)return;
 const v=version;
 if(location.hash==='#edit-demo')history.replaceState(null,'','#edit');
 $('#run').disabled=true;
 try{
  const sample=editorExamples[Number($('input[name=sample]:checked')?.value)||0];
  const res=await fetch('/'+sample.file+'.pdf');
  if(!res.ok)throw new Error();
  const blob=await res.blob();
  if(v===version)await add([new File([blob],sample.title+'.pdf',{type:'application/pdf'})])
 }catch(e){if(v===version)fail(mainT('示例暂时无法打开，请选择本机 PDF。','The sample could not be opened. Choose a PDF from your computer.'))}
 finally{if(!editor&&$('#run'))$('#run').disabled=false}
}
function fail(s){if(!$('#error'))return;$('#error').hidden=false;$('#error').textContent=s}
async function request(id,uploads,options){
 if(browserMode)return browserMode.request(id,uploads,options);
 const form=new FormData();
 for(const f of uploads)form.append('files',f);
 if(id==='edit'&&options.editor){
  form.set('editor_data',new Blob([JSON.stringify(options.editor)],{type:'application/json'}),'editor.json');
  form.set('settings','{}')
 }else form.set('settings',JSON.stringify(options));
 const res=await fetch('/run/'+id,{method:'POST',body:form,headers:{'X-PaperFish':'local'}}).catch(()=>{throw Error(mainT('本地服务连接失败，请重新双击启动文件。','Cannot connect to PaperFish. Double-click the launcher to restart the local service.'))});
 if(!res.ok){const error=await res.json().catch(()=>({}));throw Error(error.error?window.PFLocale.error(error.error):mainT('处理失败，请检查文件格式或重新选择页码。','Could not process the file. Check the format or try a different page range.'))}
 return res
}
const getPreview=async(f,opts={})=>(await request('preview',[f],opts)).json();
const imageReadError=mainT('无法读取图片，请重新选择。','Could not read the image. Choose another file.');
const readImage=file=>new Promise((resolve,reject)=>{let fr=new FileReader();fr.onload=()=>resolve(fr.result);fr.onerror=()=>reject(Error(imageReadError));fr.readAsDataURL(file)});
async function add(incoming){
 if(!incoming.length||busy)return;
 const t=active.id, v=++version;
 $('#error').hidden=true;
 if(incoming.some(f=>!accept().split(',').some(ext=>f.name.toLowerCase().endsWith(ext))))return fail(mainT('请添加支持的文件类型 ','Choose a file in a supported format. ')+accept());
 if(!multiple()&&incoming.length>1)return fail(mainT('这个工具每次只处理一个文件。','Choose one file at a time for this tool.'));
 if(t==='compare'&&files.length+incoming.length>2)return fail(mainT('比较文件需要两个 PDF。','Choose exactly two PDFs to compare.'));
 $('#proof')?.remove();
 if(!multiple()){files=[];order=[];thumbs={};current=total=0;fields=[];marks=[]}
 busy=true;
 $('#work').innerHTML='<div class="empty">'+mainT('正在读取文件…','Reading files…')+'<div class="progress"></div></div>';
 try{
  for(const f of incoming){
   if(v!==version)return;
   const obj={file:f};
   if(accept()==='.pdf'&&!['unlock','repair'].includes(t)){
    const info=await getPreview(f,{forms:t==='forms',edit:t==='edit',limit:t==='organize'?36:1,edge:t==='edit'?1600:multiple()?480:t==='organize'?270:drawing()?1350:860});
    if(v!==version)return;
    if(t==='edit'&&!Array.isArray(info.pages[0].objects))throw Error(mainT('旧服务不支持新版编辑器。请使用新版入口或双击启动文件。','This service is too old for the editor. Open the latest version or double-click the launcher.'));
    obj.count=total=info.count;obj.img='data:image/jpeg;base64,'+info.pages[0].img;
    for(const page of info.pages)thumbs[page.n]=page;
    if(t==='organize'){
     order=Array.from({length:total},(_,n)=>({n,angle:0}));
     for(let k=36;k<total;k+=36){
      $('#work .empty').textContent=mainT('正在生成页面预览 ','Generating page previews ')+k+' / '+total;
      const next=await getPreview(f,{from:k,limit:36});
      if(v!==version)return;
      for(const p of next.pages)thumbs[p.n]=p
     }
    }
    fields=info.fields||[];
   }else if(['scan','images'].includes(t)){obj.img=await readImage(f);if(v!==version)return}
   files.push(obj)
  }
 }catch(e){if(v===version)fail(e.message)}
 finally{if(v===version){busy=false;paint()}}
}
function tile(obj,i,org){
 const thumb=org?'data:image/jpeg;base64,'+thumbs[obj.n].img:obj.img;
 const title=org?pageLabel(obj.n+1):obj.file.name;
 const small=org?'':(obj.count?itemCount(obj.count,'页','page')+' · ':'')+asSize(obj.file.size);
 const btn=(k,ic,label)=>'<button type="button" title="'+label+'" aria-label="'+label+'" data-do="'+k+'" data-i="'+i+'">'+icon(ic)+'</button>';
 return '<div class="tile" draggable="true" data-i="'+i+'"><img draggable="false" src="'+thumb+'" alt="" style="transform:rotate('+(obj.angle||0)+'deg) '+(obj.angle%180?'scale(.79)':'')+'"><span class="filename" title="'+escapeHTML(title)+'">'+escapeHTML(title)+'</span><small class="muted">'+small+'</small><div class="thumbtools">'+btn('left','chevron-left',mainT('前移','Move earlier'))+(org?btn('turn','rotate-cw',mainT('旋转','Rotate')):'')+btn('remove','trash-2',mainT('移除','Remove'))+btn('right','chevron-right',mainT('后移','Move later'))+'</div></div>'
}
function move(i,j){const arr=multiple()?files:order;if(j>=0&&j<arr.length&&i!==j){arr.splice(j,0,arr.splice(i,1)[0]);paint()}}
function paint(){
 let work=$('#work'),id=active.id,org=id==='organize';
 if(id==='edit'&&files.length){
  editor=mountPaperEditor({root:$('#task'),file:files[0].file,first:thumbs[0],count:total,
   back:'#'+lastHome,preview:(f,opts)=>getPreview(f,{...opts,edit:true,limit:1,edge:1600}),
   exportPdf:async(f,payload)=>{
    const res=await request('edit',[f],{editor:payload});
    recent=['edit',...recent.filter(s=>s!=='edit')].slice(0,18);localStorage.recent=JSON.stringify(recent);
    return res.blob()
   },message});
  return
 }
 if(!files.length){
  work.innerHTML='<div class="drop" data-do="choose">'+icon('cloud-upload')+'<h3>'+mainT('拖放文件到这里',multiple()?'Drop files here':'Drop a file here')+'</h3><p class="muted">'+accept().toUpperCase().replaceAll('.','').split(',').join(' / ')+(multiple()?mainT(' · 可多选',' · Multiple files allowed'):'')+'</p>'+button('choose',mainT('选择文件',multiple()?'Choose Files':'Choose File'),'folder-open','primary')+'</div>';
  if(browserMode)browserMode.sample(work,id,add,fail);
 }else{
  const title=multiple()?itemCount(files.length,'个文件','file'):escapeHTML(files[0].file.name);
  let line='<div class="line"><span class="filename">'+title+'</span><span class="muted">'+asSize(files.reduce((v,a)=>v+a.file.size,0))+'</span>'+button('choose',multiple()?mainT('添加文件','Add Files'):mainT('更换文件','Replace File'),'plus')+button('reset',mainT('清空','Clear'))+'</div>';
  if(multiple()||org){
   work.innerHTML=line+'<div class="tiles'+(org?'':' file-tiles')+'">'+(org?order:files).map((obj,i)=>tile(obj,i,org)).join('')+'</div>';
   let from=-1;
   $$('.tile').forEach(el=>{
    el.ondragstart=e=>{from=+el.dataset.i;e.dataTransfer.setData('text/plain',String(from))};
    el.ondragover=e=>{e.preventDefault();el.classList.add('over')};
    el.ondragleave=()=>el.classList.remove('over');
    el.ondrop=e=>{if(from>=0){e.stopPropagation();e.preventDefault();el.classList.remove('over');move(from,+el.dataset.i)}}
   })
  }else if(id==='forms'){
   work.innerHTML=line+(fields.filter(f=>[2,3,4,7].includes(f.kind)).map(f=>{
    const label=pageLabel(f.n+1)+' · '+escapeHTML(f.name),key='f'+f.id;
    if(f.kind===2)return '<label class="field"><input style="display:inline;width:18px;height:18px" type="checkbox" name="'+key+'" '+(f.value===f.on?'checked':'')+'> '+label+'</label>';
    if(f.choices.length)return select(key,label,[...new Set([f.value,...f.choices])].map(x=>[x,x]));
    return input(key,label,f.value)
   }).join('')||note(mainT('没有检测到支持的表单项。可使用「编辑 PDF」添加文字。','No supported form fields found. Use Edit PDF to add text.')))
  }else if(thumbs[current]){
   const page=thumbs[current];
   work.innerHTML=line+'<div class="pagesbar">'+button('prev',mainT('上一页','Previous'),'chevron-left')+'<span>'+mainT('第 '+(current+1)+' / '+total+' 页','Page '+(current+1)+' of '+total)+'</span>'+button('next',mainT('下一页','Next'),'chevron-right')+'</div>'+(drawing()?brushHTML():'')+'<div class="preview">'+(drawing()?'<canvas id="canvas"></canvas>':'<img src="data:image/jpeg;base64,'+page.img+'" alt="'+mainT('文档页面','PDF page')+'">')+'</div>';
   $('[data-do=prev]').disabled=!current;$('[data-do=next]').disabled=current+1===total;
   if(drawing())setupCanvas(page)
  }else work.innerHTML=line+'<div class="empty">'+icon('file-check-2')+'<p>'+mainT('文件已就绪','File ready')+'</p></div>'
 }
 ui()
}
async function showPage(n){
 if(n<0||n>=total||busy)return;
 let v=version;
 try{
  if(!thumbs[n]){
   busy=true;
   const info=await getPreview(files[0].file,{from:n,edge:drawing()?1350:860});
   if(v!==version)return;
   thumbs[n]=info.pages[0]
  }
  current=n;paint()
 }catch(e){if(v===version)fail(e.message)}finally{if(v===version)busy=false}
}
function brushHTML(){
 if(active.id==='redact')return '<div class="brush">'+button('undo',mainT('撤销','Undo'),'undo-2')+'</div>';
 return '<div class="brush"><select aria-label="'+mainT('绘制方式','Drawing tool')+'" id="brush"><option value="pen">'+mainT('手写','Freehand')+'</option><option value="line">'+mainT('直线','Line')+'</option><option value="image">'+mainT('图片','Image')+'</option></select><input id="ink" type="color" value="#142938" title="'+mainT('颜色','Color')+'"><input type="number" title="'+mainT('大小（预览像素）','Size in preview pixels')+'" value="30" min="1" max="1000" id="size"><input type="file" id="sticker" accept=".jpg,.jpeg,.png">'+button('undo',mainT('撤销','Undo'),'undo-2')+'</div>'
}
async function setupCanvas(page){
 const canvas=$('#canvas'),img=new Image(),v=version,idx=current;
 img.src='data:image/jpeg;base64,'+page.img;
 try{await img.decode()}catch{if(v===version&&idx===current)fail(mainT('页面预览加载失败，请重新打开文件。','Could not load the preview. Reopen the file.'));return}
 if(v!==version||idx!==current)return;
 const w=canvas.width=img.width,h=canvas.height=img.height,ctx=canvas.getContext('2d');
 const redact=active.id==='redact', brush=$('#brush'), size=$('#size');
 let sticker,stroke;
 if(brush){
  brush.onchange=()=>{$('#sticker').hidden=brush.value!=='image';size.value=({pen:4,image:240,line:4})[brush.value]};
  brush.onchange();
  $('#sticker').onchange=async e=>{
   if(!e.target.files.length)return;
   const pic=sticker=new Image();
   try{pic.src=await readImage(e.target.files[0]);await pic.decode()}
   catch{if(v===version&&idx===current&&sticker===pic){sticker=null;fail(imageReadError)}}
  }
 }
 function plot(c,m){
  const [x,y]=m.pts[0], [a,b]=m.pts.at(-1);
  c.lineWidth=m.size;c.fillStyle=c.strokeStyle=m.color;c.lineCap=c.lineJoin='round';
  if(m.type==='redact')c.fillRect(x,y,a-x,b-y);
  else if(m.type==='image')c.drawImage(m.pic,x,y,m.size,m.size*m.pic.height/m.pic.width);
  else{c.beginPath();c.moveTo(x,y);if(m.type==='line')c.lineTo(a,b);else m.pts.forEach(pt=>c.lineTo(...pt));c.stroke()}
 }
 function refresh(){ctx.drawImage(img,0,0);for(const m of marks)if(m.page===idx)plot(ctx,m);if(stroke)plot(ctx,stroke)}
 const pt=e=>{const r=canvas.getBoundingClientRect();return [Math.max(0,Math.min(w,(e.clientX-r.left)*w/r.width)),Math.max(0,Math.min(h,(e.clientY-r.top)*h/r.height))]};
 canvas.onpointerdown=e=>{
  const type=redact?'redact':brush.value;
  if(type==='image'&&!sticker?.naturalWidth)return message(mainT('请先选择图片','Choose an image first.'));
  canvas.setPointerCapture(e.pointerId);
  stroke={page:idx,type,pts:[pt(e)],color:redact?'#000':$('#ink').value,size:redact?1:Math.min(1000,Math.max(1,+size.value)),pic:sticker,w,h};refresh()
 };
 canvas.onpointermove=e=>{if(stroke){stroke.pts.push(pt(e));refresh()}};
 canvas.onpointerup=e=>{if(!stroke)return;stroke.pts.push(pt(e));marks.push(stroke);stroke=null;refresh()};
 canvas.onpointercancel=()=>{stroke=null;refresh()};
 $('[data-do=undo]').onclick=()=>{const i=marks.findLastIndex(m=>m.page===idx);if(i>=0)marks.splice(i,1);refresh()};
 refresh();
 for(const m of marks)m.plot=plot;
 canvas._plot=plot;
 const finish=canvas.onpointerup;
 canvas.onpointerup=e=>{if(stroke)stroke.plot=plot;finish(e)}
}
function overlays(){
 if(active.id==='redact')return marks.map(m=>{let [x,y]=m.pts[0],[a,b]=m.pts.at(-1);return {page:m.page,rect:[Math.min(x,a)/m.w,Math.min(y,b)/m.h,Math.max(x,a)/m.w,Math.max(y,b)/m.h]}}).filter(m=>m.rect[2]>m.rect[0]&&m.rect[3]>m.rect[1]);
 return [...new Set(marks.map(m=>m.page))].map(page=>{
  const layer=document.createElement('canvas'),group=marks.filter(m=>m.page===page);
  layer.width=group[0].w;layer.height=group[0].h;const c=layer.getContext('2d');
  for(const m of group)m.plot(c,m);
  return {page,image:layer.toDataURL()}
 })
}
$('#task').onclick=e=>{
 if(editor)return;
 const b=e.target.closest('[data-do]');if(!b||busy)return;
 const i=+b.dataset.i;
 switch(b.dataset.do){
  case 'choose':$('#pick').click();break;
  case 'reset':render();break;
  case 'remove':if(!multiple()&&order.length===1)return message(mainT('请保留至少一页','Keep at least one page.'));(multiple()?files:order).splice(i,1);paint();break;
  case 'left':move(i,i-1);break;
  case 'right':move(i,i+1);break;
  case 'turn':order[i].angle=(order[i].angle+90)%360;paint();break;
  case 'prev':showPage(current-1);break;
  case 'next':showPage(current+1);break
 }
};
async function reviewMath(){
 if(busy)return;
 if(!files.length)return fail(mainT('请先选择一份 PDF。','Choose a PDF first.'));
 const v=version,box=$('#review'),form=$('#settings'),opts=Object.fromEntries(new FormData(form));
 if($('#proof'))opts.edits=Object.fromEntries($$('#proof textarea').map(el=>[el.dataset.key,el.value]));
 busy=true;$('#error').hidden=true;$('#run').disabled=true;form.inert=true;
 box.textContent=mainT('正在识别，请稍候…','Recognizing equations…');box.insertAdjacentHTML('afterend','<div class="progress" id="progress"></div>');
 try{
  const results=await (await request('review',[files[0].file],opts)).json();
  if(v!==version)return;
  $('#proof')?.remove();
  if(!results.length)return fail(mainT('未识别出公式。请尝试较高的检测灵敏度或更换页码。','No equations found. Increase the detection sensitivity or try different pages.'));
  $('#work').insertAdjacentHTML('afterend','<div class="panel" id="proof"><h3>'+mainT('校对公式 · ','Review equations · ')+results.length+mainT(' 条','')+'</h3><p class="muted">'+mainT('对照原式修改下方源码，再点击右侧导出。修改处理设置会重置校对内容。','Compare the LaTeX with the original equations, correct the source and export. Changing settings resets your corrections.')+'</p>'+
   results.map((r,i)=>'<label class="proofrow"><b>'+pageLabel(r.page)+mainT(' · 公式 ',' · Equation ')+(r.number?'('+escapeHTML(r.number)+')':(i+1))+'</b><img src="data:image/png;base64,'+r.image+'" alt="'+mainT('原始公式','Original equation')+'"><textarea spellcheck="false" data-key="'+escapeHTML(r.key)+'">'+escapeHTML(r.code)+'</textarea></label>').join('')+'</div>');
  $('#proof').scrollIntoView({block:'start'})
 }catch(e){if(v===version)fail(e.message)}
 finally{if(v===version){busy=false;form.inert=false;$('#run').disabled=false;$('#progress')?.remove();box.innerHTML=icon('scan-line')+mainT('重新识别公式','Scan Again');ui()}}
}
// The same local DOCX supplies both downloads, keeping the equations in sync.
async function runTex(v,source,mode){
 const form=$('#settings'),panel=$('.tex-source-panel'),runButton=$('#run');
 const stem=source.name.replace(/\.[^.]+$/,'')||'Equation';
 const showWord=mode!=='pdf',showPdf=mode!=='word';
 const status=text=>{$('#tex-status').textContent=text;runButton.textContent=text};
 busy=true;form.inert=panel.inert=true;runButton.disabled=true;$('#error').hidden=true;
 if(resultURL){URL.revokeObjectURL(resultURL);resultURL=null}
 form.insertAdjacentHTML('beforeend','<div id="processing"><div class="progress"></div><p class="muted" role="status" id="tex-status"></p></div>');
 status(mainT('正在生成 Word 文档…','Creating Word document…'));
 let word,pdf;
 try{
  const result=await request('tex',[source],{});
  word=await result.blob();
  if(v!==version)return;
  if(showPdf){
   status(mainT('正在用 Word 导出 PDF…','Exporting PDF with Word…'));
   const docx=new File([word],stem+'.docx',{type:'application/vnd.openxmlformats-officedocument.wordprocessingml.document'});
   const converted=await request('docx',[docx],{});
   pdf=await converted.blob();
   if(v!==version)return
  }
  const links=[];
  const download=(id,url,ext,format,size)=>'<a class="primary" id="'+id+'" href="'+url+'" download="'+escapeHTML(stem+'.'+ext)+'">'+icon('download')+mainT('下载 ','Download ')+format+' · '+asSize(size)+'</a>';
  if(showWord){
   resultURL=URL.createObjectURL(word);
   links.push(download('save',resultURL,'docx','Word',word.size))
  }
  if(showPdf){
   texPDFURL=URL.createObjectURL(pdf);
   links.push(download(showWord?'save-pdf':'save',texPDFURL,'pdf','PDF',pdf.size))
  }
  recent=['tex',...recent.filter(s=>s!=='tex')].slice(0,18);localStorage.recent=JSON.stringify(recent);
  const title=mode==='both'?mainT('Word 和 PDF 已就绪','Word and PDF are ready'):mainT('处理完成','Your download is ready');
  const detail=mode==='both'
   ?mainT('两个文件将分别下载。如果浏览器只下载了一个文件，请使用下方按钮下载另一份。','The files download separately. If your browser saves only one, use the buttons below to get the other.')
   :escapeHTML(stem+(showPdf?'.pdf':'.docx'));
  $('.workspace').innerHTML='<div class="panel success tex-result">'+icon('circle-check')+'<h2>'+title+'</h2><p class="muted">'+detail+'</p><div class="actions">'+links.join('')+button('reset',mainT('继续处理','Start Over'),'refresh-cw')+'<a class="minor" href="#home">'+mainT('返回工具箱','Back to Tools')+'</a></div></div>';
  ui();$('#save').click();$('#save-pdf')?.click();window.scrollTo(0,0)
 }catch(e){
  if(v!==version)return;
  if(word&&showPdf){
   fail(mainT('Word 文档已生成，但 PDF 导出失败。请检查本机 Microsoft Word 是否可用。','The Word file is ready, but PDF export failed. Check that Microsoft Word is installed and available.')+' '+e.message);
   resultURL=URL.createObjectURL(word);
   $('#error').insertAdjacentHTML('beforeend','<a class="minor" id="save" href="'+resultURL+'" download="'+escapeHTML(stem+'.docx')+'">'+icon('download')+mainT('下载 Word 文档','Download Word file')+'</a>')
  }else fail(e.message);
  form.inert=panel.inert=false;runButton.disabled=false;$('#processing')?.remove();updateTexOutput()
 }finally{if(v===version)busy=false}
}
async function run(){
 if(busy)return;
 const v=version,id=active.id,opts=Object.fromEntries(new FormData($('#settings'))),uploads=files.map(x=>x.file);
 if(id==='tex'){
  const source=opts.source?.trim()?new File([opts.source],mainT('公式.tex','Equation.tex')):uploads[0];
  if(!source)return fail(mainT('请选择文件，或粘贴 LaTeX 源码。','Choose a file or paste your LaTeX source.'));
  return runTex(v,source,opts.texOutput)
 }
 if(!uploads.length){fail(mainT('请先选择文件。','Choose a file first.'));return}
 if(opts.layout==='original')delete opts.bundle;
 if(id==='watermark'&&$('#wm').files.length)uploads.push($('#wm').files[0]);
 if(id==='protect'&&opts.confirm!==opts.key)return fail(mainT('两次密码不一致。','The passwords do not match.'));
 if($('#proof'))opts.edits=Object.fromEntries($$('#proof textarea').map(el=>[el.dataset.key,el.value]));
 if(id==='organize')opts.order=order;
 if(drawing())opts.marks=overlays();
 if(id==='forms'){
  opts.fields={};
  for(const f of fields){const el=$('[name=f'+f.id+']');if(el)opts.fields[f.id]=el.type==='checkbox'?(el.checked?f.on:'Off'):el.value}
 }
 busy=true;$('#error').hidden=true;$('#proof')?.setAttribute('inert','');
 $('#settings').inert=true;$('#run').disabled=true;$('#run').textContent=mainT('本机处理中…','Processing locally…');$('#work').classList.add('locked');$('#settings').insertAdjacentHTML('beforeend','<div id="processing"><div class="progress"></div><p class="muted">'+(browserMode?mainT('请保持页面打开，文件正在浏览器内处理。','Keep this tab open while your browser processes the file.'):mainT('请保持页面打开。处理长文档与识别公式可能需要几分钟。','Keep this tab open. Long documents and equation recognition can take a few minutes.'))+'</p></div>');
 try{
  const res=await request(id,uploads,opts),blob=await res.blob();if(v!==version)return;
  const name=uploads[0].name.replace(/\.[^.]+$/,'')+'_'+(opts.bundle==='both'?mainT('Word和Excel','Word-and-Excel'):active.title.replaceAll(' ',mainEnglish?'-':'').replaceAll('/','-'))+'.'+res.headers.get('x-extension');
  const original=uploads.reduce((n,f)=>n+f.size,0);
  resultURL=URL.createObjectURL(blob);
  recent=[id,...recent.filter(x=>x!==id)].slice(0,18);localStorage.recent=JSON.stringify(recent);
  const reduction=Math.round(100*(1-blob.size/original));
  const desc=id==='compress'?asSize(original)+' → '+asSize(blob.size)+' · '+mainT('减少 '+reduction+'%',reduction>0?reduction+'% smaller':reduction<0?-reduction+'% larger':'Same size'):asSize(blob.size);
  $('.workspace').innerHTML='<div class="panel success" style="grid-column:1/-1">'+icon('circle-check')+'<h2>'+mainT('处理完成','Your download is ready')+'</h2><p class="muted" style="overflow-wrap:anywhere">'+escapeHTML(name)+' · '+desc+'</p><div class="actions"><a class="primary" id="save" href="'+resultURL+'" download="'+escapeHTML(name)+'">'+icon('download')+mainT('再次下载','Download Again')+'</a>'+button('reset',mainT('继续处理','Start Over'),'refresh-cw')+'<a class="minor" href="#home">'+mainT('返回工具箱','Back to Tools')+'</a></div></div>';
  ui();$('#save').click();window.scrollTo(0,0)
 }catch(e){if(v===version){fail(e.message);$('#proof')?.removeAttribute('inert');$('#work').classList.remove('locked');$('#settings').inert=false;$('#run').disabled=false;$('#run').textContent=active.action;$('#processing')?.remove()}}
 finally{if(v===version)busy=false}
}
render();
async function heartbeat(){
 try{
  const reply=await fetch('/ping');
  if(reply.ok&&reply.headers.get('X-PaperFish-Version')!=='7'){
   const warning=document.createElement('p');
   warning.className='panel';
   warning.innerHTML=mainT('当前为旧服务。<a href="http://127.0.0.1:18744/#edit">打开新版编辑器</a>，或双击「启动纸鱼 PDF.cmd」。','This service is out of date. <a href="http://127.0.0.1:18744/#edit">Open the latest editor</a> or double-click the PaperFish launcher.');warning.classList.add('pf-old');
   document.body.prepend(warning);
   clearInterval(heartbeatId);
  }
 }catch{}
}
const heartbeatId=browserMode?null:setInterval(heartbeat,60000);
if(!browserMode)heartbeat();
