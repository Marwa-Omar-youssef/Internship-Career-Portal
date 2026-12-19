"""Build SRS v2.0 (Bonus 2, Requirements Evolution) from a copy of the Phase 2 SRS.

    python make_srs_v2.py <original SRS .docx> <output .docx> [toc_pages.json]

The original SRS is only read, never changed. v2.0 adds, highlighted in yellow:
FR-21 to FR-25 (3.1), use case diagrams Figures 5 and 6 (3.2.1), IEEE use case
descriptions UC-13 to UC-17 (3.2.2), a revision history and the new data constraints.
toc_pages.json (optional) maps TOC entry text to page number, taken from the exported PDF.
"""
import copy
import json
import sys
from pathlib import Path

import docx
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from docx_helpers import clone, insert_after, keep_full_resolution_pictures, replace_in_run, shade  # noqa: E402

HERE = Path(__file__).resolve().parent
DIAGRAMS = HERE.parent / 'diagrams'

SRC, OUT = sys.argv[1], sys.argv[2]
TOC_PAGES = json.loads(Path(sys.argv[3]).read_text()) if len(sys.argv) > 3 else {}
d = docx.Document(SRC)


def find(prefix, style=None):
    for p in d.paragraphs:
        if (style is None or p.style.name == style) and p.text.strip().startswith(prefix):
            return p
    raise SystemExit(f'not found: {prefix}')


def new_list_numbering(template_num_id):
    """A new w:num that restarts at 1 and uses the same list definition as template_num_id."""
    numbering = d.part.numbering_part.element
    tpl = next(n for n in numbering.findall(qn('w:num')) if n.get(qn('w:numId')) == str(template_num_id))
    new_id = max(int(n.get(qn('w:numId'))) for n in numbering.findall(qn('w:num'))) + 1
    num = OxmlElement('w:num'); num.set(qn('w:numId'), str(new_id))
    absn = OxmlElement('w:abstractNumId'); absn.set(qn('w:val'), tpl.find(qn('w:abstractNumId')).get(qn('w:val')))
    num.append(absn)
    ovr = OxmlElement('w:lvlOverride'); ovr.set(qn('w:ilvl'), '0')
    start = OxmlElement('w:startOverride'); start.set(qn('w:val'), '1'); ovr.append(start); num.append(ovr)
    numbering.append(num)
    return new_id


def set_num(el, num_id):
    el.find('.//' + qn('w:numId')).set(qn('w:val'), str(num_id))


# ------------------------------------------------------------------ cover
cover_title = find('Software Requirements Specification (SRS)')
cover_title._p.getparent().replace(cover_title._p, clone(cover_title, 'Software Requirements Specification (SRS) – Version 2.0 (Requirements Evolution)'))
team_p = find('Team Number:')
team_p._p.getparent().replace(team_p._p, clone(team_p, 'Team Number: 05'))
date_p = find('30 October 2026')
date_p._p.getparent().replace(date_p._p, clone(date_p, 'Version 2.0: 19 December 2026 (Version 1.0: 30 October 2026)'))
email_p = find('[s-marwa.youssef@zewailcity.edu.eg]')          # editorial: no brackets around the address
for r in email_p.runs:
    if r.text in ('[', ']'):
        r.text = ''

# ------------------------------------------------------------------ revision history (after the TOC entries)
last_toc = find('4.2 Appendix B: Glossary', style='Normal')
rev_heading = clone(find('Table of Contents'), 'Revision History')
rev_table_tpl = d.tables[3]._tbl        # 3-column table (Class / Purpose / Main Attributes)
rev_tbl = copy.deepcopy(rev_table_tpl)
rows = rev_tbl.findall(qn('w:tr'))
for tr in rows[2:]:
    rev_tbl.remove(tr)
table = docx.table.Table(rev_tbl, d._body)
REV = [('Version', 'Date', 'Changes'),
       ('1.0', '30 October 2026', 'Phase 2 baseline: FR-01 to FR-20, UC-01 to UC-12.'),
       ('2.0', '19 December 2026', 'Added FR-21 to FR-25, Figures 5 and 6, UC-13 to UC-17 and new data constraints; '
        'updated Sections 1.1, 1.5 and 2.2 (all highlighted in yellow). Editorial: Section 2.7 grammar, Figure 1 caption, '
        'cover e-mail format.')]
