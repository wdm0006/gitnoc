"""``POST /settings`` has to reach ``update_profile`` on a modern Flask-WTF.

Two regressions hide behind the same symptom -- the settings page silently stops
saving:

* ``SettingsForm(request.form, csrf_enabled=False)`` was accepted verbatim by
  Flask-WTF 0.11.  From 0.14 the kwarg is ignored, CSRF stays on, and validation
  fails with ``{'csrf_token': ['The CSRF token is missing.']}`` unless
  ``settings.html``, which hand-rolls its form, renders the token.
* WTForms 3 calls ``validate(extra_validators=...)``, so a zero-argument
  ``SettingsForm.validate`` override raises ``TypeError`` from
  ``validate_on_submit``.

These tests post to the real blueprint with the real form class.
"""
import os
import re

import pytest

flask = pytest.importorskip("flask")
pytest.importorskip("flask_wtf")
pytest.importorskip("wtforms")

# Imported before ``views.admin`` so the real form class is the one the view binds.
from gitnoc.forms.public import SettingsForm  # noqa: E402
from gitnoc.views import admin as admin_view  # noqa: E402


PROFILE = {
    'profile_name': 'default',
    'project_dir': '/repos/',
    'extensions': [],
    'ignore_dir': [],
    'branch': 'master',
}

VALID_POST = {
    'project_directory': '/repos/',
    'extensions': 'py,js',
    'ignore_dir': 'vendor',
    'branch': 'main',
}


with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       'gitnoc', 'templates', 'public', 'settings.html')) as f:
    FORM = re.search(r'<form.*?</form>', f.read(), flags=re.S).group(0)


@pytest.fixture
def app():
    application = flask.Flask(__name__, static_folder=None)
    application.secret_key = 'test'
    application.register_blueprint(admin_view.blueprint)
    return application


@pytest.fixture
def recorded(monkeypatch):
    """Render only the settings form and capture the ``update_profile`` call."""
    calls = []
    monkeypatch.setattr(admin_view, 'render_wrapper', lambda template, **kwargs: flask.render_template_string(FORM, **kwargs))
    monkeypatch.setattr(admin_view.settings_services, 'get_settings', lambda: dict(PROFILE))
    monkeypatch.setattr(admin_view.settings_services, 'update_profile',
                        lambda *args: calls.append(args) or True)
    return calls


def test_settings_post_validates_and_updates_the_profile(app, recorded):
    """The form the shipped template posts, token included, has to go through."""
    client = app.test_client()
    token = re.search(r'name="csrf_token" type="hidden" value="([^"]+)"', client.get('/settings').text).group(1)
    response = client.post('/settings', data=dict(VALID_POST, csrf_token=token))

    assert response.status_code == 200
    assert recorded == [('/repos/', ['py', 'js'], ['vendor'], 'main')]


def test_settings_post_without_csrf_token_does_not_update_the_profile(app, recorded):
    response = app.test_client().post('/settings', data=VALID_POST)

    assert recorded == []
    assert 'The CSRF token is missing.' in response.text


def test_validate_takes_the_wtforms_3_signature(app):
    """WTForms 3 always passes ``extra_validators`` through to ``validate``."""
    with app.test_request_context('/settings', method='POST', data=VALID_POST):
        form = SettingsForm(flask.request.form, meta={'csrf': False})
        assert form.validate(extra_validators=None) is True
        assert form.errors == {}


def test_settings_get_does_not_update_the_profile(app, recorded):
    response = app.test_client().get('/settings')

    assert response.status_code == 200
    assert recorded == []
