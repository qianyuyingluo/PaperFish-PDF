# Testing PaperFish PDF

Run these commands in PowerShell from the repository root after installing the app in `.venv`. The scripts use generated documents. They write downloads, screenshots and fixtures under `.test-output/`. Repeat runs replace files there.

## Python regression tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v
```

These tests cover layout, formulas, tables, PDF editing and HTML printing. They run without a PaperFish server or Node.js. HTML printing needs Edge, Chrome or Playwright Chromium. The optional simulation check skips unless `PAPERFISH_TEST_PAGE` points to the specific local simulation it expects.

## Browser edition

Install Node.js 24 and Microsoft Edge. Run the checks against the local build in a private browser context. Playwright serves the build from disk without starting a server.

```powershell
npm ci --omit=optional --ignore-scripts
npm run build
npm run test:pages
```

To test a deployment, set `PAPERFISH_PAGES_URL` to its full public URL before running the last command. The suite generates synthetic inputs and verifies page order, rotation, crops, page numbers, text, images and ZIP contents. It fails on unexpected requests, including uploads and calls to the desktop backend.

## Interface tests

Install Node.js and Microsoft Edge. Install the Node dependency once and start PaperFish in one terminal.

```powershell
npm ci --omit=optional --ignore-scripts
.\.venv\Scripts\python.exe app.py --no-browser
```

Use a second terminal for the tests. Each script launches its own headless Edge instance. The default server is `http://127.0.0.1:18744`. If you set `PAPERFISH_PORT` in the server terminal, set `$env:PAPERFISH_URL` to the matching loopback URL here.

```powershell
node tests/locale.cjs
node tests/editor.cjs
node tests/editor_objects.cjs
node tests/editor_media.cjs
```

Run the editor scripts one at a time. They share generated fixtures in `.test-output/editor-test/`. The Chinese editing cases need a local Chinese font.

## Legacy integration checks

These checks use a common set of files in `.test-output/fish/`. Install the two fixture dependencies, generate a three-page paper, a scan and a fillable form, then try the direct Python conversions. These commands work with the server stopped.

```powershell
.\.venv\Scripts\python.exe -m pip install matplotlib reportlab
.\.venv\Scripts\python.exe tests/sample.py
.\.venv\Scripts\python.exe -X utf8 check.py merge extract organize protect unlock
```

For the full browser flow, install the formula models with `.\.venv\Scripts\python.exe models.py` and keep the server from **Interface tests** running. Run both commands in order.

```powershell
node tests/browser.cjs
.\.venv\Scripts\python.exe -X utf8 verify.py
```

The browser script downloads real conversions. The verifier checks native Word equations, Excel table cells, image counts and PDF operations. It also prints the OCR results for visual inspection.

## Optional Microsoft Office checks

These checks launch the local desktop Office apps. Run them with the generated test files only.

| Command | Prerequisites and purpose |
| --- | --- |
| `node tests/tex_output.cjs` | Running server and Word. Checks LaTeX downloads and the DOCX fallback when PDF export fails. |
| `.\.venv\Scripts\python.exe -X utf8 tests/verify_office.py` | Completed browser flow, Word and Excel. Edits copies of the downloaded documents, saves them and verifies the changes on reopening. |
| `.\.venv\Scripts\python.exe -X utf8 check.py word docx` | Generated fixtures, formula models and Word. Builds a DOCX and exports it to `docx.pdf`. |
| `.\.venv\Scripts\python.exe -X utf8 verify.py --office-pdf` | Completed browser flow and `docx.pdf` from the previous row. Also prints the equations detected in the Word-exported PDF. |
