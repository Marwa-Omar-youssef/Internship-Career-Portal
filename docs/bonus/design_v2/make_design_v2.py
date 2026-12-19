"""Build Design Document v2.0 (Bonus 2) from a copy of the Phase 3 Design Document.

    python make_design_v2.py <original Design .docx> <output .docx> [toc_pages.json]

The original is only read, never changed. Version 2.0 adds, highlighted in yellow:
- Section 3.4: the refactored Flask architecture and design patterns (bonus 1A-1D), Table 17;
- a Repository row in Table 3 and the repository step in 4.1.4;
- an updated detailed class diagram (Figure 2) showing the patterns and FR-21 to FR-25;
- four new sequence diagrams SD7 to SD10 (Figures 15 to 18) with description tables;
- a revision history. The TOC is a Word field and is refreshed when the PDF is exported.
(The third argument is accepted for the shared build script and not needed here.)
"""
import copy
import sys
from pathlib import Path

import docx
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches
from docx.text.paragraph import Paragraph

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from docx_helpers import clone, insert_after, keep_full_resolution_pictures, replace_in_run, shade  # noqa: E402

DIAGRAMS = Path(__file__).resolve().parent.parent / 'diagrams'
SRC, OUT = sys.argv[1], sys.argv[2]
d = docx.Document(SRC)
NEW = '  [New in v2.0]'
# Keep references to the original tables now: inserting the revision history and Table 17 shifts d.tables.
ARCH_TABLE = d.tables[0]    # Table 1: Components of the system architecture
MVC_TABLE = d.tables[2]     # Table 3: Mapping of project components to the MVC layers
# The implementation and the updated class diagram (Figure 2) have 11 controllers, 18 views and 13 models.
CONTROLLERS = ('AuthController, ProfileController, StudentController, RecruiterController, ListingController, '
               'OpportunityController, ApplicationController, ApplicantController, InterviewController, '
               'NotificationController, SkillGapController')
VIEWS = ('LoginView, RegisterView, StudentDashboardView, StudentProfileView, OpportunityListView, OpportunityDetailsView, '
         'FavoritesView, SkillGapView, ApplyConfirmView, MyApplicationsView, RecruiterDashboardView, CompanyProfileView, '
         'ListingListView, ListingFormView, ApplicantsBoardView, ApplicationReviewView, InterviewFormView, NotificationsView')


def find(prefix, style=None):
    for p in d.paragraphs:
        if (style is None or p.style.name == style) and p.text.strip().startswith(prefix):
            return p
    raise SystemExit(f'not found: {prefix}')


def fill_cell(tc, lines, bold=False):
    """Replace a table cell's text with one paragraph per line, keeping the first paragraph's format."""
    ps = tc.findall(qn('w:p'))
    template = Paragraph(ps[0], None)
    for p in ps:
        tc.remove(p)
    for line in lines if isinstance(lines, list) else [lines]:
        tc.append(clone(template, [(line, bold)]))


def table_from(template_tbl, rows, header_bold=True):
    """Copy a table and fill it: row 0 from the template's header row, the rest from its row 1."""
    tbl = copy.deepcopy(template_tbl)
    trs = tbl.findall(qn('w:tr'))
    head, body_tpl = trs[0], trs[1]
    for tr in trs[1:]:
        tbl.remove(tr)
    for i, values in enumerate(rows):
        tr = head if i == 0 else copy.deepcopy(body_tpl)
        if i:
            tbl.append(tr)
        for tc, value in zip(tr.findall(qn('w:tc')), values):
            fill_cell(tc, value, bold=(i == 0 and header_bold))
    return tbl


def picture_into(p_el, image, width=None, height=None):
    """Remove a paragraph's runs (and any old picture) and put a new picture in it."""
    for child in list(p_el):
        if child.tag != qn('w:pPr'):
            p_el.remove(child)
    Paragraph(p_el, d.paragraphs[0]._parent).add_run().add_picture(
        str(DIAGRAMS / image), **({'width': Inches(width)} if width else {'height': Inches(height)}))