table.rows[0]._tr  # header row is kept as a template
data_tpl = copy.deepcopy(rows[1])
rev_tbl.remove(rows[1])
for i, values in enumerate(REV):
    tr = rows[0] if i == 0 else copy.deepcopy(data_tpl)
    if i:
        rev_tbl.append(tr)
    for tc, value in zip(tr.findall(qn('w:tc')), values):
        ps = tc.findall(qn('w:p'))
        for extra in ps[1:]:
            tc.remove(extra)
        p = docx.text.paragraph.Paragraph(ps[0], None)
        tc.replace(ps[0], clone(p, [(value, i == 0)]))
insert_after(last_toc._p, [rev_heading, rev_tbl])

# ------------------------------------------------------------------ 1.1 purpose / 2.2 functions
purpose = find('This Software Requirements Specification (SRS) describes')
replace_in_run(purpose, 'Portal (ICP), version 1.0, shall do', 'Portal (ICP), version 2.0, shall do')
overview = find('Section 2 gives the overall description of the product')
replace_in_run(overview, 'twenty functional requirements,',
               'twenty-five functional requirements (FR-01 to FR-25, of which FR-21 to FR-25 were added in version 2.0),')
replace_in_run(find('A brief user guide explain'), 'user guide explain the', 'user guide explains the', highlight=False)
figure1 = find('Figure 1: User Acco')
replace_in_run(figure1, 'Figure 1: User Acco', 'Figure 1: User Accounts', highlight=False)
uc_desc_heading = next(p for p in d.paragraphs if p.text.strip() == '3.2.2 Use Case Descriptions' and p.style.name != 'Normal')
def add_paragraph_flag(paragraph, tag, after=(qn('w:pStyle'),)):
    """Add an on/off paragraph property (keepNext, pageBreakBefore) in schema order."""
    ppr = paragraph._p.get_or_add_pPr()
    if ppr.find(qn(tag)) is not None:
        return
    leading = [c for c in ppr if c.tag in after]
    (leading[-1].addnext if leading else lambda el: ppr.insert(0, el))(OxmlElement(tag))


# It was stranded at the foot of a page.
add_paragraph_flag(uc_desc_heading, 'w:pageBreakBefore', after=(qn('w:pStyle'), qn('w:keepNext'), qn('w:keepLines')))
# The captions of Figures 1 to 3 sat at the foot of a page with their diagram on the next one (as in v1.0):
# keep each caption with its diagram.
for number in (1, 2, 3):
    add_paragraph_flag(find(f'Figure {number}:'), 'w:keepNext')
for heading in ('3.2 Use Case Model', '3.2.1 Use Case Diagrams'):   # and the headings above Figure 1 with it
    add_paragraph_flag(next(p for p in d.paragraphs if p.text.strip() == heading and p.style.name != 'Normal'), 'w:keepNext')
insert_after(purpose._p, [shade(clone(purpose, 'Version 2.0 of this SRS simulates post-release evolution of the portal: it adds five '
    'functional requirements (FR-21 to FR-25), bringing the total to 25, together with two additional use case diagrams '
    '(Figures 5 and 6) and their IEEE use case descriptions (UC-13 to UC-17). The new requirements extend existing '
    'features and stay within the scope in Section 1.2: they add no administrator role, AI recommendation, email or SMS '
    'notification, or external integration.'))])
notif_fn = find('In-App Notifications:')
insert_after(notif_fn._p, [shade(clone(notif_fn, [('Version 2.0 additions: ', True),
    ('sorting opportunities by skill match, marking all notifications as read, closing-soon reminders for saved '
     'opportunities, duplicating listings, and exporting applicants as CSV.', False)]))])

