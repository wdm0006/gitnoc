"""The Ignore link must carry a real repository path end to end.

The per-file Ignore action used to encode path separators as dashes and decode
them back, which corrupted every legitimately hyphenated name
(``requirements-dev.txt`` was stored as ``requirements/dev.txt``).  The route now
uses Flask's ``path`` converter, so these tests drive the real blueprint's URL
map: the value the template hands ``url_for`` has to come back out of the
matched URL unchanged, and reach the settings service verbatim.

``views.admin`` pulls in the WTForms stack; it is stubbed when that stack is not
installed so this module still runs on a bare ``pip install pytest Flask``.
Everything under test -- the route rule, the view, and the template's link
expression -- is the real thing either way.
"""
import os
import re
import sys
import types

import pytest

flask = pytest.importorskip("flask")


try:
    import flask_wtf  # noqa: F401
    _has_wtforms = True
except ImportError:
    _has_wtforms = False

if not _has_wtforms and "gitnoc.forms.public" not in sys.modules:
    _forms_stub = types.ModuleType("gitnoc.forms.public")

    class _Form:
        def __init__(self, *args, **kwargs):
            pass

        def validate_on_submit(self):
            return True

    _forms_stub.ActionForm = _Form
    _forms_stub.SettingsForm = _Form
    _forms_stub.ProfileForm = _Form
    _forms_stub.CreateProfileForm = _Form
    sys.modules["gitnoc.forms.public"] = _forms_stub

from gitnoc.views import admin as admin_view  # noqa: E402


TEMPLATE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    'gitnoc', 'templates', 'public', 'repo_detail.html',
)

NESTED_PATH = "src/my-app/main.py"


@pytest.fixture
def app():
    application = flask.Flask(__name__)
    application.secret_key = 'test'
    application.config['WTF_CSRF_ENABLED'] = False
    application.add_url_rule('/', 'metrics.metrics', lambda: '')
    application.register_blueprint(admin_view.blueprint)
    return application


def ignore_link_markup():
    """The template's Ignore-link line, so the test renders what ships."""
    with open(TEMPLATE) as f:
        lines = [line for line in f if 'admin.ignore_file' in line]
    assert len(lines) == 1, "expected exactly one Ignore link in %s" % TEMPLATE
    return lines[0]


@pytest.mark.parametrize("file_name", [
    "requirements-dev.txt",
    "docker-compose.yml",
    NESTED_PATH,
    "src/vendor/lib.py",
])
def test_ignore_url_round_trips_through_the_route(app, file_name):
    with app.test_request_context():
        url = flask.url_for('admin.ignore_file', file_name=file_name)

    endpoint, values = app.url_map.bind('localhost').match(url, method='POST')

    assert endpoint == 'admin.ignore_file'
    assert values == {'file_name': file_name}


def test_rendered_ignore_link_resolves_back_to_the_file(app):
    """Render the template's own link expression, then match the URL it built."""
    row = {'file_name': NESTED_PATH, 'loc': 10, 'owner': 'a', 'extension': 'py'}

    with app.test_request_context():
        markup = flask.render_template_string(ignore_link_markup(), x=row)

    action = re.search(r'action="([^"]+)"', markup).group(1)
    endpoint, values = app.url_map.bind('localhost').match(action, method='POST')

    assert endpoint == 'admin.ignore_file'
    assert values['file_name'] == NESTED_PATH


def test_view_hands_the_path_to_the_settings_service(app, monkeypatch):
    recorded = []
    monkeypatch.setattr(admin_view.settings_services, 'ignore_file',
                        lambda file_name: recorded.append(file_name) or True)

    with app.test_request_context():
        url = flask.url_for('admin.ignore_file', file_name=NESTED_PATH)
    response = app.test_client().post(url, query_string={'next': '/'})

    assert response.status_code == 302
    assert recorded == [NESTED_PATH]


@pytest.fixture
def ignored(monkeypatch):
    recorded = []
    monkeypatch.setattr(admin_view.settings_services, 'ignore_file',
                        lambda file_name: recorded.append(file_name) or True)
    return recorded


def test_get_does_not_ignore_a_file(app, ignored):
    assert app.test_client().get('/ignore_file/a.py/').status_code == 405
    assert ignored == []


@pytest.mark.skipif(not _has_wtforms, reason='needs Flask-WTF')
def test_post_without_csrf_token_does_not_ignore_a_file(app, ignored):
    app.config['WTF_CSRF_ENABLED'] = True
    assert app.test_client().post('/ignore_file/a.py/').status_code == 400
    assert ignored == []


@pytest.mark.parametrize('target', [
    'https://evil.example/', '//evil.example/', 'https:evil.example', 'javascript:alert(1)',
    'http://localhost@evil.example/', 'http://localhost.evil.example/',
])
def test_redirect_ignores_other_origins(app, ignored, target):
    response = app.test_client().post(
        '/ignore_file/a.py/', query_string={'next': target}, headers={'Referer': target})
    assert response.location == '/'


@pytest.mark.parametrize('target', ['///evil.example/', '/\\evil.example/'])
def test_redirect_never_leaves_a_scheme_relative_location(app, ignored, target):
    response = app.test_client().post('/ignore_file/a.py/', query_string={'next': target})
    assert response.location == '/' or response.location.startswith('http://localhost/')


def test_redirect_returns_to_the_referring_page(app, ignored):
    response = app.test_client().post(
        '/ignore_file/a.py/', headers={'Referer': 'http://localhost/repo_details/api/'})
    assert response.location == 'http://localhost/repo_details/api/'
