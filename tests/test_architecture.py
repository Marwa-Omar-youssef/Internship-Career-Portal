"""Maintainability (layered MVC) checks, done by reading the source code.

Rules (Bonus 1C, Repository Pattern):
  * Repositories (src/repositories) hold all SQL and résumé file I/O.
  * Models keep the business rules and call repositories; they never import the
    database module or contain SQL.
  * Controllers call models only: no SQL, no Database, no repositories.
  * Models, repositories and core helpers never depend on Flask request state or on controllers.
  * Only src/core/db_singleton.py opens MySQL connections.
  * Every controller blueprint is registered with the application.

Known exceptions are listed in CONTROLLER_DB_EXCEPTIONS. Each one is existing
code owned by another team member; remove an entry when that code moves into a model.
"""
import ast
import re
from pathlib import Path

import pytest

from src.app import create_app
from src.config import Config

SRC = Path(__file__).resolve().parents[1] / 'src'
CONTROLLERS = sorted((SRC / 'controllers').glob('*_controller.py'))
MODELS = sorted(p for p in (SRC / 'models').glob('*.py') if p.name != '__init__.py')
REPOSITORIES = sorted(p for p in (SRC / 'repositories').glob('*.py') if p.name != '__init__.py')
CORE = sorted(p for p in (SRC / 'core').glob('*.py') if p.name != '__init__.py')

# Upper-case keywords only (the project's SQL style), so English text such as
# "select a role from the list" in flash messages is not mistaken for a query.
SQL_STATEMENT = re.compile(
    r'\b(SELECT\s[\s\S]+?\sFROM\s+\w+|INSERT\s+(IGNORE\s+)?INTO\s+\w+'
    r'|UPDATE\s+\w+[\s\S]*?\sSET\s|DELETE\s+FROM\s+\w+)')
DB_MODULE = 'src.core.db_singleton'

# Pure functions a model may import from web libraries: they read no request state.
MODEL_PURE_HELPERS = {
    ('werkzeug.utils', 'secure_filename'),  # ResumeFileRepository.save(): safe original file name (FR-09)
}

# file name -> kinds of rule breaks tolerated there (see module docstring).
CONTROLLER_DB_EXCEPTIONS = {}


def parse(path):
    return ast.parse(path.read_text(encoding='utf-8'), filename=str(path))