# ------------------------------------------------------------------ cover and revision history
cover = find('Phase 3: Design Document')
cover._p.getparent().replace(cover._p, clone(cover, [('Design Document – Version 2.0', True)]))
cover = find('Design Document – Version 2.0')
insert_after(cover._p, [clone(cover, [('Requirements evolution and refactored Flask architecture – 19 December 2026', False)])])

members = find('Team members (name and ID):')
members._p.addprevious(clone(members, 'Team Number: 05'))

# Official course cover page: university and school lines, and the representative's contact
# (the same address as on the SRS, the Final Report and the Bonus Report covers).
university = find('Zewail City')
term = find('Fall 2026')
university._p.getparent().replace(university._p, clone(university, 'Zewail City of Science, Technology and Innovation'))
university = find('Zewail City of Science, Technology and Innovation')
insert_after(university._p, [clone(term, 'University of Science and Technology'),
                             clone(term, 'School of Computational Sciences and Artificial Intelligence')])
last_member = find('Marwa Omar Youssef – 202401652')
contact = [clone(members, 'Representative Contact info:'), clone(members, 's-marwa.youssef@zewailcity.edu.eg')]
for el in contact:                       # clones of 'Team members' carry no section break
    ppr = el.find(qn('w:pPr'))
    if ppr is not None and ppr.find(qn('w:sectPr')) is not None:
        ppr.remove(ppr.find(qn('w:sectPr')))
insert_after(last_member._p, contact)
# The last member line ends the cover's section: move that section break to the new last line,
# so the contact lines stay on the cover page.
section_break = last_member._p.pPr.find(qn('w:sectPr'))
contact[-1].find(qn('w:pPr')).append(section_break)
from docx.shared import Pt  # noqa: E402
for r in find('Requirements evolution and refactored Flask architecture').runs:   # subtitle, not a second title
    r.font.size = Pt(14)

toc_title = find('Table of Contents')
toc_sdt = toc_title._p.getnext()
rev = table_from(d.tables[2]._tbl, [
    ('Version', 'Date', 'Changes'),
    ('1.0', 'Phase 3', 'Phase 3 design: architecture, MVC mapping, class diagram, sequence diagrams SD1 to SD6, wireframes and data design.'),
    ('2.0', '19 December 2026', 'New Section 3.4 (Blueprints, Application Factory, Repository layer, Singleton, Adapter and '
     'Strategy) with Table 17. Repository layer added to Tables 1 and 3 and to Sections 3.1, 3.2, 4.1.3, 4.1.4 and 5.1; '
     'Tables 1 and 3 updated to the 11 controllers, 18 views and 13 models of the implementation. Figure 2 replaced by '
     'the updated class diagram; note on SD1 to SD6 in Section 4.2.2; new sequence diagrams SD7 to SD10 (Figures 15 to 18) '
     'for the refactored architecture and FR-21 to FR-25 (SRS v2.0). Existing figure and table numbers are kept; new ones '
     'follow them. Note in Section 4.4.1: the database schema is unchanged. Official course cover page. '
     'Changes are highlighted in yellow.'),
])
insert_after(toc_sdt, [clone(toc_title, [('Revision History', True)]), rev])

# ------------------------------------------------------------------ 1.1 purpose
purpose = find('This document presents the software design')
insert_after(purpose._p, [shade(clone(purpose, 'Version 2.0 updates this design for SRS v2.0. It describes the refactored Flask '
    'architecture (domain-based Blueprints, an Application Factory, a Repository layer, and the Singleton, Adapter and '
    'Strategy patterns) in Section 3.4, the updated class diagram in Section 4.2.1, and four new sequence diagrams (SD7 to '
    'SD10) in Section 4.2.2 that show these patterns and the new requirements FR-21 to FR-25.'))])

