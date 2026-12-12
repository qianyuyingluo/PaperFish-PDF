'use strict';
(() => {
  const vendor = new URL('./vendor/', document.baseURI).href;
  const t = (zh, en) => window.PFLocale?.t(zh, en) ?? en;
  const tooLarge = () => Error(t('浏览器内存有限，请分批导出或降低分辨率。', 'Export fewer pages at a time or lower the resolution to save browser memory.'));

  // Match engine.pages, including reversed ranges and repeated pages.
  function pageNumbers(spec, count) {
    const range = String(spec || '').replace(/\s+/g, '').replace(/，/g, ',').replace(/–/g, '-');
    const numbers = [];
    for (const part of (range || '1-' + count).split(',')) {
      if (!/^\d{1,8}(-\d{1,8})?$/.test(part)) {
        throw Error(t('页码格式示例 1,3-5,8', 'Enter page numbers such as 1,3-5,8.'));
      }
      const [a, b = a] = part.split('-').map(Number);
      if (Math.min(a, b) < 1 || Math.max(a, b) > count) {
        throw Error(t('页码超出范围，文件共 ' + count + ' 页。', 'Page out of range. This PDF has ' + count + ' pages.'));
      }
      if (numbers.length + Math.abs(a - b) + 1 > 65535) throw tooLarge();
      const step = a <= b ? 1 : -1;
      for (let i = a; i !== b + step; i += step) numbers.push(i);
    }
    return numbers;
  }

  async function render(page, dpi, edge, format) {
    const {width, height} = page.getViewport({scale: 1});
    const scale = Math.min(dpi / 72, edge / Math.max(width, height));
    const viewport = page.getViewport({scale});
    const w = Math.ceil(viewport.width), h = Math.ceil(viewport.height);
    if (!(w > 0 && h > 0) || w * h > 32 * 1024 * 1024) throw tooLarge();
    const canvas = document.createElement('canvas');
    try {
      canvas.width = w;
      canvas.height = h;
      const canvasContext = canvas.getContext('2d', {alpha: false});
      if (!canvasContext) throw tooLarge();
      await page.render({canvasContext, viewport, background: '#fff'}).promise;
      if (format === 'preview') {
        const img = canvas.toDataURL('image/jpeg', 0.83).split(',')[1];
        if (!img) throw tooLarge();
        return {n: page.pageNumber - 1, w: width, h: height, img};
      }
      const mime = format === 'jpg' ? 'image/jpeg' : 'image/png';
      const blob = await new Promise(resolve => canvas.toBlob(resolve, mime, 0.92));
      if (!blob) throw tooLarge();
      return new Uint8Array(await blob.arrayBuffer());
    } finally {
      canvas.width = canvas.height = 0;
    }
  }

  async function preview(doc, options) {
    const start = Math.max(0, Math.trunc(options.from) || 0);
    const end = Math.min(doc.numPages, start + Math.min(48, Math.trunc(options.limit ?? 1)));
    const edge = Math.max(1, Math.min(1600, Math.trunc(options.edge) || 260));
    const pages = [];
    for (let n = start; n < end; n++) {
      const page = await doc.getPage(n + 1);
      try {
        pages.push(await render(page, 200, edge, 'preview'));
      } finally {
        page.cleanup();
      }
    }
    return {count: doc.numPages, pages};
  }

  async function images(doc, numbers, options) {
    const ext = options.format ?? 'jpg', dpi = Number(options.dpi ?? 150);
    if (!['jpg', 'png'].includes(ext)) {
      throw Error(t('网页版支持整页 JPG 和 PNG，提取独立原图请使用本地版。', 'Choose full-page JPG or PNG. Use the desktop version to extract embedded images.'));
    }
    if (!Number.isFinite(dpi) || dpi <= 0) throw Error(t('分辨率有误。', 'Choose a valid resolution.'));
    const files = {};
    let size = 0;
    for (const [index, number] of numbers.entries()) {
      const page = await doc.getPage(number);
      try {
        const bytes = await render(page, dpi, 7000, ext);
        if (numbers.length === 1) return {bytes, ext};
        size += bytes.byteLength;
        if (size > 160 * 1024 * 1024) throw tooLarge();
        files[String(index + 1).padStart(3, '0') + '_page_' + number + '.' + ext] = bytes;
      } finally {
        page.cleanup();
      }
    }
    // JPEG and PNG already compress their pixels.
    return {bytes: window.fflate.zipSync(files, {level: 0}), ext: 'zip'};
  }

  async function text(doc, numbers) {
    const sections = [];
    let length = 0;
    for (const number of numbers) {
      const page = await doc.getPage(number);
      try {
        const {items} = await page.getTextContent();
        const content = items.map(item => (item.str ?? '') + (item.hasEOL ? '\n' : '')).join('').trimEnd();
        length += content.length;
        if (length > 32 * 1024 * 1024) throw tooLarge();
        sections.push(content);
      } finally {
        page.cleanup();
      }
    }
    if (!sections.some(s => s.trim())) {
      throw Error(t('没有找到可选文字，请用本地版 OCR 识别扫描件。', 'No selectable text found. Use desktop OCR for scanned pages.'));
    }
    return {bytes: new TextEncoder().encode('\uFEFF' + sections.join('\n\n')), ext: 'txt'};
  }

  window.PaperFishPreview = async (id, uploads, options = {}) => {
    if (!uploads?.[0]) throw Error(t('请选择一个 PDF 文件。', 'Choose a PDF file.'));
    if (!['preview', 'toimg', 'text'].includes(id) || options.edit || options.forms) {
      throw Error(t('请使用本地版处理此操作。', 'Use the desktop version for this operation.'));
    }
    const pdfjs = await import(vendor + 'pdf.mjs');
    pdfjs.GlobalWorkerOptions.workerSrc = vendor + 'pdf.worker.mjs';
    const task = pdfjs.getDocument({
      data: new Uint8Array(await uploads[0].arrayBuffer()),
      password: options.password || undefined,
      cMapUrl: vendor + 'cmaps/', cMapPacked: true,
      standardFontDataUrl: vendor + 'standard_fonts/',
      wasmUrl: vendor + 'wasm/',
      isEvalSupported: false
    });
    try {
      const doc = await task.promise;
      if (!doc.numPages) throw Error(t('PDF 中没有页面。', 'The PDF has no pages.'));
      if (id === 'preview') return await preview(doc, options);
      const numbers = pageNumbers(options.pages, doc.numPages);
      if (id === 'text') return await text(doc, numbers);
      return await images(doc, numbers, options);
    } catch (error) {
      if (error.name === 'PasswordException') {
        throw Error(t('文件已加密，请先在本地版中解密。', 'This PDF is password protected. Unlock it in the desktop version first.'));
      }
      if (error.name === 'InvalidPDFException') {
        throw Error(t('无法打开 PDF，请检查文件是否损坏。', 'Cannot open this PDF. Check whether the file is damaged.'));
      }
      throw error;
    } finally {
      await task.destroy();
    }
  };
})();
