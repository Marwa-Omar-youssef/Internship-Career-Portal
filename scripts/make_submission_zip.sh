#!/bin/sh
# Build the Phase 5 submission ZIP from the main branch exactly as committed.
#
#   scripts/make_submission_zip.sh [zip-name-without-.zip] [branch]
#
# git archive packs only tracked files of that commit, so .env, .venv,
# __pycache__, uploads/ and other local files can never end up in the ZIP.
# docs/bonus/ (Bonus Report, SRS v2.0, Design v2.0) is left out: the course
# requires bonus reports and v2 documents to be submitted only in the Bonus ZIP
# (scripts/make_bonus_zip.sh).
# Run it after the final version has been merged into main and pushed.
set -eu

NAME="${1:-Team_202401652_Phase5}"
BRANCH="${2:-main}"
cd "$(git rev-parse --show-toplevel)"

git fetch --quiet origin "$BRANCH"
LOCAL=$(git rev-parse "$BRANCH")
REMOTE=$(git rev-parse "origin/$BRANCH")
if [ "$LOCAL" != "$REMOTE" ]; then
  echo "Local $BRANCH ($LOCAL) differs from origin/$BRANCH ($REMOTE). Pull or push first." >&2
  exit 1
fi
git cat-file -e "$BRANCH:FinalReport.pdf" 2>/dev/null || { echo "FinalReport.pdf is not committed on $BRANCH." >&2; exit 1; }

EXCLUDE=docs/bonus
git archive --format=zip --prefix="$NAME/" -o "$NAME.zip" "$BRANCH" -- . ":(exclude)$EXCLUDE"

# Verify: the ZIP lists exactly the files tracked on the branch.
git ls-tree -r --name-only "$BRANCH" | grep -v "^$EXCLUDE/" | sed "s|^|$NAME/|" | sort > "$NAME.expected.txt"
unzip -Z1 "$NAME.zip" | grep -v '/$' | sort > "$NAME.actual.txt"
if diff -q "$NAME.expected.txt" "$NAME.actual.txt" >/dev/null; then
  echo "OK: $NAME.zip matches $BRANCH at $LOCAL, without $EXCLUDE/ ($(wc -l < "$NAME.actual.txt" | tr -d ' ') files)."
  rm -f "$NAME.expected.txt" "$NAME.actual.txt"
else
  echo "MISMATCH between $NAME.zip and $BRANCH; see $NAME.expected.txt / $NAME.actual.txt" >&2
  exit 1
fi
if unzip -Z1 "$NAME.zip" | grep -E '(^|/)\.env$|__pycache__|\.venv/' ; then
  echo "Unexpected local files in the ZIP." >&2; exit 1
fi
