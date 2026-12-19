#!/bin/sh
# Rebuild a v2 document: generate the .docx, export it to PDF with Microsoft Word (macOS),
# read the page of every TOC heading from the PDF, regenerate with those page numbers, export again,
# then put the full-resolution diagrams back into the PDF (Word downsamples pictures).
#
#   PYTHON=<python with python-docx, pypdf, PyMuPDF and Pillow> sh docs/bonus/build_docs.sh srs|design <original .docx>
set -eu
KIND="$1"; SRC="$2"; PY="${PYTHON:-python3}"
HERE="$(cd "$(dirname "$0")" && pwd)"
case "$KIND" in
  srs)    DIR="$HERE/srs_v2";    NAME=CSAI203_SRS_v2_Team05_202401652 ;;
  design) DIR="$HERE/design_v2"; NAME=CSAI203_Design_v2_Team05_202401652 ;;
  *) echo "usage: build_docs.sh srs|design original.docx" >&2; exit 1 ;;
esac
WORK="$HOME/Library/Containers/com.microsoft.Word/Data/icp_convert"   # a folder Word may write to
mkdir -p "$WORK"
export_pdf() {
  # a fresh file name each time, so Word never reuses a copy it still has open
  STAMP="$NAME-$(date +%s)-$$"
  cp "$DIR/$NAME.docx" "$WORK/$STAMP.docx"
  osascript "$HERE/word2pdf.applescript" "$WORK/$STAMP.docx" "$WORK/$STAMP.pdf" || true
  test -s "$WORK/$STAMP.pdf" || { echo "Word did not export $STAMP.pdf" >&2; exit 1; }
  cp "$WORK/$STAMP.pdf" "$WORK/$NAME.pdf"
}
"$PY" "$DIR/make_${KIND}_v2.py" "$SRC" "$DIR/$NAME.docx"
export_pdf
"$PY" "$HERE/toc_pages.py" "$DIR/$NAME.docx" "$WORK/$NAME.pdf" > "$WORK/toc.json"
"$PY" "$DIR/make_${KIND}_v2.py" "$SRC" "$DIR/$NAME.docx" "$WORK/toc.json"
export_pdf
cp "$WORK/$NAME.pdf" "$DIR/$NAME.pdf"
"$PY" "$HERE/hires_images.py" "$DIR/$NAME.pdf"
echo "built $DIR/$NAME.pdf"
