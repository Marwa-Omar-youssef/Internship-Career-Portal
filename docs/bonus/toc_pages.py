"""toc_pages.py doc.docx doc.pdf -> JSON {toc entry text: page number}.

Finds, for each static TOC line ("1.2 Scope<TAB>3"), the first page after the TOC
whose text contains that heading at the start of a line."""
import json
import re
import sys

import docx
from pypdf import PdfReader

entries = [p.text.split('\t')[0].strip() for p in docx.Document(sys.argv[1]).paragraphs
           if '\t' in p.text and re.search(r'\t\s*\d+\s*$', p.text)]
pages = [page.extract_text() or '' for page in PdfReader(sys.argv[2]).pages]
start = next(i for i, t in enumerate(pages) if 'Table of Contents' in t) + 1
norm = lambda s: re.sub(r'\s+', ' ', s).strip()
result, last = {}, start
for entry in entries:
    for i in range(last, len(pages)):
        if any(norm(line).startswith(norm(entry)) for line in pages[i].splitlines()):
            result[entry] = i + 1; last = i; break
missing = [e for e in entries if e not in result]
if missing:
    print('TOC entries not found: ' + ', '.join(missing), file=sys.stderr)
print(json.dumps(result, ensure_ascii=False, indent=1))
