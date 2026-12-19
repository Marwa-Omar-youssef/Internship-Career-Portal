#!/bin/sh
# Rebuild FinalReport.pdf from docs/final_report/FinalReport.html and check it.
#
#   sh scripts/build_final_report.sh            # draft: build and list what is still open
#   sh scripts/build_final_report.sh --final    # also fail if any TEAM TO box or "Pending"/"not yet run" is left
#
# Needs Google Chrome (macOS path below, or set CHROME) and Python with pypdf (in requirements.txt).
set -eu
cd "$(git rev-parse --show-toplevel)"
CHROME="${CHROME:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"
PY="${PYTHON:-python3}"
SRC=docs/final_report/FinalReport.html

"$CHROME" --headless --no-pdf-header-footer --print-to-pdf=FinalReport.pdf "$SRC" 2>/dev/null
PAGES=$("$PY" -c "from pypdf import PdfReader; print(len(PdfReader('FinalReport.pdf').pages))")
echo "FinalReport.pdf rebuilt: $PAGES pages (the course asks for about 5-8)."

OPEN=$(grep -n -E "TEAM TO (WRITE|ADD)|Pending sessions|not yet run|Partly met" "$SRC" | grep -v "Boxes marked" | sed 's/<[^>]*>//g' | cut -c1-140 || true)
if [ -n "$OPEN" ]; then
  echo "Still open in $SRC (line: text):"
  echo "$OPEN"
  if [ "${1:-}" = "--final" ]; then echo "Not final: complete the items above first." >&2; exit 1; fi
else
  echo "No TEAM TO boxes or pending results left."
fi