# ------------------------------------------------------------------ 3.4 refactored architecture (before "4. Detailed Design")
h2 = find('3.3 Technology Stack and Tools', style='Heading 2')
body_p = find('The ICP uses a monolithic architecture whose internal structure follows')
caption_tpl = find('Table 1: Components of the system architecture')
detailed = find('4. Detailed Design', style='Heading 1')
section = [
    shade(clone(h2, '3.4 Refactored Flask Architecture and Design Patterns' + NEW)),
    clone(body_p, 'The Phase 4 and Phase 5 implementation kept the MVC structure of Sections 3.1 to 3.3 and refactored the '
          'Flask code with the four architectural improvements of the course bonus (1A to 1D). Each one changes how the code '
          'is organised, not what the system does: all 25 functional requirements behave the same, and every existing test '
          'still passes. Existing tests were adjusted only for the refactoring: mock targets that moved into the repositories '
          'or the Database singleton, '
          'the architecture test (it now checks the repository rules), the test configuration (APP_ENV=testing) and the '
          'access-control test\'s list of routes (the new FR-22, FR-24 and FR-25 routes). Table 17 summarises where each pattern is implemented, why it was chosen, and its trade-off.'),
    clone(body_p, 'Request flow in v2.0: the browser request reaches the Flask application built by create_app(); the shared '
          'before_request guard checks the CSRF token and the role required by the Blueprint\'s domain; the Blueprint\'s '
          'controller function calls a Model; the Model applies the business rules and calls one or more Repositories, opening '
          'a unit of work (Repository.transaction()) when several statements must succeed or fail together; the Repositories '
          'run SQL through the Database singleton\'s connection pool or read and write résumé files; the controller renders a '
          'View. Controllers never contain SQL or build file paths, and Models never import the database driver directly.'),
    clone(caption_tpl, [('Table 17: Design patterns applied in version 2.0', True)]),
]
patterns = table_from(d.tables[2]._tbl, [
    ('Pattern', 'Implementation in the code', 'Benefits and trade-offs'),
    ('1A Flask Blueprints by domain',
     'Each controller module (src/controllers/*_controller.py) is a Blueprint. src/controllers/__init__.py groups the 11 '
     'Blueprints into four domains (auth, student, recruiter, shared) in BLUEPRINT_DOMAINS, and register_blueprints(app) '
     'registers them. The role guard derives its "Students only" and "Recruiters only" URL prefixes from the same domains.',
     'Benefit: each feature\'s routes live in one small module, and access rules follow the domain. Trade-off: more modules '
     'and imports; the single app-wide guard must know the domains.'),
    ('1B Application Factory',
     'src/app.py: create_app(config_name) builds a new Flask app from DevelopmentConfig, TestingConfig or ProductionConfig '
     '(src/config.py, chosen by name or APP_ENV), validates it (_check_configuration: strong SECRET_KEY in production, a '
     '*_test database in testing), then registers the Blueprints, the guard and the security headers.',
     'Benefit: every test gets an isolated app, tests cannot reach the real database, and unsafe production settings stop '
     'start-up. Trade-off: one more indirection: the active configuration is visible in app.config["ENV_NAME"].'),
    ('1C Repository layer',
     'src/repositories/ has one repository per aggregate (User, Student, Recruiter, Skill, JobListing, Application, '
     'Interview, EvaluationNote, Favorite, Notification, Resume) plus ResumeFileRepository for PDF files. All SQL and file '
     'I/O live there; Models keep the business rules and use Repository.transaction() as a unit of work. An architecture '
     'test fails if SQL appears outside the repositories.',
     'Benefit: controllers and models are independent of MySQL and the file system, and are tested with mocked '
     'repositories. Trade-off: more classes, and multi-step rules pass the transaction cursor to each repository call.'),
    ('1D Singleton',
     'src/core/db_singleton.py: Database keeps one MySQL connection pool per database setting, created once under a lock '
     'and shared by every repository.',
     'Benefit: connections are reused and limited (pool size). Trade-off: global state, so tests reset it in fixtures.'),
    ('1D Adapter',
     'src/core/pdf_adapter.py: the Resume model depends on the PdfInspector interface; PypdfAdapter adapts the third-party '
     'pypdf.PdfReader to it (is_readable, page_count).',
     'Benefit: the library can be replaced or mocked without touching Resume. Trade-off: one extra class around the library.'),
    ('1D Strategy',
     'src/core/ranking.py: RankingStrategy with NewestFirst, DeadlineFirst, OldestFirst and BestSkillMatch (FR-21). '
     'JobListing.search() picks the strategy by the sort option and calls rank(). SkillGap.compare() holds the FR-16 rule '
     'shared with BestSkillMatch.',
     'Benefit: a new ordering is one new class; the model code does not change. Trade-off: sorting happens in Python after '
     'the query, which is fine for the expected listing volume.'),
])
for el in section + [patterns, clone(body_p, '')]:
    detailed._p.addprevious(el)

