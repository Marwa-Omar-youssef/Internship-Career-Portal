"""Controllers, one Flask Blueprint per feature area (Bonus 1A).

BLUEPRINT_DOMAINS groups the blueprints by who uses them. create_app() registers
them with register_blueprints(), and the role guard in src/app.py uses the same
groups to decide which role may open each page.
"""
from src.controllers.applicant_controller import bp as applicant_bp
from src.controllers.application_controller import bp as application_bp
from src.controllers.auth_controller import bp as auth_bp
from src.controllers.interview_controller import bp as interview_bp
from src.controllers.listing_controller import bp as listing_bp
from src.controllers.notification_controller import bp as notification_bp
from src.controllers.opportunity_controller import bp as opportunity_bp
from src.controllers.profile_controller import bp as profile_bp
from src.controllers.recruiter_controller import bp as recruiter_bp
from src.controllers.skill_gap_controller import bp as skill_gap_bp
from src.controllers.student_controller import bp as student_bp

BLUEPRINT_DOMAINS = {
    # Login, registration and logout: open to everyone.
    'auth': (auth_bp,),
    # Pages for Students only.
    'student': (student_bp, opportunity_bp, application_bp, skill_gap_bp),
    # Pages for Recruiters only.
    'recruiter': (recruiter_bp, listing_bp, applicant_bp, interview_bp),
    # Shared by both roles (each page checks the role it needs).
    'shared': (profile_bp, notification_bp),
}


def blueprint_names(domain):
    return {bp.name for bp in BLUEPRINT_DOMAINS[domain]}


def register_blueprints(app):
    for blueprints in BLUEPRINT_DOMAINS.values():
        for blueprint in blueprints:
            app.register_blueprint(blueprint)
