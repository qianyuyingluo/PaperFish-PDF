<p align="center">
  <img src="docs/images/banner.svg" width="100%" alt="PaperFish PDF · PDF tools for your browser and Windows">
</p>

<p align="center">
  <strong><a href="https://qianyuyingluo.github.io/PaperFish-PDF/">Open the web app ↗</a></strong>
  &nbsp; · &nbsp; <a href="#desktop">Install on Windows</a>
  &nbsp; · &nbsp; <a href="#research">Research tools</a>
  &nbsp; · &nbsp; <a href="使用说明.md">简体中文</a>
</p>

**PaperFish PDF** runs on your device. Use the browser edition for quick page edits, or run the Windows app to move images, edit text and turn equations from papers into native Word math. Both interfaces support English and Simplified Chinese.

[![An optical field image selected in the PaperFish editor, with resize handles and a size and position panel](docs/images/image-editor.png)](docs/images/image-editor.png)

<p align="center"><em>Windows editor · Drag a figure into place, resize it with the corner handles or enter an exact width in points.</em></p>

## Try it in your browser

[**Open Merge PDF**](https://qianyuyingluo.github.io/PaperFish-PDF/#merge) and choose **Try two sample PDFs**. Drag a thumbnail to change the order, then select **Merge PDFs** to download the result. No account or installation is required.

| Page tools | Conversion | Layout |
| --- | --- | --- |
| [Merge](https://qianyuyingluo.github.io/PaperFish-PDF/#merge) · [Split](https://qianyuyingluo.github.io/PaperFish-PDF/#split) · [Organize](https://qianyuyingluo.github.io/PaperFish-PDF/#organize) | [Images to PDF](https://qianyuyingluo.github.io/PaperFish-PDF/#images) · [PDF to images](https://qianyuyingluo.github.io/PaperFish-PDF/#toimg) | [Crop](https://qianyuyingluo.github.io/PaperFish-PDF/#crop) |
| [Extract](https://qianyuyingluo.github.io/PaperFish-PDF/#extract) · [Delete](https://qianyuyingluo.github.io/PaperFish-PDF/#delete) · [Rotate](https://qianyuyingluo.github.io/PaperFish-PDF/#rotate) | [Extract text](https://qianyuyingluo.github.io/PaperFish-PDF/#text) · [Scans to A4](https://qianyuyingluo.github.io/PaperFish-PDF/#scan) | [Add page numbers](https://qianyuyingluo.github.io/PaperFish-PDF/#numbers) |

| [![Two sample PDFs ready to merge](docs/images/merge.png)](https://qianyuyingluo.github.io/PaperFish-PDF/#merge) | [![A three-page document with the second page rotated](docs/images/organize.png)](https://qianyuyingluo.github.io/PaperFish-PDF/#organize) |
| :---: | :---: |
| Reorder files before merging | Rotate a single page |

The [12 browser tools](docs/images/browser.png) use PDF.js, pdf-lib and fflate. GitHub Pages serves the app, fonts and demo files. Your browser reads and processes the documents you select. Large files can exceed the memory available in a browser tab.

<a id="research"></a>
## From a paper to editable equations

The Windows app has **36 tools**. Its research mode detects columns, tables and expressions, then lets you review the LaTeX beside a crop of each equation before exporting.

[![Reviewing three optical vortex equations alongside editable LaTeX in PaperFish](docs/images/equations.png)](docs/images/equations.png)

| Output | What you can edit |
| --- | --- |
| **Word** | Reflowed paragraphs, tables and supported equations as native Office Math objects. |
| **Excel** | Table cells on individual sheets, plus LaTeX text, source page numbers and equation images. The LaTeX stays editable as text. |
| **LaTeX and Markdown** | Export recognized equations or recover text and expressions for notes. You can also start from a `.tex` file and generate Word or PDF. |

**Try a complete example** with the [sample paper](示例/测试论文.pdf). Compare the [Word output](示例/原生公式与表格.docx) and [Excel workbook](示例/表格与公式源码.xlsx), or open the [optics example](web/equations.tex) in **LaTeX to Word or PDF**. These are synthetic examples. Check subscripts, limits and table boundaries against the source, especially on scans and multi-column pages.

## Edit the page

| [![A selected report title with the text properties panel](docs/images/text-editor.png)](docs/images/text-editor.png) | [![A hiking guide annotated with the pen tool](docs/images/annotate.png)](docs/images/annotate.png) |
| :---: | :---: |
| Double-click a title and adjust its type | Mark up a page with the pen |

Open **Edit PDF → Try a sample** in the [Windows toolbox](docs/images/toolbox.png). Move a picture, change a text block or add a note. Press `Ctrl+S` to download a copy. PaperFish can reopen supported edits on that copy. Some scans and complex layouts have no separate text objects to select.

<a id="desktop"></a>
## Install on Windows

Use **64-bit Python 3.12** and PowerShell. From a clean checkout, install the dependencies once.

```powershell
git clone https://github.com/qianyuyingluo/PaperFish-PDF.git
cd PaperFish-PDF
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

The app opens [127.0.0.1:18744](http://127.0.0.1:18744/). For later launches, double-click **Start PaperFish PDF.cmd**. Use `app.py --no-browser` for a background server or set `PAPERFISH_PORT` to change the port.

### Optional features

Run these commands from the project folder. Downloads require an internet connection during setup. The model files and desktop software are separate from this repository.

| Feature | What to install |
| --- | --- |
| Equation recognition and research exports | Run `.\.venv\Scripts\python.exe models.py` to download the Pix2Text detection and recognition models. Restart PaperFish, then choose **PDF to Word → Research → Review Equations**. |
| English ↔ Chinese translation and extractive summaries | Run `.\.venv\Scripts\python.exe extras.py` for the translation and MiniLM models. |
| HTML to PDF | Install Microsoft Edge or Chrome. Use a self-contained HTML file with embedded assets. The output captures a static view of the rendered page. |
| Office or LaTeX to PDF | Install the corresponding desktop Office app. LaTeX to PDF uses Word. LaTeX to DOCX uses the bundled Pandoc dependency. |
| PDF/A | Set `PAPERFISH_GS` to your Ghostscript installation folder containing `bin/gswin64c.exe`, `lib` and `iccprofiles`. A local `models/gs` folder also works. Validate the result before archiving. |

> [!NOTE]
> Keep the original, especially when working with signatures, forms or bookmarks. Cropping only changes the visible area. For sensitive content, use the desktop redaction tool and verify the saved file. Open only trusted Office and HTML documents.

## Development

The Python app serves `web/` on the loopback interface. The static build shares the same UI and selects browser implementations at build time. With Node.js 24, run `npm ci --omit=optional --ignore-scripts` and `npm run build`. Serve the generated `dist/` directory over HTTP or HTTPS. The [test guide](tests/README.md) covers browser downloads, Python tests and desktop conversions.

PaperFish uses [Lucide](web/lucide.LICENSE), PyMuPDF, Pandoc, Pix2Text, RapidOCR, PDF.js, pdf-lib and fflate, among other dependencies. Third-party software, fonts and model weights retain their respective licenses.
