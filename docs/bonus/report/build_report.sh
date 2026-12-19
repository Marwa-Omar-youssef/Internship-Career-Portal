#!/bin/sh
# Rebuild CSAI203_BonusReport_Team05_202401652.pdf from BonusReport.html and check it.
#
#   sh docs/bonus/report/build_report.sh            # draft: build and list what is still open
#   sh docs/bonus/report/build_report.sh --final    # also fail if any TEAM TO box is left
#
# If docs/bonus/report/ci_coverage.png exists (a real screenshot of the GitHub Actions job
# summary, "Unit and route tests" on main), it replaces the "TEAM TO ADD" screenshot box.
# Needs Google Chrome (macOS path below, or set CHROME) and Python with pypdf.
set -eu
cd "$(git rev-parse --show-toplevel)/docs/bonus/report"
CHROME="${CHROME:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"
PY="${PYTHON:-python3}"
PDF=CSAI203_BonusReport_Team05_202401652.pdf

if [ -f ci_coverage.png ]; then
  "$PY" - <<'PYEOF'
import re
from pathlib import Path
page = Path('BonusReport.html')
html = page.read_text(encoding='utf-8')
figure = ('<figure class="shot"><img src="ci_coverage.png" style="width:100%;border:1px solid #999">'
          '<figcaption>GitHub Actions job summary of the CI run on <code>main</code>: pytest-cov '
          'coverage of controllers and repositories (job "Unit and route tests").</figcaption></figure>')
new, count = re.subn(r'<div class="shotbox">.*?</div></div>', figure, html, count=1, flags=re.S)
if count:
    page.write_text(new, encoding='utf-8')
    print('ci_coverage.png placed in Section 5.')
PYEOF
fi

"$CHROME" --headless --no-pdf-header-footer --print-to-pdf="$PDF" BonusReport.html 2>/dev/null
PAGES=$("$PY" -c "from pypdf import PdfReader; print(len(PdfReader('$PDF').pages))")
echo "$PDF rebuilt: $PAGES pages."

OPEN=$(grep -n -E "TEAM TO (WRITE|ADD)" BonusReport.html | grep -v "Boxes marked" | sed 's/<[^>]*>//g' | cut -c1-140 || true)
if [ -n "$OPEN" ]; then
  echo "Still open in docs/bonus/report/BonusReport.html (line: text):"
  echo "$OPEN"
  if [ "${1:-}" = "--final" ]; then echo "Not final: complete the items above first." >&2; exit 1; fi
else
  echo "No TEAM TO boxes left."
fi
