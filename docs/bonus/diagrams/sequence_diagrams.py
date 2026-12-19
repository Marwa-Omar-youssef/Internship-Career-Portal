"""Design v2.0 sequence diagrams SD7–SD10 (new): the refactored architecture and patterns."""
from uml import Svg


def sd7():
    s = Svg(1500, 960, 'SD7 – Sort opportunities by skill match (FR-21, UC-13): Blueprint guard, Strategy, Repository, Singleton')
    xs = s.seq([('Student', 'actor'), ('«View»\nOpportunityListView', 'view'), ('«Blueprint guard»\ncreate_app.before_request', 'core'),
                ('«Controller»\nOpportunityController', 'controller'), ('«Model»\nJobListing', 'model'),
                ('«Repository»\nJobListingRepository', 'repository'), ('«Repository»\nStudentRepository', 'repository'),
                ('«Strategy»\nBestSkillMatch', 'new'), ('«Singleton»\nDatabase', 'core')], top=60)
    y = 170
    steps = [
        ('Student', '«View»\nOpportunityListView', 'choose Sort = Best skill match', False),
        ('«View»\nOpportunityListView', '«Blueprint guard»\ncreate_app.before_request', 'GET /opportunities?sort=match', False),
        ('«Blueprint guard»\ncreate_app.before_request', '«Blueprint guard»\ncreate_app.before_request', 'role = Student? (student domain)', False),
        ('«Blueprint guard»\ncreate_app.before_request', '«Controller»\nOpportunityController', 'index()', False),
        ('«Controller»\nOpportunityController', '«Model»\nJobListing', 'search(filters, student_id)', False),
        ('«Model»\nJobListing', '«Repository»\nJobListingRepository', 'search(filters, student_id)', False),
        ('«Repository»\nJobListingRepository', '«Singleton»\nDatabase', 'get_connection() → SELECT … open listings', False),
        ('«Repository»\nJobListingRepository', '«Model»\nJobListing', 'listings', True),
        ('«Model»\nJobListing', '«Model»\nJobListing', 'ranking_for("match")', False),
        ('«Model»\nJobListing', '«Repository»\nStudentRepository', 'skills(student_id)', False),
        ('«Repository»\nStudentRepository', '«Model»\nJobListing', 'student skill ids', True),
        ('«Model»\nJobListing', '«Repository»\nJobListingRepository', 'skill_ids_for(listing_ids)', False),
        ('«Repository»\nJobListingRepository', '«Model»\nJobListing', '{listing_id: required skill ids}', True),
        ('«Model»\nJobListing', '«Strategy»\nBestSkillMatch', 'rank(listings, context)', False),
        ('«Strategy»\nBestSkillMatch', '«Strategy»\nBestSkillMatch', 'match % = owned ∩ required / required', False),
        ('«Strategy»\nBestSkillMatch', '«Model»\nJobListing', 'listings by match %, then deadline', True),
        ('«Model»\nJobListing', '«Controller»\nOpportunityController', 'ranked listings', True),
        ('«Controller»\nOpportunityController', '«View»\nOpportunityListView', 'render(listings, filters)', False),
        ('«View»\nOpportunityListView', 'Student', 'cards with "NN% skill match"', True),
    ]
    for a, b, label, reply in steps:
        s.msg(xs, a, b, y, label, reply); y += 36 if a != b else 40
    s.note(40, y + 5, 760, ['Strategy: JobListing.search() only calls strategy.rank(); "newest", "deadline" and "oldest" are',
                            'other RankingStrategy classes chosen the same way. Listings without required skills come last.'])
    s.save('sd7_sort_by_skill_match.svg')


def sd8():
    s = Svg(1350, 760, 'SD8 – Duplicate a listing as a draft (FR-24, UC-16): Model rule + Repository unit of work')
    xs = s.seq([('Recruiter', 'actor'), ('«View»\nListingListView', 'view'), ('«Controller»\nListingController', 'controller'),
                ('«Model»\nJobListing', 'model'), ('«Repository»\nRepository (base)', 'repository'),
                ('«Repository»\nJobListingRepository', 'repository'), ('«Singleton»\nDatabase', 'core')], top=60)
    y = 170
    for a, b, label, reply in [
        ('Recruiter', '«View»\nListingListView', 'click Duplicate', False),
        ('«View»\nListingListView', '«Controller»\nListingController', 'POST /recruiter/listings/12/duplicate (CSRF)', False),
        ('«Controller»\nListingController', '«Model»\nJobListing', 'duplicate(12, recruiter_id)', False),
        ('«Model»\nJobListing', '«Repository»\nRepository (base)', 'transaction()', False),
        ('«Repository»\nRepository (base)', '«Singleton»\nDatabase', 'transaction(): one connection + cursor', False),
        ('«Model»\nJobListing', '«Repository»\nJobListingRepository', 'lock_owned_copy_source(cur, 12, rid)', False),
        ('«Repository»\nJobListingRepository', '«Model»\nJobListing', 'fields (SELECT … FOR UPDATE) or None', True),
    ]:
        s.msg(xs, a, b, y, label, reply); y += 38
    s.frame(60, y - 8, 1240, 66 + 198, 'alt', '[not the recruiter\'s listing]')
    s.msg(xs, '«Model»\nJobListing', '«Controller»\nListingController', y + 30, 'ValueError → rollback → 404', True)
    y += 58
    s.line(60, y, 1300, y, dash='6,4')
    s.text(70, y + 15, '[listing owned by the recruiter]', size=11, italic=True)
    for a, b, label, reply in [
        ('«Model»\nJobListing', '«Model»\nJobListing', 'title = "Copy of …"; past deadline → today', False),
        ('«Model»\nJobListing', '«Repository»\nJobListingRepository', 'insert_draft(cur, rid, data)', False),
        ('«Model»\nJobListing', '«Repository»\nJobListingRepository', 'copy_skills(cur, 12, new_id)', False),
        ('«Repository»\nRepository (base)', '«Singleton»\nDatabase', 'commit (or rollback on any error)', False),
        ('«Model»\nJobListing', '«Controller»\nListingController', 'new_id', True),
    ]:
        y += 36; s.msg(xs, a, b, y, label, reply)
    y += 60
    s.msg(xs, '«Controller»\nListingController', 'Recruiter', y, 'redirect to /recruiter/listings/<new_id>/edit (Draft)', True)
    s.save('sd8_duplicate_listing.svg')


