"""Design v2.0 Figure 2 (updated): detailed class diagram of the refactored architecture.

Bonus 1A Blueprints, 1B Application Factory, 1C Repository layer and
1D Singleton / Adapter / Strategy, plus the FR-21 to FR-25 additions (yellow).
"""
from uml import COLORS, Svg

W, H = 2400, 1880
s = Svg(W, H, 'Figure 2 (v2.0): Detailed class diagram – MVC with Blueprints, Application Factory, Repository layer and design patterns')
NEW = '#fff7cc'

# ---------------------------------------------------------------- Views (templates)
s.package(30, 70, 540, 410, 'View layer – Jinja2 templates (src/templates)', 'view')
views = ['LoginView', 'RegisterView', 'StudentDashboardView', 'StudentProfileView', 'OpportunityListView',
         'OpportunityDetailsView', 'FavoritesView', 'SkillGapView', 'ApplyConfirmView', 'MyApplicationsView',
         'RecruiterDashboardView', 'CompanyProfileView', 'ListingListView', 'ListingFormView',
         'ApplicantsBoardView', 'ApplicationReviewView', 'InterviewFormView', 'NotificationsView']
for i, v in enumerate(views):
    x, y = 45 + (i % 2) * 262, 92 + (i // 2) * 42
    s.rect(x, y, 250, 34, fill=COLORS['view'][0], stroke=COLORS['view'][1], rx=3)
    s.text(x + 125, y + 13, '«View»', size=9.5, italic=True, anchor='middle', color='#444')
    s.text(x + 125, y + 27, v, size=11.5, bold=True, anchor='middle')

# ---------------------------------------------------------------- Application Factory (1B)
s.package(600, 70, 560, 410, '1B Application Factory (src/app.py, src/config.py)', 'core')
s.klass(615, 92, 260, 'create_app', 'factory function', ['+ config_name: str | class'],
        ['+ create_app(config_name): Flask', '- _check_configuration(app, cls)', '+ register_blueprints(app)',
         '+ before_request: role and CSRF guard'], kind='core')
s.klass(890, 92, 255, 'Config', 'settings', ['DB_HOST, DB_NAME, DB_POOL_SIZE', 'UPLOAD_FOLDER, SECRET_KEY',
        'REQUIRE_STRONG_SECRET = False'], ['+ get_config(name): type'], kind='core')
s.klass(615, 300, 170, 'DevelopmentConfig', None, ['DEBUG = True'], [], kind='core')
s.klass(800, 300, 175, 'TestingConfig', None, ['TESTING = True', 'DB_NAME = *_test'], [], kind='core')
s.klass(990, 300, 160, 'ProductionConfig', None, ['REQUIRE_STRONG_SECRET', '  = True'], [], kind='core')
for x in (700, 887, 1070):
    s.path([(x, 300), (x, 270), (1017, 270), (1017, 222)], end='hollow')
s.line(875, 140, 890, 140, end='arrow')
s.text(745, 420, 'create_app("development" | "testing" | "production")', size=11, italic=True, anchor='middle')
s.text(745, 438, 'returns a new, independently configured Flask app', size=11, italic=True, anchor='middle')

# ---------------------------------------------------------------- Controllers / Blueprints (1A)
s.package(1190, 70, 1180, 410, '1A Controller layer – Flask Blueprints by domain (src/controllers)', 'controller')
ctrls = [
    ('AuthController', 'Blueprint auth', ['+ register()', '+ login()', '+ logout()']),
    ('StudentController', 'Blueprint student', ['+ dashboard()']),
    ('OpportunityController', 'Blueprint student', ['+ index()  [FR-21 sort]', '+ details(id)', '+ toggle_favorite(id)', '+ favorites()  [FR-23]']),
    ('ApplicationController', 'Blueprint student', ['+ apply(id)', '+ mine()', '+ upload_resume()', '+ withdraw(id)']),
    ('SkillGapController', 'Blueprint student', ['+ analyze(id)']),
    ('RecruiterController', 'Blueprint recruiter', ['+ dashboard()']),
    ('ListingController', 'Blueprint recruiter', ['+ listings()', '+ form(id)', '+ close(id)', '+ duplicate(id)  [FR-24]']),
    ('ApplicantController', 'Blueprint recruiter', ['+ board(id)', '+ review(id)', '+ export_csv(id)  [FR-25]']),
    ('InterviewController', 'Blueprint recruiter', ['+ form(id)']),
    ('ProfileController', 'Blueprint shared', ['+ student_profile()', '+ recruiter_profile()', '+ download_resume(id)']),
    ('NotificationController', 'Blueprint shared', ['+ index()', '+ mark_read(id)', '+ mark_all_read()  [FR-22]']),
]
for i, (name, st, methods) in enumerate(ctrls):
    x, y = 1205 + (i % 4) * 290, 92 + (i // 4) * 128
    s.klass(x, y, 280, name, st, [], methods, kind='controller')

# ---------------------------------------------------------------- Models
s.package(30, 540, 2340, 520, 'Model layer – business rules (src/models)', 'model')
mx = {}
models = [
    ('User', ['user_id, name, email', 'password_hash, role'], ['+ register(...)', '+ authenticate(email, pw)', '+ update_profile(...)']),
    ('Student', ['student_id, university, major', 'graduation_year, career_interests'], ['+ save_profile(...)', '+ skills(id)', '+ add_resume(...)']),
    ('Recruiter', ['recruiter_id, company_name', 'industry, contact_information'], ['+ save_profile(...)', '+ by_user(id)']),
    ('Resume', ['resume_id, file_name, file_path'], ['+ check_upload(upload)', '+ store(upload, folder)', '+ file_path(...)']),
    ('Skill', ['skill_id, skill_name'], ['+ all()']),
    ('JobListing', ['listing_id, title, status', 'deadline, work_mode, type'], ['+ search(filters, sid)', '+ save(...)', '+ close(id, rid)', '+ duplicate(id, rid)  [FR-24]']),
    ('Application', ['application_id, status', 'review_group, student_feedback'], ['+ submit(sid, lid, rid)', '+ update_status(...)', '+ withdraw(id, sid)', '+ board(lid, rid)']),
    ('Favorite', ['favorite_id, saved_at'], ['+ toggle(sid, lid)', '+ all(sid)', '+ closing_soon(favs)  [FR-23]']),
    ('Notification', ['notification_id, message', 'is_read, created_at'], ['+ all(uid)', '+ mark_read(id, uid)', '+ unread_count(list)  [FR-22]', '+ mark_all_read(uid)  [FR-22]']),
    ('SkillGap', [], ['+ compare(required, owned)  [FR-16]']),
    ('ApplicantExport', [], ['+ to_csv(applications)  [FR-25]', '+ safe_cell(value)']),
    None,
    ('EvaluationNote', ['note_id, content, created_at'], ['+ add(aid, rid, text)', '+ for_application(...)']),
    ('Interview', ['interview_id, date_time', 'format, location_or_link'], ['+ save(...)', '+ by_application(id)']),
]
for i, entry in enumerate(models):
    if entry is None:
        continue
    name, attrs, methods = entry
    col, row = i % 7, i // 7
    x, y = 45 + col * 332, 565 + row * 250
    box = s.klass(x, y, 315, name, 'Model', attrs, methods, kind='model')
    mx[name] = box
s.rect(mx['SkillGap'][0], mx['SkillGap'][1], 315, mx['SkillGap'][3], fill='none', stroke='#b08900', width=2)
s.rect(mx['ApplicantExport'][0], mx['ApplicantExport'][1], 315, mx['ApplicantExport'][3], fill='none', stroke='#b08900', width=2)


def assoc(a, b, la, lb, label=None, side='h'):
    ax, ay, aw, ah = mx[a]; bx, by, bw, bh = mx[b]
    if side == 'h':
        y = min(ay + ah, by + bh) - 10 if ay == by else ay + ah / 2
        x1, x2 = (ax + aw, bx) if ax < bx else (ax, bx + bw)
        s.line(x1, y, x2, y)
        s.text(x1 + (6 if x1 < x2 else -6), y - 5, la, size=10.5, anchor='start' if x1 < x2 else 'end')
        s.text(x2 - (6 if x1 < x2 else -6), y - 5, lb, size=10.5, anchor='end' if x1 < x2 else 'start')
        if label: s.text((x1 + x2) / 2, y + 13, label, size=9.5, italic=True, anchor='middle', color='#555')
    else:
        x = ax + aw / 2 + (20 if bx > ax else -20 if bx < ax else 0)
        s.line(x, ay + ah, x, by)
        s.text(x + 5, ay + ah + 13, la, size=10.5)
        s.text(x + 5, by - 4, lb, size=10.5)


assoc('User', 'Student', '1', '0..1')
assoc('JobListing', 'Application', '1', '0..*')
ax, ay, aw, ah = mx['Application']; ix, iy, iw, ih = mx['Interview']
s.line(ax + aw / 2, ay + ah, ix + iw / 2, iy); s.text(ax + aw / 2 + 6, ay + ah + 14, '1', size=10.5); s.text(ix + iw / 2 + 6, iy - 5, '0..1', size=10.5)
ex, ey, ew, eh = mx['EvaluationNote']
s.line(ax + 30, ay + ah, ex + ew - 30, ey); s.text(ax + 36, ay + ah + 14, '1', size=10.5); s.text(ex + ew - 60, ey - 5, '0..*', size=10.5)
s.note(1160, 1000, 1190, [
    'Associations (as in the Phase 3 class diagram): User 1–0..1 Student; User 1–0..1 Recruiter; Recruiter 1–0..* JobListing;',
    'Student 1–0..* Resume, Application, Favorite; JobListing 1–0..* Application, Favorite; Application 0..*–1 Resume;',
    'Application 1–0..1 Interview; Application 1–0..* EvaluationNote; User 1–0..* Notification; Student 0..*–0..* Skill; JobListing 0..*–0..* Skill.'])

# ---------------------------------------------------------------- Repositories (1C)
s.package(30, 1120, 1500, 560, '1C Repository layer – all SQL and résumé file I/O (src/repositories)', 'repository')
repos = [
    ('Repository', 'base', ['+ transaction(): unit of work']),
    ('UserRepository', None, ['+ find_by_email / find_by_id', '+ insert_with_profile(...)', '+ update_details(...)']),
    ('StudentRepository', None, ['+ find_by_user / update', '+ skills / resumes / add_resume']),
    ('RecruiterRepository', None, ['+ find_by_user / insert / update']),
    ('JobListingRepository', None, ['+ search / get / owned / close', '+ lock_owned / insert_draft', '+ skill_ids_for  [FR-21]', '+ copy_skills  [FR-24]']),
    ('ApplicationRepository', None, ['+ for_student / board / owned', '+ lock_for_recruiter / set_status', '+ insert / has_applied']),
    ('InterviewRepository', None, ['+ for_application / upsert']),
    ('NotificationRepository', None, ['+ for_user / mark_read', '+ add_for_student / add_for_user', '+ mark_all_read  [FR-22]']),
    ('FavoriteRepository', None, ['+ for_student (+ applied) [FR-23]', '+ find / delete / insert_if_open']),
    ('EvaluationNoteRepository', None, ['+ add_if_owned / for_application']),
    ('SkillRepository', None, ['+ all()']),
    ('ResumeRepository', None, ['+ find / find_for_recruiter']),
    ('ResumeFileRepository', None, ['+ save(upload, folder)', '+ delete(path) / resolve(...)']),
]
rbox = {}
for i, (name, st, methods) in enumerate(repos):
    x, y = 45 + (i % 5) * 295, 1145 + (i // 5) * 168
    rbox[name] = s.klass(x, y, 282, name, 'Repository' if not st else 'Repository base', [], methods, kind='repository')
for name, (x, y, w, h) in rbox.items():
    if name != 'Repository':
        pass
s.text(780, 1665, 'Every concrete repository uses Repository.transaction() and the Database singleton; models call repositories, controllers never do.',
       size=11, italic=True, anchor='middle')

# ---------------------------------------------------------------- Core patterns (1D)
s.package(1560, 1120, 810, 560, '1D Design patterns (src/core)', 'core')
db = s.klass(1575, 1145, 380, 'Database', 'Singleton', ['- _pools: dict  (one pool per settings)', '- _pool_lock: RLock'],
             ['+ initialize(): (pool, slots)', '+ get_connection(): connection', '+ transaction(): cursor'], kind='core')
pi = s.klass(1975, 1145, 380, 'PdfInspector', 'interface (Adapter target)', [], ['+ is_readable(stream): bool', '+ page_count(stream): int'], kind='core')
pa = s.klass(1975, 1290, 380, 'PypdfAdapter', 'Adapter', ['- adaptee: pypdf.PdfReader'], ['+ is_readable(stream): bool', '+ page_count(stream): int'], kind='core')
s.line(2165, 1290, 2165, 1145 + pi[3], end='hollow', dash='6,4')
rs = s.klass(1575, 1330, 380, 'RankingStrategy', 'Strategy interface', ['name, label'], ['+ rank(listings, context): list'], kind='core')
strategies = ['NewestFirst', 'DeadlineFirst', 'OldestFirst', 'BestSkillMatch  [FR-21]']
for i, st in enumerate(strategies):
    x, y = 1575 + i * 197, 1580
    s.klass(x, y, 187, st, 'ConcreteStrategy', [], ['+ rank(...)'], kind='core' if i < 3 else 'new')
    s.line(x + 93, y, x + 93, 1555)
s.line(1668, 1555, 2259, 1555)
s.line(1765, 1555, 1765, 1330 + rs[3], end='hollow')
s.klass(1975, 1450, 380, 'pypdf.PdfReader', 'third-party library', [], ['+ pages, is_encrypted, trailer'], kind='db')
s.line(2165, 1290 + pa[3], 2165, 1450, end='open', dash='6,4')
s.text(2175, 1430, 'adapts', size=10.5, italic=True)

# ---------------------------------------------------------------- storage
s.ellipse(800, 1745, 120, 16, '#f6f6f6', '#555'); s.rect(680, 1745, 240, 60, '#f6f6f6', '#555', rx=0)
s.ellipse(800, 1805, 120, 16, '#f6f6f6', '#555'); s.text(800, 1785, 'MySQL 8 (13 tables)', size=12, bold=True, anchor='middle')
s.rect(1000, 1730, 240, 70, '#f6f6f6', '#555'); s.text(1120, 1770, 'Résumé PDF files (uploads/)', size=12, bold=True, anchor='middle')

# ---------------------------------------------------------------- layer dependencies
def dep(x1, y1, x2, y2, label):
    s.line(x1, y1, x2, y2, dash='8,5', end='open', width=1.6)
    s.text(x1 + 8, (y1 + y2) / 2, label, size=11, italic=True, color='#333')

s.text(880, 512, '', size=1)
s.text(1050, 505, 'Controllers render Views', size=11, italic=True)
s.line(1180, 495, 575, 495, dash='8,5', end='open', width=1.6)
dep(1780, 480, 1780, 540, 'Controllers call Models')
s.line(1160, 200, 1190, 200, dash='8,5', end='open', width=1.6)
s.text(1175, 222, 'registers', size=10, italic=True, anchor='middle')
s.text(1172, 60, '', size=1)
dep(700, 1060, 700, 1120, 'Models call Repositories (and open a unit of work)')
dep(1530, 1200, 1575, 1200, '')
s.text(1440, 1110, '', size=1)
dep(560, 1680, 700, 1745, 'SQL')
dep(1450, 1680, 1150, 1730, 'file I/O')
s.path([(1545, 1060), (1545, 1365), (1575, 1365)], dash='8,5', end='open')
s.text(1538, 1098, 'JobListing.search() uses a RankingStrategy', size=10.5, italic=True, anchor='end')
dep(2165, 1060, 2165, 1145, 'Resume uses PdfInspector')

# legend
lx, ly = 40, 1840
for i, (label, kind) in enumerate([('View', 'view'), ('Controller (Blueprint)', 'controller'), ('Model', 'model'),
                                   ('Repository', 'repository'), ('Core / pattern', 'core'), ('New in v2.0 (FR-21–FR-25)', 'new')]):
    fill, stroke = COLORS[kind]
    s.rect(lx + i * 300, ly - 12, 22, 16, fill, stroke, rx=2); s.text(lx + i * 300 + 30, ly + 1, label, size=12)
s.save('fig2_class_diagram_v2.svg')