# ------------------------------------------------------------------ Table 3 and 4.1.4
def cell_paragraph(table, row, col):
    return table.rows[row].cells[col].paragraphs[0]


mvc_model, mvc_view, mvc_controller = 1, 2, 3                       # rows of Table 3
replace_in_run(cell_paragraph(MVC_TABLE, mvc_model, 1), 'Favorite, EvaluationNote', 'Favorite, EvaluationNote, SkillGap, ApplicantExport')
replace_in_run(cell_paragraph(MVC_TABLE, mvc_model, 2), 'Business rules and data access:',
               'Business rules, with data access through the Repository layer (v2.0):')
for row, names in ((mvc_view, VIEWS), (mvc_controller, CONTROLLERS)):
    p = cell_paragraph(MVC_TABLE, row, 1)
    replace_in_run(p, p.runs[0].text, names)
replace_in_run(cell_paragraph(MVC_TABLE, mvc_controller, 2), 'Handle requests,', 'Handle requests (one Flask Blueprint each in v2.0),')

# Table 1: counts, the Models' data access, and a row for the Repository layer
arch = {row.cells[0].text.strip(): row for row in ARCH_TABLE.rows}
replace_in_run(arch['Controllers'].cells[1].paragraphs[0], 'The nine controllers are listed in Table 3.',
               'The eleven controllers, each a Flask Blueprint in v2.0, are listed in Table 3.')
replace_in_run(arch['Views'].cells[1].paragraphs[0], 'The nine views are listed in Table 3.',
               'The eighteen views are listed in Table 3 and shown in Figure 2.')
replace_in_run(arch['Models'].cells[1].paragraphs[0],
               'Hold the business rules and the data-access code, and read and write the database and the résumé files. '
               'The eleven models are listed in Table 3.',
               'Hold the business rules and call the Repository layer to read and write the database and the résumé files. '
               'The thirteen models are listed in Table 3.')
arch_repo = copy.deepcopy(arch['Models']._tr)
for tc, value in zip(arch_repo.findall(qn('w:tc')), ('Repository layer (v2.0)',
        'Data access only: runs all SQL through the Database singleton\'s connection pool and reads and writes the résumé '
        'files, on behalf of the Models (Section 3.4).')):
    fill_cell(tc, value)
    for p in tc.findall(qn('w:p')):
        shade(p)
arch['Models']._tr.addnext(arch_repo)

# 3.1, 3.2, 4.1.3 and 5.1: Models reach storage only through the Repository layer
zones = find('The diagram is organised into three zones')
insert_after(zones._p, [shade(clone(zones, 'In version 2.0 the Models reach the MySQL database and the résumé file storage only '
    'through the Repository layer (Section 3.4), which sits between the Models and the data storage zone. Figure 1 keeps '
    'its Phase 3 form and does not draw this layer separately; Figure 2 shows it.'))])
replace_in_run(find('A typical request flows through the system'),
               'The Models apply the business rules, read or write the MySQL database or the résumé file store, and return '
               'the data to the Controller.',
               'The Models apply the business rules and call the Repository layer (Section 3.4), which reads or writes the '
               'MySQL database or the résumé file store; the Models then return the data to the Controller.')
replace_in_run(find('The Model manages application data, database operations'),
               'The Model manages application data, database operations, and business rules.',
               'The Model manages application data and business rules; in version 2.0 it performs database and file '
               'operations through the Repository layer (Section 3.4).')
replace_in_run(find('This document described the design of the Internship'),
               'Models apply the business rules and access the data,',
               'Models apply the business rules and access the data through the Repository layer,')

