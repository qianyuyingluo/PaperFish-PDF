// Only the static build loads this adapter. Keep routing separate from the FastAPI client.
(() => {
  'use strict';
  const { t } = window.PFLocale;
  const ids = [
    'merge', 'split', 'organize', 'extract', 'images', 'toimg', 'rotate', 'delete',
    'crop', 'numbers', 'text', 'scan'
  ];
  function configure(tools, cats) {
    const entries = ids.map(id => tools.find(tool => tool.id === id));
    tools.splice(0, tools.length, ...entries);
    cats.splice(3, cats.length - 3, t('页面布局', 'Page layout'));
    for (const tool of tools) {
      if (['numbers', 'crop'].includes(tool.id)) tool.cat = 3;
      if (tool.id === 'text') {
        tool.cat = 2;
        tool.desc = t('将 PDF 中可选的文字保存为 TXT 文件', 'Save selectable text as a TXT file.');
      }
    }
    document.querySelector('#search').placeholder = t('搜索工具，如合并、拆分、旋转', 'Search tools, e.g. Merge PDF');
    document.querySelector('.intro p').textContent = t(
      '直接在浏览器里处理 PDF，文件留在你的设备上。',
      'Work on PDFs in your browser. Your files stay on your device.'
    );
    document.querySelector('.local span').textContent = t('浏览器内处理', 'In your browser');
  }
  function settings(id) {
    const form = document.getElementById('settings');
    if (id === 'toimg') form.querySelector('option[value="embedded"]').remove();
    const note = form.querySelector('.note');
    if (id === 'scan') note.textContent = t('按当前顺序将照片放入 A4 页面。文字识别需使用本地版。', 'Put each photo on an A4 page. Text recognition is available in the desktop app.');
    if (id === 'text') note.textContent = t('提取文字层。扫描页请使用本地版 OCR。', 'Extract selectable text. Use desktop OCR for scanned pages.');
    if (id === 'crop') note.textContent = t('裁剪只会改变可见区域，原始内容仍然保留。', 'Cropping changes the visible area. The original page content remains in the file.');
  }

  function sample(work, id, add, fail) {
    const button = document.createElement('button');
    button.className = 'minor';
    button.type = 'button';
    button.id = 'try-demo';
    button.textContent = id === 'merge' ? t('试用两份示例 PDF', 'Try two sample PDFs') :
      ['scan','images'].includes(id) ? t('试用示例图片', 'Try sample images') : t('试用三页示例 PDF', 'Try a three-page sample');
    button.onclick = async () => {
      button.disabled = true;
      const names = id === 'merge' ? ['Wavefront.pdf','Highlands.pdf'] :
        ['scan','images'].includes(id) ? ['Wavefront.jpg','Highlands.jpg'] : ['Fieldnotes.pdf'];
      try {
        const samples = await Promise.all(names.map(async name => {
          const res = await fetch('./samples/' + name, {mode:'same-origin'});
          if (!res.ok) throw new Error();
          const blob = await res.blob();
          return new File([blob], name, {type:blob.type});
        }));
        if (button.isConnected) await add(samples);
      } catch {
        if (button.isConnected) fail(t('无法加载示例，请重试。', 'Could not load the sample. Try again.'));
      } finally {
        button.disabled = false;
      }
    };
    work.append(button);
  }

  async function request(id, files, options) {
    if (id === 'preview') {
      const info = await window.PaperFishPreview(id, files, options);
      return {json: async () => info};
    }
    if (!ids.includes(id)) throw new Error(t('请使用本地版。','Use the desktop app for this tool.'));
    const convert = ['text','toimg'].includes(id) ? window.PaperFishPreview : window.PaperFishOps;
    const {bytes, ext} = await convert(id, files, options);
    const mime = {pdf:'application/pdf', zip:'application/zip', jpg:'image/jpeg', png:'image/png', txt:'text/plain;charset=utf-8'};
    return new Response(bytes, {headers: {'X-Extension':ext, 'Content-Type':mime[ext]}});
  }

  window.PaperFishBrowser = Object.freeze({configure, settings, sample, request});
})();