def imported_modules(tree):
    """(module, imported name or None, line) for every import, including ones inside functions."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name, None, node.lineno
        elif isinstance(node, ast.ImportFrom) and node.module:
            for alias in node.names:
                yield node.module, alias.name, node.lineno


def string_literals(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            yield node.value, node.lineno


def controller_db_problems(path):
    """(kind, description) for each way the controller reaches the database itself."""
    tree = parse(path)
    problems = []
    for module, name, line in imported_modules(tree):
        if module == DB_MODULE:
            problems.append(('db helper', f'line {line}: imports {name or module} from {DB_MODULE}'))
        if module.startswith('src.repositories'):
            problems.append(('repository', f'line {line}: imports {module}; call a model instead'))
        if module.startswith('mysql') and not module.startswith('mysql.connector.errors'):
            problems.append(('db helper', f'line {line}: imports {module}'))
    for node in ast.walk(tree):
        if (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
                and node.value.id == 'Database'):
            problems.append(('db helper', f'line {node.lineno}: uses Database.{node.attr}'))
    for text, line in string_literals(tree):
        if SQL_STATEMENT.search(text):
            problems.append(('sql', f'line {line}: SQL statement {text[:40]!r}'))
    return problems


@pytest.mark.parametrize('path', CONTROLLERS, ids=lambda p: p.name)
def test_controllers_leave_storage_to_models(path):
    tolerated = CONTROLLER_DB_EXCEPTIONS.get(path.name, set())

    problems = [text for kind, text in controller_db_problems(path) if kind not in tolerated]

    assert not problems, f'{path.name} should call a model method instead: {problems}'


def test_listed_exceptions_still_refer_to_existing_controllers():
    names = {path.name for path in CONTROLLERS}
    assert set(CONTROLLER_DB_EXCEPTIONS) <= names


@pytest.mark.parametrize('path', MODELS, ids=lambda p: p.name)
def test_models_leave_sql_and_connections_to_repositories(path):
    tree = parse(path)
    problems = [f'line {line}: imports {module}' for module, _name, line in imported_modules(tree)
                if module == DB_MODULE]
    problems += [f'line {line}: SQL statement {text[:40]!r}' for text, line in string_literals(tree)
                 if SQL_STATEMENT.search(text)]

    assert not problems, f'{path.name} should call a repository instead: {problems}'


@pytest.mark.parametrize('path', sorted(SRC.rglob('*.py')), ids=lambda p: str(p.relative_to(SRC)))
def test_sql_appears_only_in_repositories(path):
    if path in REPOSITORIES or path.name == 'db_singleton.py':
        return
    problems = [f'line {line}: {text[:40]!r}' for text, line in string_literals(parse(path))
                if SQL_STATEMENT.search(text)]

    assert not problems, f'{path.relative_to(SRC)} contains SQL: {problems}'


def test_every_model_with_stored_data_has_a_repository():
    assert {p.stem for p in REPOSITORIES} >= {
        'base', 'user_repository', 'student_repository', 'recruiter_repository',
        'skill_repository', 'job_listing_repository', 'application_repository',
        'interview_repository', 'notification_repository', 'favorite_repository',
        'evaluation_note_repository', 'resume_repository',
    }


@pytest.mark.parametrize('path', MODELS + REPOSITORIES + CORE, ids=lambda p: f'{p.parent.name}/{p.name}')
def test_models_and_core_do_not_depend_on_controllers_or_request_state(path):
    problems = []
    for module, name, line in imported_modules(parse(path)):
        if module.startswith('src.controllers') or module == 'src.app':
            problems.append(f'line {line}: imports {module}')
        if (path in MODELS + REPOSITORIES and module.split('.')[0] in {'flask', 'werkzeug'}
                and (module, name) not in MODEL_PURE_HELPERS):
            problems.append(f'line {line}: model imports {module}.{name or ""}')
        if path in REPOSITORIES and module.startswith('src.models'):
            problems.append(f'line {line}: repository imports {module}')
        if path in CORE and module.startswith('src.models'):
            problems.append(f'line {line}: core helper imports {module}')

    assert not problems, f'{path.name}: {problems}'


@pytest.mark.parametrize('path', sorted(SRC.rglob('*.py')), ids=lambda p: str(p.relative_to(SRC)))
def test_only_the_database_singleton_creates_connections(path):
    """Models borrow pooled connections from Database; nothing else talks to the driver."""
    if path.name == 'db_singleton.py':
        return
    # Catching mysql.connector.errors is fine; creating connections or pools is not.
    problems = [f'line {line}: imports {module}{"." + name if name else ""}'
                for module, name, line in imported_modules(parse(path))
                if module.startswith('mysql') and not module.startswith('mysql.connector.errors')]

    assert not problems, f'{path.relative_to(SRC)}: {problems}'


def test_every_controller_blueprint_is_registered():
    class TestConfig(Config):
        TESTING = True
        SECRET_KEY = 'architecture-test-secret'

    registered = set(create_app(TestConfig).blueprints)
    defined = set()
    for path in CONTROLLERS:
        for node in ast.walk(parse(path)):
            if (isinstance(node, ast.Call) and getattr(node.func, 'id', None) == 'Blueprint'
                    and node.args and isinstance(node.args[0], ast.Constant)):
                defined.add(node.args[0].value)

    assert len(defined) == len(CONTROLLERS)
    assert defined <= registered, f'not registered in create_app(): {sorted(defined - registered)}'
