"""Generate a two-page PDF and validate the browser editor's actual exports."""
import json
import math
import sys
from pathlib import Path

import pymupdf as pdf


OUT = Path(__file__).resolve().parents[1] / ".test-output" / "editor-test"
SOURCE = OUT / "source.pdf"
INSERT = OUT / "insert.png"
INK = (0.09, 0.19, 0.26)
ACCENT = (0.02, 0.49, 0.44)


def panel(extra):
    """Distinct 16:9 source and inserted images make duplicates easy to detect."""
    with pdf.open() as doc:
        p = doc.new_page(width=288, height=162)
        p.draw_rect(p.rect, fill=INK if extra else (0.89, 0.96, 0.96), color=None)
        color = (1, 1, 1) if extra else INK
        p.insert_text((18, 28), "INSERTED" if extra else "ORIGINAL",
                      fontname="hebo", fontsize=12, color=color)
        if extra:
            for i in range(3):
                points = [(x, 92 + 37*math.sin((x-18)/23 + i*0.42))
                          for x in range(18, 271)]
                p.draw_polyline(points, color=[(1, 0.65, 0.29), (0.22, 0.75, 0.71), color][i], width=2.5)
        else:
            for i, top in enumerate([103, 65, 85, 47, 71, 53, 82]):
                x = 18 + i*37
                p.draw_rect((x, top, x+27, 140), fill=ACCENT, color=None)
        return p.get_pixmap(matrix=pdf.Matrix(2, 2)).tobytes("png")


def generate():
    OUT.mkdir(exist_ok=True, parents=True)
    INSERT.write_bytes(panel(True))
    with pdf.open() as doc:
        for i, (w, h) in enumerate([(595, 842), (700, 480)]):
            p = doc.new_page(width=w, height=h)
            p.insert_text((42, 52), "Optical network study" if i == 0 else "Control page",
                          fontname="hebo", fontsize=21, color=INK)
            p.insert_text((42, 83), "Baseline measurement" if i == 0 else "Different page dimensions",
                          fontname="helv", fontsize=13, color=ACCENT)
            if i == 0:
                p.insert_image((385, 32, 545, 122), stream=panel(False))
            p.draw_line((42, 146), (w-42, 146), color=ACCENT)
            p.insert_text((42, h-30), f"EDITOR TEST   /   {i+1}", fontsize=9, color=INK)
        doc.save(SOURCE, garbage=4, deflate=True)
    with pdf.open(SOURCE) as doc:
        assert len(doc) == 2
        assert doc[0].search_for("Baseline measurement") and doc[1].search_for("Control page")
        assert len(doc[0].get_image_info()) == 1 and not doc[1].get_image_info()
    print(OUT)


def validate(filename, spec):
    with pdf.open(OUT / filename) as doc:
        assert len(doc) == 2
        p = doc[0]
        assert p.search_for("Optical network study") and p.search_for("Baseline measurement")
        assert doc[1].search_for("Control page")
        assert len(doc[1].search_for(spec["second"])) == 1
        text = p.get_text()
        assert text.count(spec["text"]) == 1, text
        assert spec["old"] not in text and spec["second"] not in text
        spans = [s for b in p.get_text("dict", flags=pdf.TEXTFLAGS_DICT & ~pdf.TEXT_PRESERVE_IMAGES)["blocks"]
                 for line in b.get("lines", []) for s in line["spans"] if spec["text"] in s["text"]]
        assert len(spans) == 1 and abs(spans[0]["size"] - spec["size"]) < 0.2, spans
        rects = [pdf.Rect(i["bbox"]) for i in p.get_image_info()]
        assert len(rects) == 2, rects
        original = next(r for r in rects if abs(r.x0-385) < 0.2)
        assert abs(original.y0-32) < 0.2
        inserted = next(r for r in rects if r != original)
        box = spec["image"]
        for k, v in zip(("x", "y", "width", "height"),
                        (inserted.x0, inserted.y0, inserted.width, inserted.height)):
            assert abs(box[k] - v) < 3, (k, box, inserted)
        for i, page in enumerate(doc):
            page.get_pixmap().save(OUT / f"{Path(filename).stem}-page{i+1}.png")
        print(filename, "verified", spec["text"], inserted)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        generate()
    else:
        validate(sys.argv[1], json.loads(sys.argv[2]))