# ------------------------------------------------------------------ 3.1 FR-21 .. FR-25
fr_heading = find('FR-20:', style='Heading 3')
fr_body = find('Students shall be able to open an opportunity and view its full description')
FRS = [
    ('FR-21: Sort Opportunities by Skill Match',
     'Students shall be able to sort the published opportunity listings by skill match. For each listing, the system shall '
     'calculate the percentage of its required skill tags that the Student has recorded, using the same rule as FR-16, '
     'order the listings from the highest to the lowest percentage, and show the percentage on each listing. Listings with '
     'equal percentages shall be ordered by the nearest application deadline. Listings that specify no required skills shall '
     'be shown last without a percentage. The ordering is rule-based; it is not an AI recommendation.'),
    ('FR-22: Mark All Notifications as Read',
     'Students and Recruiters shall be able to mark all of their unread in-app notifications as read in a single action. '
     'The notifications page shall show how many notifications are unread, and the Student dashboard shall show the same '
     'count. The action shall change only the current user\'s own notifications.'),
    ('FR-23: Closing-Soon Reminders for Saved Opportunities',
     'The Favorites page shall show, in a separate "Closing soon" section, each saved opportunity that is still published, '
     'whose application deadline falls within the next 7 days (today included), and to which the Student has not yet '
     'applied, ordered by the nearest deadline. The reminder is shown in the portal only; no email or SMS is sent.'),
    ('FR-24: Duplicate Opportunity Listing',
     'Recruiters shall be able to duplicate one of their own listings, in any status, as a new Draft listing. The copy shall '
     'keep the description, requirements, opportunity type, location, work mode, duration, and required skill tags, shall be '
     'titled "Copy of <original title>", and shall open for editing. If the original deadline has passed, the copy\'s '
     'deadline shall be set to the current date so that the Recruiter sets a new one before publishing. The original listing '
     'and its applications shall not change. A Recruiter cannot duplicate another Recruiter\'s listing.'),
    ('FR-25: Export Applicants as CSV',
     'Recruiters shall be able to download the applicants of one of their own listings as a CSV file containing, for each '
     'application, the applicant\'s name, email address, university, major, application status, review group, and '
     'submission date. Private evaluation notes and résumé files shall not be exported. Values that a spreadsheet could '
     'run as a formula shall be written as plain text. A Recruiter cannot export the applicants of another Recruiter\'s listing.'),
]
new_els = []
for title, body in FRS:
    new_els += [shade(clone(fr_heading, title + '  [New in v2.0]')), shade(clone(fr_body, body))]
insert_after(fr_body._p, new_els)

# ------------------------------------------------------------------ 3.2.1 Figures 5 and 6
fig_caption = find('Figure 3:')
fig3_scope = find('Diagram scope: Covers managing opportunity listings')
picture_p = fig_caption._p.getnext()
figs = []
for number, file, title, scope in [
    (5, 'fig5_student_usecases_v2.png', 'Figure 5: Student Use Cases Added in Version 2.0',
     'Diagram scope: Covers sorting opportunities by skill match (UC-13, FR-21), which extends Browse and Search '
     'Opportunities and includes Calculate Skill Match (shared with Analyze Skill Gaps, FR-16); closing-soon reminders '
     '(UC-15, FR-23), which extend Save or Remove Favorites; and marking all notifications as read (UC-14, FR-22), which '
     'extends View Notifications.'),
    (6, 'fig6_recruiter_usecases_v2.png', 'Figure 6: Recruiter Use Cases Added in Version 2.0',
     'Diagram scope: Covers duplicating a listing as a draft (UC-16, FR-24), which extends Manage Opportunity Listings; '
     'exporting applicants as CSV (UC-17, FR-25), which extends Review Applicants; both include Verify Listing Ownership. '
     'Marking all notifications as read (UC-14, FR-22) is available to Recruiters as well.'),
]:
    cap = shade(clone(fig_caption, [(title, True)]))
    pic = copy.deepcopy(picture_p)
    for child in list(pic):
        if child.tag != qn('w:pPr'):
            pic.remove(child)
    para = docx.text.paragraph.Paragraph(pic, fig_caption._parent)
    para.add_run().add_picture(str(DIAGRAMS / file), width=Inches(6.2))
    cap.find(qn('w:pPr')).insert(0, OxmlElement('w:keepNext'))
    label, rest = scope.split(':', 1)
    figs += [cap, pic, clone(fig3_scope, [(label + ':', True), (rest, False)])]
insert_after(fig3_scope._p, figs)

