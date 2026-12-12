"""Integration tests for offline browser rendering. Run with the project venv."""
import http.server
import os
from pathlib import Path
import sys
import threading
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pymupdf as fitz
from browser_pdf import html_to_pdf
from engine import InputError


def document(source, **options):
    doc = fitz.open(stream=html_to_pdf(source.encode("utf-8"), options), filetype="pdf")
    return doc, "".join(p.get_text() for p in doc)


class BrowserPrintTest(unittest.TestCase):
    def test_short_async_canvas_and_text(self):
        doc, text = document("""<!doctype html><html><head><title>Offline</title>
        <style>.panel {padding:12px;color:navy;}</style></head>
        <body><div class=panel>中文示例 <output role=status>Loading</output></div>
        <canvas width=240 height=160></canvas>
        <script>
        setTimeout(() => {
            const ctx = document.querySelector('canvas').getContext('2d');
            ctx.fillStyle='orange'; ctx.fillRect(0,0,240,160);
            document.querySelector('output').value='Finished';
        },2200)
        </script></body></html>""")
        self.assertEqual(len(doc), 1)
        self.assertIn("中文示例", text)
        self.assertIn("Finished", text)
        self.assertNotIn("Loading", text)
        self.assertTrue(doc[0].rect.width > doc[0].rect.height)
        # Edge can optimize a flat canvas into a solid PDF fill instead of an image.
        pix = doc[0].get_pixmap()
        self.assertEqual(pix.pixel(40, 80), (255, 165, 0))

    def test_long_document_breaks(self):
        body = "".join(f"<p>Paragraph {n:03}</p>" for n in range(140))
        doc, text = document(f"<!doctype html><style>p{{font-size:16px}}</style>{body}")
        self.assertGreaterEqual(len(doc), 3)
        for i in range(140):
            self.assertEqual(text.count(f"Paragraph {i:03}"), 1)
        self.assertTrue(all(p.rect.height > p.rect.width for p in doc))
        self.assertAlmostEqual(doc[0].rect.width, 595, delta=2)
        full, all_text = document(body, html_layout="screen")
        self.assertEqual(len(full), 1)
        self.assertIn("Paragraph 139", all_text)
        self.assertGreater(full[0].rect.height, 2000)
        landscape, _ = document("wide", html_layout="landscape")
        self.assertAlmostEqual(landscape[0].rect.width, 842, delta=2)

    def test_canvas_with_no_status_event(self):
        doc, _ = document("""<!doctype html><canvas width=180 height=120></canvas>
        <script>
        setTimeout(() => {
          const pen = document.querySelector("canvas").getContext("2d");
          pen.fillStyle = "red";
          pen.fillRect(0,0,180,120);
        }, 2700)
        </script>""")
        self.assertEqual(doc[0].get_pixmap().pixel(48, 45), (255, 0, 0))

    def test_no_network_or_file_access(self):
        hits = []

        class LocalSite(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                hits.append(self.path)
                self.send_error(404)

        with http.server.HTTPServer(("127.0.0.1", 0), LocalSite) as httpd:
            thread = threading.Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            try:
                address = f"http://127.0.0.1:{httpd.server_port}/"
                local_asset = Path(__file__).resolve().as_uri()
                _, text = document(f"""<!doctype html><body>
                    <output role="status">Loading</output>
                    <img src="{address}test.png">
                    <script>
                    Promise.allSettled([fetch('{address}'), fetch('{local_asset}')]).then(
                      arr=>document.querySelector('output').value=arr.map(a=>a.status).join(','));
                    </script></body>""")
                self.assertIn("rejected,rejected", text)
                self.assertEqual(hits, [])
            finally:
                httpd.shutdown()
                thread.join()

    def test_bad_options(self):
        with self.assertRaises(InputError):
            html_to_pdf(b"<b>test</b>", {"html_wait": "nan"})
        with self.assertRaises(InputError):
            html_to_pdf(b"<b>test</b>", {"html_layout": "bad"})

    @unittest.skipUnless(os.environ.get("PAPERFISH_TEST_PAGE"), "Optional offline simulation")
    def test_simulation_page(self):
        src = Path(os.environ["PAPERFISH_TEST_PAGE"])
        data = html_to_pdf(src.read_bytes(), {})
        doc = fitz.open(stream=data, filetype="pdf")
        self.assertEqual(len(doc), 1)
        self.assertGreaterEqual(len(doc[0].get_images()), 3)
        text=doc[0].get_text()
        self.assertIn("光屏强度", text)
        self.assertIn("2.00 m", text)
        self.assertIn("7 cm", text)
        self.assertNotIn("正在初始化", text)
        self.assertNotIn("正在计算", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
