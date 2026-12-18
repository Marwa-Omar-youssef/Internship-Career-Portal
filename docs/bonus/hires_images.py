"""hires_images.py doc.pdf -> replace the diagrams Word downsampled with the full-resolution PNGs.

Word's PDF export stores pictures at about 150 dpi, which makes the small text of the class
diagram unreadable. Each image in the PDF is compared with the PNGs in diagrams/ (same aspect
ratio and nearly the same pixels after scaling); a match is swapped for the original PNG in place,
so the page layout does not change. Needs PyMuPDF and Pillow.
"""
import io
import sys
from pathlib import Path

import pymupdf
from PIL import Image, ImageChops, ImageStat

DIAGRAMS = Path(__file__).resolve().parent / 'diagrams'
pdf_path = sys.argv[1]
doc = pymupdf.open(pdf_path)
candidates = {png: Image.open(png).convert('L') for png in sorted(DIAGRAMS.glob('*.png'))}
replaced = []
for page in doc:
    for info in page.get_images(full=True):
        xref, width, height = info[0], info[2], info[3]
        if xref in [x for x, _ in replaced]:
            continue
        embedded = Image.open(io.BytesIO(doc.extract_image(xref)['image'])).convert('L')
        best = None
        for png, full in candidates.items():
            if abs(full.width / full.height - width / height) > 0.01:
                continue
            diff = ImageStat.Stat(ImageChops.difference(full.resize(embedded.size), embedded)).mean[0]
            if diff < 12 and (best is None or diff < best[1]):
                best = (png, diff)
        if best:
            page.replace_image(xref, filename=str(best[0]))
            replaced.append((xref, best[0].name))
tmp = pdf_path + '.tmp'
doc.save(tmp, garbage=3, deflate=True)
doc.close()
Path(tmp).replace(pdf_path)
for _, name in replaced:
    print('full resolution:', name)
