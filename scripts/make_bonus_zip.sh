#!/bin/sh
# Build the separate Bonus ZIP for the dedicated Moodle Bonus assignment:
#   CSAI203_Bonus_<TeamID>_<RepresentativeID>.zip
#     CSAI203_BonusReport_<TeamID>_<RepresentativeID>.pdf
#     CSAI203_SRS_v2_<TeamID>_<RepresentativeID>.pdf
#     CSAI203_Design_v2_<TeamID>_<RepresentativeID>.pdf
#     code/   the complete repository at <branch> (source, tests/, CI workflow, docs)
#
#   scripts/make_bonus_zip.sh <TeamID> [RepresentativeID] [branch]
#
# Run it after all bonus branches are merged into main and pushed, and after the
# team has completed the Bonus Report and rebuilt its PDF.
set -eu
TEAM="${1:?usage: make_bonus_zip.sh <TeamID> [RepresentativeID] [branch]}"
REP="${2:-202401652}"
BRANCH="${3:-main}"
cd "$(git rev-parse --show-toplevel)"

git fetch --quiet origin "$BRANCH"
LOCAL=$(git rev-parse "$BRANCH"); REMOTE=$(git rev-parse "origin/$BRANCH")
[ "$LOCAL" = "$REMOTE" ] || { echo "Local $BRANCH differs from origin/$BRANCH. Pull or push first." >&2; exit 1; }

NAME="CSAI203_Bonus_${TEAM}_${REP}"
WORK=$(mktemp -d); trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/$NAME"
copy_pdf() {   # repository path -> name in the ZIP
  git cat-file -e "$BRANCH:$1" 2>/dev/null || { echo "$1 is not committed on $BRANCH." >&2; exit 1; }
  git show "$BRANCH:$1" > "$WORK/$NAME/$2"
}
copy_pdf docs/bonus/report/CSAI203_BonusReport_Team_202401652.pdf "CSAI203_BonusReport_${TEAM}_${REP}.pdf"
copy_pdf docs/bonus/srs_v2/CSAI203_SRS_v2_Team_202401652.pdf       "CSAI203_SRS_v2_${TEAM}_${REP}.pdf"
copy_pdf docs/bonus/design_v2/CSAI203_Design_v2_Team_202401652.pdf "CSAI203_Design_v2_${TEAM}_${REP}.pdf"
if git show "$BRANCH:docs/bonus/report/BonusReport.html" | grep -q "TEAM TO "; then
  echo "Warning: the Bonus Report still has TEAM TO WRITE / TEAM TO ADD boxes." >&2
fi

git archive --format=tar --prefix="code/" "$BRANCH" | tar -x -C "$WORK/$NAME"
rm -f "$NAME.zip"
(cd "$WORK" && zip -qr - "$NAME") > "$NAME.zip"
if unzip -Z1 "$NAME.zip" | grep -E '(^|/)\.env$|__pycache__|\.venv/'; then
  echo "Unexpected local files in the ZIP." >&2; exit 1
fi
echo "OK: $NAME.zip built from $BRANCH at $LOCAL ($(unzip -Z1 "$NAME.zip" | grep -vc '/$') files)."