def sd9():
    s = Svg(1350, 700, 'SD9 – Application start-up and request routing: Application Factory (1B) and Blueprints (1A)')
    xs = s.seq([('gunicorn / test', 'core'), ('«Factory»\ncreate_app', 'core'), ('«Config»\nget_config', 'core'),
                ('«Flask»\napp', 'core'), ('«Blueprints»\nregister_blueprints', 'controller'), ('«Controller»\nany Blueprint', 'controller')], top=60)
    y = 170
    for a, b, label, reply in [
        ('gunicorn / test', '«Factory»\ncreate_app', 'create_app("production" | "testing" | …)', False),
        ('«Factory»\ncreate_app', '«Config»\nget_config', 'get_config(name or APP_ENV)', False),
        ('«Config»\nget_config', '«Factory»\ncreate_app', 'ProductionConfig / TestingConfig / DevelopmentConfig', True),
        ('«Factory»\ncreate_app', '«Flask»\napp', 'Flask(); config.from_object(cls)', False),
        ('«Factory»\ncreate_app', '«Factory»\ncreate_app', '_check_configuration: strong key / *_test DB', False),
        ('«Factory»\ncreate_app', '«Blueprints»\nregister_blueprints', 'register_blueprints(app)', False),
        ('«Blueprints»\nregister_blueprints', '«Flask»\napp', 'register auth, student, recruiter, shared blueprints (11)', False),
        ('«Factory»\ncreate_app', '«Flask»\napp', 'before_request: CSRF + role by domain; after_request: headers', False),
        ('«Factory»\ncreate_app', 'gunicorn / test', 'app (new, independent instance)', True),
    ]:
        s.msg(xs, a, b, y, label, reply); y += 40 if a != b else 44
    y += 10
    s.frame(40, y - 10, 1270, 120, 'loop', '[each HTTP request]')
    s.msg(xs, 'gunicorn / test', '«Flask»\napp', y + 30, 'request', False)
    s.msg(xs, '«Flask»\napp', '«Controller»\nany Blueprint', y + 66, 'guard passed → blueprint view function', False)
    s.msg(xs, '«Controller»\nany Blueprint', 'gunicorn / test', y + 98, 'response', True)
    s.save('sd9_app_factory_startup.svg')


def sd10():
    s = Svg(1400, 720, 'SD10 – Upload a résumé (FR-09): Adapter for pypdf and the résumé file repository')
    xs = s.seq([('Student', 'actor'), ('«Controller»\nApplicationController', 'controller'), ('«Model»\nResume', 'model'),
                ('«Adapter»\nPypdfAdapter', 'core'), ('«library»\npypdf.PdfReader', 'db'),
                ('«Repository»\nResumeFileRepository', 'repository'), ('«Model»\nStudent', 'model'),
                ('«Repository»\nStudentRepository', 'repository')], top=60)
    y = 170
    for a, b, label, reply in [
        ('Student', '«Controller»\nApplicationController', 'POST /my-applications/resume (PDF)', False),
        ('«Controller»\nApplicationController', '«Model»\nResume', 'check_upload(upload)', False),
        ('«Model»\nResume', '«Model»\nResume', 'extension, size ≤ 5 MB, %PDF- header', False),
        ('«Model»\nResume', '«Adapter»\nPypdfAdapter', 'is_readable(stream)', False),
        ('«Adapter»\nPypdfAdapter', '«library»\npypdf.PdfReader', 'PdfReader(stream, strict=True)', False),
        ('«library»\npypdf.PdfReader', '«Adapter»\nPypdfAdapter', 'pages, is_encrypted, trailer (or exception)', True),
        ('«Adapter»\nPypdfAdapter', '«Model»\nResume', 'True / False', True),
        ('«Model»\nResume', '«Controller»\nApplicationController', '(ok, error)', True),
        ('«Controller»\nApplicationController', '«Model»\nResume', 'store(upload, UPLOAD_FOLDER)', False),
        ('«Model»\nResume', '«Repository»\nResumeFileRepository', 'save(upload, folder): random name', False),
        ('«Controller»\nApplicationController', '«Model»\nStudent', 'add_resume(student_id, name, path)', False),
        ('«Model»\nStudent', '«Repository»\nStudentRepository', 'add_resume(...) → INSERT INTO resumes', False),
    ]:
        s.msg(xs, a, b, y, label, reply); y += 38 if a != b else 42
    s.frame(40, y - 4, 1330, 56, 'opt', '[row could not be saved]')
    s.msg(xs, '«Controller»\nApplicationController', '«Model»\nResume', y + 34, 'discard(path) → ResumeFileRepository.delete', False)
    s.save('sd10_resume_upload_adapter.svg')


if __name__ == '__main__':
    sd7(); sd8(); sd9(); sd10()