# 4.2.2: how SD1 to SD6 relate to the v2.0 request path
sd_intro = find('4.2.2 Sequence Diagrams', style='Heading 3')
insert_after(sd_intro._p, [shade(clone(body_p, 'Note for version 2.0: Sequence Diagrams 1 to 6 keep their Phase 3 form, in which '
    'a Model reads or writes the database itself. Since version 2.0 that step goes through the Repository layer: the Model '
    'calls a repository, which runs the SQL through the Database singleton or reads and writes the résumé file. The '
    'interactions between Views, Controllers and Models shown in SD1 to SD6 are otherwise unchanged. Sequence Diagrams 7 '
    'to 10 (Figures 15 to 18) show the full v2.0 request path.'))])

mvc = MVC_TABLE._tbl
model_row = mvc.findall(qn('w:tr'))[1]
repo_row = copy.deepcopy(model_row)
for tc, value in zip(repo_row.findall(qn('w:tc')), (
        'Model – Repository layer (v2.0)',
        'UserRepository, StudentRepository, RecruiterRepository, SkillRepository, JobListingRepository, ApplicationRepository, '
        'InterviewRepository, EvaluationNoteRepository, FavoriteRepository, NotificationRepository, ResumeRepository, '
        'ResumeFileRepository; Database (Singleton)',
        'Data access only: all SQL and résumé file I/O, called by the Models (Section 3.4)')):
    fill_cell(tc, value)
    for p in tc.findall(qn('w:p')):
        shade(p)
model_row.addnext(repo_row)
step = find('The Model applies the business rules and retrieves or updates data')
replace_in_run(step, 'retrieves or updates data in the database or file storage.',
               'retrieves or updates data in the database or file storage through the Repository layer.')
insert_after(step._p, [shade(clone(step, 'In v2.0, the Model does not access storage itself: it calls a Repository, which runs '
                                        'the SQL through the Database singleton or reads and writes the résumé file.'))])

# ------------------------------------------------------------------ 4.2.1 updated class diagram (Figure 2, landscape page)
intro = find('Figure 2 shows the detailed design class diagram')
intro._p.getparent().replace(intro._p, shade(clone(intro, 'Figure 2 (updated in v2.0) shows the detailed design class diagram '
    'of the refactored system: the Views; the 11 Controllers as Blueprints grouped by domain (1A); the create_app factory '
    'and its configuration classes (1B); the Models; the Repository layer between the Models and MySQL or the file store '
    '(1C); and the Database Singleton, the PdfInspector/PypdfAdapter Adapter and the RankingStrategy family (1D). Classes '
    'and operations added for FR-21 to FR-25 are marked with the requirement number, and new classes are outlined in yellow.')))
caption2 = find('Figure 2: Detailed design class diagram')
picture_into(caption2._p.getprevious(), 'fig2_class_diagram_v2.png', height=5.0)   # leaves room for the 4.2 heading on the landscape page
caption2._p.getparent().replace(caption2._p, shade(clone(caption2, 'Figure 2: Detailed design class diagram of the ICP (updated in v2.0)')))