# ------------------------------------------------------------------ 3.2.2 UC-13 .. UC-17
uc_heading = find('UC-12:', style='Heading 3')
field_tpl = find('Description: Allows a Recruiter to record private notes')
mainflow_tpl = find('Main Flow:')
step_tpl = find('The Recruiter opens an application.')
step_num = step_tpl._p.find('.//' + qn('w:numId')).get(qn('w:val'))
USE_CASES = [
    ('UC-13: Sort Opportunities by Skill Match', 'FR-21; Figure 5', 'Student',
     'Lets a Student order the available opportunities by how many of their required skills the Student already has.',
     'The Student is authenticated and is on the opportunities page.',
     'Published listings are displayed in skill-match order, each with its match percentage when it specifies required skills. No data is changed.',
     ['The Student selects "Best skill match" in the sort options, with or without search and filter values.',
      'The system retrieves the published listings that match the search and filters.',
      'The system calculates each listing\'s match percentage from the Student\'s recorded skills (included use case Calculate Skill Match).',
      'The system orders the listings by match percentage, highest first, and by the nearest deadline when percentages are equal.',
      'The system displays the listings with "NN% skill match" on each card.'],
     'If the Student has no recorded skills, every percentage is 0% and the listings are ordered by deadline. Listings with no required skills are shown last without a percentage. If no listings match, the informative message of UC-04 is shown.'),
    ('UC-14: Mark All Notifications as Read', 'FR-22; Figures 5 and 6', 'Student, Recruiter',
     'Lets a user mark every unread notification as read in one action.',
     'The user is authenticated.',
     'All of the user\'s notifications are marked as read, and the unread count shown to the user becomes 0.',
     ['The user opens Notifications; the system shows the notifications and the number of unread ones.',
      'The user selects "Mark all as read".',
      'The system verifies the request (logged-in user and CSRF token).',
      'The system marks all of the user\'s unread notifications as read.',
      'The system shows a confirmation with the number of notifications updated.'],
     'If there are no unread notifications, the system reports that nothing needed changing. Notifications of other users are never changed. A request without a valid CSRF token is rejected.'),
    ('UC-15: View Closing-Soon Reminders', 'FR-23; Figure 5', 'Student',
     'Shows a Student which saved opportunities close within 7 days and have not been applied to yet.',
     'The Student is authenticated and has saved at least one opportunity (UC Save or Remove Favorites).',
     'The closing-soon reminders are displayed. No data is changed.',
     ['The Student opens Favorites.',
      'The system loads the Student\'s saved opportunities and whether the Student has applied to each.',
      'The system selects the saved opportunities that are still published, close within the next 7 days (today included), and have not been applied to.',
      'The system displays them in a "Closing soon" section, nearest deadline first, above the full favorites list.'],
     'If no saved opportunity qualifies, the "Closing soon" section is not shown. Closed, expired, or already-applied opportunities are never listed as closing soon. No email or SMS reminder is sent.'),
    ('UC-16: Duplicate Listing as Draft', 'FR-24; Figure 6', 'Recruiter',
     'Lets a Recruiter reuse one of their listings by copying it as a new draft.',
     'The Recruiter is authenticated and owns at least one listing (any status).',
     'A new Draft listing titled "Copy of <original title>" exists with the same details and required skills; the original listing is unchanged.',
     ['The Recruiter opens My Listings and selects Duplicate on a listing.',
      'The system verifies that the Recruiter owns the listing (included use case Verify Listing Ownership).',
      'The system copies the listing\'s details and required skill tags into a new Draft listing in a single transaction, setting a past deadline to the current date.',
      'The system opens the new draft in the listing form so the Recruiter can edit and later publish it (UC-07).'],
     'If the listing does not exist or belongs to another Recruiter, the system responds with "not found" and creates nothing. If any step fails, the transaction is rolled back and no partial copy is saved.'),
    ('UC-17: Export Applicants as CSV', 'FR-25; Figure 6', 'Recruiter',
     'Lets a Recruiter download the applicants of one of their listings for offline review.',
     'The Recruiter is authenticated and owns the listing.',
     'A CSV file is downloaded. No data is changed.',
     ['The Recruiter opens the applicants board of a listing and selects "Export CSV".',
      'The system verifies that the Recruiter owns the listing (included use case Verify Listing Ownership).',
      'The system builds a CSV file with the name, email address, university, major, status, review group, and submission date of each application.',
      'The system returns the file as a download named after the listing.'],
     'If the listing does not exist or belongs to another Recruiter, the system responds with "not found" and nothing is exported. A listing without applications gives a file with the header row only. Private evaluation notes and résumé files are never included; values that start like a spreadsheet formula are written as plain text.'),
]
uc_els = []
for title, trace, actor, desc, pre, post, flow, alt in USE_CASES:
    uc_els.append(shade(clone(uc_heading, title + '  [New in v2.0]')))
    uc_els.append(clone(field_tpl, [('Related Requirement / Diagram:', True), (' ' + trace, False)]))
    uc_els.append(clone(field_tpl, [('Actors:' if ',' in actor else 'Actor:', True), (' ' + actor, False)]))
    uc_els.append(clone(field_tpl, [('Description:', True), (' ' + desc, False)]))
    uc_els.append(clone(field_tpl, [('Preconditions:', True), (' ' + pre, False)]))
    uc_els.append(clone(field_tpl, [('Postconditions:', True), (' ' + post, False)]))
    uc_els.append(clone(mainflow_tpl, [('Main Flow:', True)]))
    num_id = new_list_numbering(step_num)
    for step in flow:
        el = clone(step_tpl, step); set_num(el, num_id); uc_els.append(el)
    uc_els.append(clone(field_tpl, [('Alternative/Exception Flows:', True), (' ' + alt, False)]))
