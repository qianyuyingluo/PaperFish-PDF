// Display only known, user-facing API errors. Never echo an exception or a file path.
(() => {
  'use strict';
  const fallback = 'PaperFish couldn’t process this file. Check the file and your settings, then try again.';
  const messages = new Map([
    ['请安装 Ghostscript，并将 PAPERFISH_GS 设为包含 bin、lib 和 iccprofiles 的目录。', 'Install Ghostscript and set PAPERFISH_GS to the folder containing bin, lib and iccprofiles.'],
    // Files and pages
    ['请选择内容非空的文件。', 'The selected file is empty. Choose a file with content.'],
    ['处理失败。请检查文件是否完整、格式正确，或换一个文件重试。', 'Check that the file opens normally and is in the right format, then try again.'],
    ['无法打开 PDF，请检查是否损坏或格式有误。', 'This PDF won’t open. Check that the file is a valid, undamaged PDF.'],
    ['文件已加密，请输入正确的原密码，或先用「PDF 解密」。', 'This PDF is encrypted. Enter its current password or use Unlock PDF first.'],
    ['PDF 中没有页面。', 'This PDF has no pages.'],
    ['请至少保留一页。', 'Keep at least one page.'],
    ['请输入页码或页码范围。', 'Enter a page number or range.'],
    ['页码格式示例 1,3-5,8', 'Separate pages with commas and use a hyphen for ranges, as in 1,3-5,8.'],
    ['图片无法读取，请选择 JPG、PNG、WebP 或 BMP。', 'This image won’t open. Choose a JPG, PNG, WebP, or BMP file.'],
    ['请输入水印文字。', 'Enter the watermark text.'],
    ['合并需要至少两个 PDF。', 'Choose at least two PDFs to merge.'],
    ['请选择两个 PDF。', 'Choose exactly two PDFs to compare.'],
    ['不能删除所有页面。', 'You can’t delete every page. Keep at least one.'],
    ['裁剪量超出页面尺寸。', 'The crop margins don’t fit the page. Use smaller, nonnegative values.'],
    ['请设置 1 到 40 字节的密码。', 'Enter a password between 1 and 40 bytes. Some characters take more than one byte.'],
    ['此文件无需打开密码。', 'This PDF opens without a password.'],
    ['没有找到独立的嵌入图片。矢量图请用整页导出。', 'No embedded images found. To capture vector artwork, export the entire page.'],
    ['图片格式有误。', 'Choose JPG or PNG for the exported images.'],
    ['没有找到文本，请用 OCR 识别扫描件。', 'No selectable text found. Run OCR first if this is a scanned document.'],
    ['没有识别到文字。', 'OCR found no text. Try a clearer scan.'],
    ['请先在预览上添加内容。', 'Add a mark to the preview first.'],
    ['没有找到可填写的表单项。', 'No fillable fields found. Use Edit PDF to add text.'],
    ['无法识别该工具。', 'This tool is unavailable. Refresh the page and try again.'],

    // Office, LaTeX and language tools
    ['LaTeX 解析失败，请检查括号、环境和文件编码。', 'Check the LaTeX brackets and environment pairs, then save the file as UTF-8.'],
    ['仅支持新版 Office 文件，请先另存为 DOCX、XLSX 或 PPTX。', 'Save the file as DOCX, XLSX, or PPTX first.'],
    ['请先去除宏、外部数据或嵌入对象。', 'Remove macros, external data connections, and embedded objects before converting.'],
    ['请先移除外部链接资源。', 'Remove links to external resources before converting.'],
    ['Office 导出超时，请检查 Office 是否有待确认的弹窗。', 'Office took too long to export. Check for a dialog waiting for your response.'],
    ['Office 未能导出，请检查对应软件是否可用，文件是否受保护。', 'Office couldn’t export the PDF. Check that the required Office app is installed and the file isn’t protected.'],
    ['归档转换失败。请检查文档和字体。', 'PDF/A conversion failed. Check the document and its fonts.'],
    ['没有识别到公式，请尝试降低检测阈值。', 'No equations found. Increase detection sensitivity and try again.'],
    ['可用于摘要的文字太少。', 'There isn’t enough text to summarize. Try selecting more pages.'],
    ['请选择翻译方向。', 'Choose the source and target languages.'],
    ['没有识别到可处理的文字。', 'No readable text found. Try another page or run OCR first.'],

    // Offline HTML rendering
    ['请选择有效的页面布局，额外等待时间为 0 至 30 秒。', 'Choose a page layout and set the extra wait time to 0–30 seconds.'],
    ['网页渲染超时。请检查脚本是否能完成运行，或减小文档大小。', 'The page took too long to render. Check that its scripts finish running or try a smaller file.'],
    ['浏览器未能导出网页，请检查文件或本机 Edge 安装。', 'The browser couldn’t export the page. Check the HTML file and your Edge installation.'],
    ['网页未渲染出内容。请使用包含所需脚本和资源的完整 HTML 文件。', 'The page rendered blank. Use a self-contained HTML file with all scripts and resources embedded.'],
    ['网页仍在加载或计算，请检查其离线运行情况后重试。', 'The page is still loading or running calculations. Check that it works offline, then try again.'],
    ['无法启动浏览器。请安装或修复 Microsoft Edge 或 Google Chrome。', 'The browser won’t start. Install or repair Microsoft Edge or Google Chrome.'],
    ['页面太长或太宽，无法导出单页 PDF。请选择 A4 分页。', 'The page is too large for a single PDF page. Choose an A4 layout to split it across pages.'],
    ['浏览器加载超时。请检查网页能否在离线环境打开。', 'The page took too long to load. Check that it opens offline.'],
    ['浏览器渲染失败。请使用可独立运行且不跳转的 HTML 文件。', 'Rendering failed. Use a self-contained HTML file that doesn’t redirect to another page.'],
    ['缺少网页渲染组件，请在项目环境安装 Playwright。', 'HTML rendering requires Playwright. Install it in the PaperFish Python environment.'],

    // PDF editor
    ['无法读取编辑内容，请重新保存。', 'PaperFish couldn’t read your edits. Try saving again.'],
    ['编辑对象的坐标或尺寸无效。', 'An object has an invalid position or size. Move or resize it, then save again.'],
    ['编辑对象无效。', 'An edited object is invalid. Undo the last change and try again.'],
    ['编辑对象编号无效。', 'PaperFish couldn’t identify an object. Undo the last change and try again.'],
    ['无法识别编辑对象。', 'This object type isn’t supported. Undo the last change and try again.'],
    ['图片尺寸无效。', 'Set the image width and height to values greater than zero.'],
    ['颜色无效。', 'Choose a valid color.'],
    ['单个文本框内容过长。', 'A text box can hold up to 200,000 characters. Split the text across multiple boxes.'],
    ['文本换行数据无效。', 'Check the line breaks and limit each text box to 10,000 lines.'],
    ['线条坐标无效。', 'The stroke couldn’t be saved. Undo it and draw it again.'],
    ['请使用 JPG、PNG、WebP 或 BMP 图片。', 'Choose a JPG, PNG, WebP, or BMP image.'],
    ['图片过大，请先压缩到 4800 万像素以内。', 'Resize the image to 48 megapixels or less before adding it.'],
    ['这张图片无法读取，请重新选择。', 'This image won’t open. Choose a different image.'],
    ['页面图层生成失败，请重试。', 'PaperFish couldn’t create the page layer. Try saving again.'],
    ['编辑数据版本不兼容，请刷新后重新打开。', 'The edit data is from an incompatible version. Refresh and reopen the file.'],
    ['请先在预览中编辑内容。', 'Make a change in the preview before saving.'],
    ['编辑页码无效。', 'The edited page is invalid. Check the page number and try again.'],
    ['无法安全地分离这处原文或图片，请撤销此次改动。', 'Editing this text or image could affect nearby content. Undo this change.'],
  ]);

  window.paperFishEnglishError = function (message) {
    if (typeof message !== 'string') return fallback;
    const source = message.trim();
    if (messages.has(source)) return messages.get(source);

    const pages = /^页码超出范围，文件共\s*([1-9]\d{0,9})\s*页。$/.exec(source);
    if (pages) return pages[1] === '1'
      ? 'This PDF has only one page. Enter 1.'
      : 'Page out of range. Enter page numbers from 1 to ' + pages[1] + '.';

    const glyph = /^本机字体不支持字符「(.)」，请更换文字或使用图片。$/su.exec(source);
    if (glyph) {
      const ch = glyph[1];
      const label = /[\p{C}\p{Z}<>&"']/u.test(ch)
        ? 'U+' + ch.codePointAt(0).toString(16).toUpperCase().padStart(4, '0')
        : '“' + ch + '”';
      return 'The available fonts can’t display ' + label + '. Replace the character or insert it as an image.';
    }
    return fallback;
  };
})();