# ------------------------------------------------------------------ 4.2.2 SD7..SD10 (after SD6, before 4.3)
sd6_heading = find('Sequence Diagram 6:', style='Heading 3')
sd6_pic_tbl = sd6_heading._p.getnext()
sd6_caption = Paragraph(sd6_pic_tbl.getnext(), None)
sd6_desc = sd6_pic_tbl.getnext().getnext()
anchor = sd6_desc.getnext()          # the empty paragraph after SD6's table
SDS = [
    ('Sequence Diagram 7: Sort Opportunities by Skill Match', 'sd7_sort_by_skill_match.png',
     'Figure 15: Sequence diagram for sorting opportunities by skill match (Strategy, Repository, Singleton)', [
         ('Related requirement(s)', 'FR-21 (Sort Opportunities by Skill Match), UC-13; FR-16 rule reused'),
         ('Actors', 'Student'),
         ('Participating classes', 'View: OpportunityListView. Guard: create_app.before_request (student domain, 1A/1B). '
          'Controller: OpportunityController (Blueprint). Model: JobListing. Repositories: JobListingRepository, '
          'StudentRepository (1C). Strategy: BestSkillMatch via RankingStrategy (1D). Singleton: Database (1D).'),
         ('Preconditions', 'The Student is logged in and opens the opportunities page.'),
         ('Main flow (summary)', ['1. The Student chooses "Best skill match" and the browser sends GET /opportunities?sort=match.',
          '2. The guard confirms the Student role and calls index() on OpportunityController.',
          '3. JobListing.search() gets the open listings from JobListingRepository, which uses a pooled connection of the Database singleton.',
          '4. ranking_for("match") selects BestSkillMatch; JobListing gets the Student\'s skills and each listing\'s required skills from the repositories.',
          '5. BestSkillMatch.rank() adds the match percentage and orders the listings; the controller renders OpportunityListView.']),
         ('Postconditions and alternative flows', 'Postconditions: the listings are shown in skill-match order with their '
          'percentages; nothing in the database changes. Alternatives: listings without required skills come last without a '
          'percentage; any other sort value selects another strategy, with the same calls.'),
     ]),
    ('Sequence Diagram 8: Duplicate Listing as Draft', 'sd8_duplicate_listing.png',
     'Figure 16: Sequence diagram for duplicating a listing (Repository unit of work)', [
         ('Related requirement(s)', 'FR-24 (Duplicate Opportunity Listing), UC-16'),
         ('Actors', 'Recruiter'),
         ('Participating classes', 'View: ListingListView. Controller: ListingController (Blueprint, recruiter domain). '
          'Model: JobListing. Repositories: Repository (base, unit of work), JobListingRepository (1C). Singleton: Database.'),
         ('Preconditions', 'The Recruiter is logged in and owns the listing to copy.'),
         ('Main flow (summary)', ['1. The Recruiter clicks Duplicate; the browser posts to /recruiter/listings/<id>/duplicate with the CSRF token.',
          '2. ListingController calls JobListing.duplicate(id, recruiter_id).',
          '3. JobListing opens Repository.transaction() and locks the source listing with lock_owned_copy_source().',
          '4. It sets the "Copy of" title and a valid deadline, then calls insert_draft() and copy_skills() on the same cursor.',
          '5. The transaction commits; the controller redirects to the new draft\'s edit form.']),
         ('Postconditions and alternative flows', 'Postconditions: a new Draft listing with the same details and skills '
          'exists; the original is unchanged. Alternatives: if the listing is not the Recruiter\'s, JobListing raises an '
          'error, the transaction rolls back and the controller returns 404; any database error also rolls back, so no '
          'partial copy is saved.'),
     ]),
    ('Sequence Diagram 9: Application Start-up and Request Routing', 'sd9_app_factory_startup.png',
     'Figure 17: Sequence diagram for application start-up (Application Factory and Blueprints)', [
         ('Related requirement(s)', 'All FRs (every request is routed this way); NFR security and deployment constraints'),
         ('Actors', 'gunicorn (production) or the test suite'),
         ('Participating classes', 'create_app (Factory, 1B), get_config and the Config classes, Flask app, '
          'register_blueprints (1A), any Blueprint controller.'),
         ('Preconditions', 'APP_ENV or an explicit configuration name is given; production has a strong SECRET_KEY.'),
         ('Main flow (summary)', ['1. gunicorn or a test calls create_app(name).',
          '2. get_config() returns DevelopmentConfig, TestingConfig or ProductionConfig; the factory loads it into a new Flask app.',
          '3. _check_configuration() validates the secret key (production) or the *_test database (testing).',
          '4. register_blueprints() registers the 11 Blueprints of the four domains; the guard and security headers are installed.',
          '5. For each request, the guard checks CSRF and role, then the Blueprint\'s view function handles it.']),
         ('Postconditions and alternative flows', 'Postconditions: an independent, validated app instance serves requests. '
          'Alternatives: an unknown configuration name, a weak production key, or a non-test database in testing stops '
          'start-up with an error; a request without the right role is redirected to login or refused.'),
     ]),
    ('Sequence Diagram 10: Upload Résumé through the Adapter', 'sd10_resume_upload_adapter.png',
     'Figure 18: Sequence diagram for uploading a résumé (Adapter and file repository)', [
         ('Related requirement(s)', 'FR-09 (Upload and Manage Résumés), UC-03'),
         ('Actors', 'Student'),
         ('Participating classes', 'Controller: ApplicationController (Blueprint). Models: Resume, Student. Adapter: '
          'PypdfAdapter for pypdf.PdfReader (1D). Repositories: ResumeFileRepository, StudentRepository (1C).'),
         ('Preconditions', 'The Student is logged in and selects a file to upload.'),
         ('Main flow (summary)', ['1. The Student posts the PDF to /my-applications/resume.',
          '2. Resume.check_upload() checks the extension, the 5 MB limit and the %PDF- header.',
          '3. Resume asks PdfInspector.is_readable(); PypdfAdapter opens the stream with pypdf and reports whether it is a valid, unencrypted PDF.',
          '4. Resume.store() saves the file under a random name through ResumeFileRepository.',
          '5. Student.add_resume() inserts the résumé row through StudentRepository.']),
         ('Postconditions and alternative flows', 'Postconditions: the file is stored and listed in the Student\'s résumés. '
          'Alternatives: an invalid file is rejected with a message and nothing is stored; if the row cannot be saved, '
          'Resume.discard() deletes the stored file through ResumeFileRepository.'),
     ]),
]
new = []
for title, image, caption, rows in SDS:
    pic_tbl = copy.deepcopy(sd6_pic_tbl)
    pic_p = pic_tbl.find('.//' + qn('w:p'))
    for extra in pic_tbl.findall('.//' + qn('w:p'))[1:]:
        extra.getparent().remove(extra)
    picture_into(pic_p, image, width=6.1)
    desc = table_from(sd6_desc, [('Description field', 'Description')] + rows)
    new += [shade(clone(sd6_heading, title + NEW)), pic_tbl, shade(clone(sd6_caption, [(caption, True)])), desc, clone(sd6_caption, '')]