last_uc12 = find('Alternative/Exception Flows: Unauthorized access is denied, and private evaluation notes')
insert_after(last_uc12._p, uc_els)

# ------------------------------------------------------------------ Appendix A: new data constraints
last_constraint = find('Private evaluation notes shall not be visible to Students')
insert_after(last_constraint._p, [shade(clone(last_constraint, text)) for text in [
    'A duplicated listing is always created as a Draft owned by the same Recruiter, with its own copy of the required skill tags (FR-24).',
    'A CSV export contains only the listed applicant fields of the Recruiter\'s own listing and never private evaluation notes or résumé files (FR-25).',
    'Closing-soon reminders include only published, saved opportunities with a deadline within 7 days that the Student has not applied to (FR-23).',
    'Marking notifications as read never changes another user\'s notifications (FR-22).',
]])

# ------------------------------------------------------------------ drop the two blank trailing pages of v1.0
body = d.element.body
trailing = [el for el in list(body)[-4:] if el.tag == qn('w:p') and not ''.join(el.itertext()).strip()]
for el in trailing[:-1]:
    body.remove(el)
if trailing and trailing[-1].find(qn('w:pPr')) is not None:
    trailing[-1].remove(trailing[-1].find(qn('w:pPr')))
if trailing:
    # Word needs a paragraph after the final (glossary) table; make it about 1 pt high so it
    # does not spill onto a blank last page when the table fills page 28.
    from docx.shared import Pt
    last = docx.text.paragraph.Paragraph(trailing[-1], d._body)
    last.paragraph_format.space_before = Pt(0)
    last.paragraph_format.space_after = Pt(0)
    last.paragraph_format.line_spacing = Pt(1)
    mark = OxmlElement('w:rPr'); size = OxmlElement('w:sz'); size.set(qn('w:val'), '2'); mark.append(size)
    last._p.get_or_add_pPr().append(mark)

# ------------------------------------------------------------------ TOC page numbers (second pass)
if TOC_PAGES:
    for p in d.paragraphs:
        if '\t' in p.text and p.text.split('\t')[0] in TOC_PAGES:
            label = p.text.split('\t')[0]
            # the page number may be split over several runs after the tab: put it in the first, empty the rest
            digit_runs = []
            for r in reversed(p.runs):
                if r.text.strip().isdigit():
                    digit_runs.insert(0, r)
                elif r.text.strip():
                    break
            if digit_runs:
                digit_runs[0].text = str(TOC_PAGES[label])
                for r in digit_runs[1:]:
                    r.text = ''

d.core_properties.title = 'CSAI203 SRS v2.0 – Internship & Career Portal'
keep_full_resolution_pictures(d)
d.save(OUT)
print('saved', OUT)
