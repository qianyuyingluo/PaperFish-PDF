// In-browser counterparts of the page and image tools in engine.py.
(() => {
  'use strict';

  const t = (zh, en) => window.PFLocale.t(zh, en);
  class InputError extends Error {}
  function requireInput(ok, zh, en) {
    if (!ok) throw new InputError(t(zh, en));
  }

  // Guard against expanding a short range expression into an enormous array.
  // ZIP creation also keeps the constituent PDFs and the final ZIP in memory.
  const maxPages = 50000;
  const maxBytes = 256 * 1024 * 1024;
  const checkPages = n => requireInput(n <= maxPages,
    '页数过多，请分批处理。', 'Too many pages. Process a smaller batch.');
  const checkBytes = n => requireInput(n <= maxBytes,
    '浏览器单次处理上限为 256 MB，请分批处理。', 'The browser limit is 256 MB. Process a smaller batch.');

  function number(value, min, max, integer = true) {
    const n = Number(value);
    requireInput(String(value).trim() && Number.isFinite(n) && n >= min && n <= max &&
      (!integer || Number.isInteger(n)), '请检查数值设置。', 'Check the numeric settings.');
    return n;
  }

  function pageList(spec, count, required = false) {
    const s = String(spec ?? '').replace(/\s+/g, '').replace(/，/g, ',').replace(/–/g, '-');
    if (!s) {
      requireInput(!required, '请输入页码或页码范围。', 'Enter a page number or range.');
      return Array.from({length: count}, (_, i) => i);
    }
    const list = [];
    for (const part of s.split(',')) {
      requireInput(/^\d{1,8}(-\d{1,8})?$/.test(part),
        '页码格式示例 1,3-5,8', 'Use a page range such as 1,3-5,8.');
      const [first, last = first] = part.split('-').map(Number);
      requireInput(Math.min(first, last) >= 1 && Math.max(first, last) <= count,
        '页码超出范围，文件共 ' + count + ' 页。', 'Page out of range. This PDF has ' + count + ' page(s).');
      checkPages(list.length + Math.abs(last - first) + 1);
      const step = first <= last ? 1 : -1;
      for (let i = first; i !== last + step; i += step) list.push(i - 1);
    }
    return list;
  }

  async function openPDF(file) {
    const lib = window.PDFLib;
    try {
      const pdf = await lib.PDFDocument.load(await file.arrayBuffer(), {
        ignoreEncryption: false, updateMetadata: false
      });
      const count = pdf.getPageCount();
      requireInput(count > 0, 'PDF 中没有页面。', 'The PDF has no pages.');
      checkPages(count);
      return pdf;
    } catch (error) {
      if (error instanceof InputError) throw error;
      if ((lib.EncryptedPDFError && error instanceof lib.EncryptedPDFError) || /encrypted/i.test(error.message)) {
        throw new InputError(t('浏览器版不支持加密文件，请先用本机版解密。',
          'Encrypted PDFs are unsupported here. Unlock the file in the desktop app first.'));
      }
      throw new InputError(t('无法打开 PDF，请检查是否损坏或格式有误。', 'Could not open the PDF. Check the file format or try another copy.'));
    }
  }

  async function exportPDF(doc) {
    requireInput(doc.getPageCount(), '请至少保留一页。', 'Keep at least one page.');
    const bytes = await doc.save({addDefaultPage: false, updateFieldAppearances: false});
    checkBytes(bytes.byteLength);
    return {bytes, ext: 'pdf'};
  }

  function angle(value) {
    const n = Number(value);
    requireInput(Number.isSafeInteger(n) && n % 90 === 0,
      '旋转角度应是 90° 的整数倍。', 'Choose a rotation in 90° steps.');
    return ((n % 360) + 360) % 360;
  }

  function turn(page, delta) {
    page.setRotation(window.PDFLib.degrees(angle(page.getRotation().angle + angle(delta))));
  }

  // Copy pages rather than removing unwanted page-tree entries in place.
  async function append(dst, src, indexes, order) {
    checkPages(dst.getPageCount() + indexes.length);
    const copies = await dst.copyPages(src, indexes);
    copies.forEach((page, i) => {
      if (order) turn(page, order[i].angle ?? 0);
      dst.addPage(page);
    });
  }

  async function split(doc, indexes, options) {
    requireInput(window.fflate?.zipSync, '未加载 ZIP 组件，请刷新重试。', 'ZIP support did not load. Reload the page and try again.');
    const spec = String(options.groups ?? '').trim();
    const groups = [];
    if (spec) {
      let pages = 0;
      for (const item of spec.split(/[,，;；]/)) {
        const group = pageList(item, doc.getPageCount(), true);
        pages += group.length;
        checkPages(pages);
        groups.push(group);
      }
    } else {
      const step = number(options.step ?? 1, 1, 99999);
      for (let i = 0; i < indexes.length; i += step) groups.push(indexes.slice(i, i + step));
    }
    const parts = {};
    let bytes = 0;
    for (const [i, group] of groups.entries()) {
      const part = await window.PDFLib.PDFDocument.create();
      await append(part, doc, group);
      const output = await exportPDF(part);
      bytes += output.bytes.byteLength;
      checkBytes(bytes);
      parts['part_' + String(i + 1).padStart(3, '0') + '.pdf'] = output.bytes;
      if (i % 10 === 9) await new Promise(resolve => setTimeout(resolve, 0));
    }
    return {bytes: window.fflate.zipSync(parts, {level: 1}), ext: 'zip'};
  }

  // Input margins refer to the displayed page. PDF coordinates refer to the
  // original unrotated page, with the origin at the lower left.
  function crop(page, trims) {
    const box = page.getCropBox();
    const q = angle(page.getRotation().angle) / 90;
    const [left, top, right, bottom] = trims.slice(q).concat(trims.slice(0, q));
    const w = box.width - left - right, h = box.height - top - bottom;
    requireInput(w > 0 && h > 0, '裁剪量超出页面尺寸。', 'The crop exceeds the page size.');
    page.setCropBox(box.x + left, box.y + bottom, w, h);
  }

  async function addNumbers(doc, indexes, options) {
    const {StandardFonts, degrees, rgb} = window.PDFLib;
    const font = await doc.embedFont(StandardFonts.Helvetica);
    const start = number(options.start ?? 1, 0, 99999);
    const position = options.position ?? 'bottom';
    const total = options.style === 'total' ? ' / ' + (doc.getPageCount() + start - 1) : '';
    for (const i of indexes) {
      const page = doc.getPage(i);
      const rotation = angle(page.getRotation().angle);
      const {x, y, width: w, height: h} = page.getCropBox();
      const [width, height] = rotation % 180 ? [h, w] : [w, h];
      const text = String(i + start) + total;
      const size = Math.min(12, height * .04, width * .08);
      const space = width - font.widthOfTextAtSize(text, size);
      const u = Math.max(1, position.includes('right') ? space - 22 : space / 2);
      const v = position.includes('top') ? height - size * 1.7 : size * 1.3;
      // Invert /Rotate for the baseline, then rotate the glyphs upright.
      const [dx, dy] = [[u, v], [w - v, u], [w - u, h - v], [v, h - u]][rotation / 90];
      page.drawText(text, {x: x + dx, y: y + dy, font, size, rotate: degrees(rotation), color: rgb(.23, .26, .32)});
    }
  }

  async function readImage(doc, file) {
    const canvas = document.createElement('canvas');
    let bitmap;
    try {
      const head = new Uint8Array(await file.slice(0, 12).arrayBuffer());
      const tag = String.fromCharCode(...head);
      const jpg = tag.startsWith('\xff\xd8\xff');
      requireInput(jpg || tag.startsWith('\x89PNG\r\n\x1a\n') || tag.startsWith('BM') ||
        (tag.startsWith('RIFF') && tag.slice(8) === 'WEBP'),
        '请选择 JPG、PNG、WebP 或 BMP 图片。', 'Choose a JPG, PNG, WebP or BMP image.');
      bitmap = await createImageBitmap(file, {imageOrientation: 'from-image'});
      const {width, height} = bitmap;
      requireInput(width && height && Math.max(width, height) <= 16384 && width * height <= 40000000,
        '图片尺寸过大，请先缩小图片。', 'The image is too large for the browser. Resize it first.');
      canvas.width = width;
      canvas.height = height;
      const ctx = canvas.getContext('2d', {alpha: false});
      ctx.fillStyle = '#fff';
      ctx.fillRect(0, 0, width, height);
      ctx.drawImage(bitmap, 0, 0);
      const blob = await new Promise(resolve => canvas.toBlob(resolve, jpg ? 'image/jpeg' : 'image/png', .98));
      const data = await blob.arrayBuffer();
      return await (blob.type === 'image/jpeg' ? doc.embedJpg(data) : doc.embedPng(data));
    } catch (error) {
      if (error instanceof InputError) throw error;
      throw new InputError(t('图片无法读取，请选择 JPG、PNG、WebP 或 BMP。', 'Could not read the image. Choose a JPG, PNG, WebP or BMP file.'));
    } finally {
      bitmap?.close();
      canvas.width = canvas.height = 0;
    }
  }

  async function images(files, options, scan) {
    const doc = await window.PDFLib.PDFDocument.create();
    const margin = number(options.margin ?? (scan ? 12 : 0), 0, 100);
    for (const file of files) {
      const image = await readImage(doc, file);
      const {width, height} = image;
      const ratio = Math.min(.75, 14000 / Math.max(width, height));
      const [w, h] = scan || options.size === 'a4'
        ? (width <= height ? [595, 842] : [842, 595]) : [width * ratio, height * ratio];
      const m = Math.min(margin, w / 4, h / 4);
      const fit = Math.min((w - 2 * m) / width, (h - 2 * m) / height);
      const dw = width * fit, dh = height * fit;
      doc.addPage([w, h]).drawImage(image, {x: (w - dw) / 2, y: (h - dh) / 2, width: dw, height: dh});
      await image.embed();
    }
    return exportPDF(doc);
  }

  async function run(id, uploads, o) {
    requireInput(window.PDFLib?.PDFDocument, '未加载 PDF 组件，请刷新重试。', 'PDF support did not load. Reload the page and try again.');
    requireInput(uploads.length && uploads.every(file => file.size > 0), '请选择内容非空的文件。', 'Choose a nonempty file.');
    checkBytes(uploads.reduce((sum, file) => sum + file.size, 0));
    checkPages(uploads.length);
    const {PDFDocument} = window.PDFLib;
    if (id === 'images' || id === 'scan') return images(uploads, o, id === 'scan');
    if (id === 'merge') {
      requireInput(uploads.length >= 2, '合并需要至少两个 PDF。', 'Choose at least two PDFs to merge.');
      const out = await PDFDocument.create();
      for (const file of uploads) {
        const src = await openPDF(file);
        await append(out, src, src.getPageIndices());
      }
      return exportPDF(out);
    }

    requireInput(uploads.length === 1, '这个工具每次只处理一个文件。', 'Choose one PDF at a time.');
    const doc = await openPDF(uploads[0]), count = doc.getPageCount();
    let ids = pageList(o.pages, count, id === 'extract' || id === 'delete');
    if (id === 'split') return split(doc, ids, o);
    if (['organize', 'extract', 'delete'].includes(id)) {
      if (id === 'organize') {
        requireInput(Array.isArray(o.order) && o.order.length, '请至少保留一页。', 'Keep at least one page.');
        ids = o.order.map(item => number(item.n, 0, count - 1));
      } else if (id === 'delete') {
        const remove = new Set(ids);
        ids = doc.getPageIndices().filter(i => !remove.has(i));
        requireInput(ids.length, '不能删除所有页面。', 'You cannot delete every page.');
      }
      const out = await PDFDocument.create();
      await append(out, doc, ids, id === 'organize' ? o.order : null);
      return exportPDF(out);
    }
    if (id === 'rotate') {
      for (const i of ids) turn(doc.getPage(i), o.angle ?? 90);
    } else if (id === 'crop') {
      const trims = ['left', 'top', 'right', 'bottom'].map(k => number(o[k] ?? 5, 0, 1000, false) * 72 / 25.4);
      for (const i of ids) crop(doc.getPage(i), trims);
    } else if (id === 'numbers') {
      await addNumbers(doc, ids, o);
    } else {
      throw new InputError(t('请在本机版中使用此工具。', 'Use the desktop app for this tool.'));
    }
    return exportPDF(doc);
  }

  window.PaperFishOps = async (id, uploads, options = {}) => {
    try {
      return await run(id, uploads, options);
    } catch (error) {
      if (error instanceof InputError) throw error;
      throw new Error(t('浏览器处理失败。请检查文件或分批重试。', 'The browser could not process the file. Check the input or try a smaller batch.'));
    }
  };
})();