insert_after(anchor, new)

# ------------------------------------------------------------------ 4.4.1 and 5.1
schema = find('The data of the ICP is stored in a MySQL relational database')
insert_after(schema._p, [shade(clone(schema, 'Version 2.0 adds no tables or columns. FR-21 to FR-25 reuse the existing data: '
    'skill-match sorting reads student_skills and listing_skills; marking all notifications read updates notifications.is_read; '
    'closing-soon reminders read favorites, job_listings and applications; duplication inserts into job_listings and '
    'listing_skills; and the CSV export reads applications, students and users.'))])
summary = find('The design is described by a detailed class diagram')
replace_in_run(summary, 'and by six sequence diagrams for the most important requirements:',
               'and by sequence diagrams SD1 to SD6 for the most important requirements of version 1.0:')
insert_after(summary._p, [shade(clone(summary, 'Version 2.0 adds the refactored Flask architecture of Section 3.4, the updated '
    'class diagram (Figure 2) and sequence diagrams SD7 to SD10, which show the Blueprints, Application Factory, Repository '
    'layer and the Singleton, Adapter and Strategy patterns, and the design of the five new requirements of SRS v2.0.'))])

# ------------------------------------------------------------------ layout: "4.2 UML Diagrams" alone on a page
# In the original, five empty paragraphs push the 4.2 heading onto its own portrait page, followed by
# an empty paragraph that ends the portrait section before the landscape class-diagram page. Move the
# section break to the last paragraph of 4.1.4, drop the empty paragraphs, and put the 4.2 heading on
# the landscape page above 4.2.1.
h42 = find('4.2 UML Diagrams', style='Heading 2')
h421 = find('4.2.1 Detailed Class Diagram', style='Heading 3')
section_end = h42._p.getnext()
last_414 = find('This interaction ensures that each component performs')
assert section_end.find('.//' + qn('w:sectPr')) is not None and not ''.join(section_end.itertext()).strip()
prev = h42._p.getprevious()
while prev is not None and prev is not last_414._p and prev.tag == qn('w:p') and not ''.join(prev.itertext()).strip():
    gone, prev = prev, prev.getprevious()
    gone.getparent().remove(gone)
last_414._p.get_or_add_pPr().append(section_end.find('.//' + qn('w:sectPr')))
section_end.getparent().remove(section_end)
h421._p.addprevious(h42._p)

d.core_properties.title = 'CSAI203 Design Document v2.0 – Internship & Career Portal'
keep_full_resolution_pictures(d)
d.save(OUT)
print('saved', OUT)
