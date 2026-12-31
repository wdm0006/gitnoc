"""Guard the Redis connection URLs compiled into ``gitnoc/settings.py``.

``manage.py runworker`` / ``runworker_dev`` hand ``REDIS_URL`` straight to
``redis.from_url``, which only accepts the ``redis``, ``rediss`` and ``unix``
schemes.  redis-py is not a CI dependency, so the check is done with
``urllib.parse`` instead of by connecting.
"""
import pytest
from urllib.parse import urlsplit

from gitnoc.settings import DockerConfig, LocalDevConfig

# The schemes redis-py's ``from_url`` accepts; anything else raises ValueError.
REDIS_SCHEMES = ('redis', 'rediss', 'unix')

CONFIGS = [
    ('LocalDevConfig', LocalDevConfig),
    ('DockerConfig', DockerConfig),
]


@pytest.mark.parametrize('name, config', CONFIGS)
def test_redis_url_uses_a_scheme_redis_py_accepts(name, config):
    scheme = urlsplit(config.REDIS_URL).scheme
    assert scheme in REDIS_SCHEMES, (
        '%s.REDIS_URL is %r; redis.from_url only accepts %s'
        % (name, config.REDIS_URL, ', '.join(s + '://' for s in REDIS_SCHEMES))
    )


@pytest.mark.parametrize('name, config', CONFIGS)
def test_redis_url_names_database_zero(name, config):
    # gitnoc.app enqueues on Redis(host=...), i.e. redis-py's default database
    # 0, so the worker's URL has to name the same database or the jobs the web
    # process enqueues are never consumed.
    assert urlsplit(config.REDIS_URL).path == '/0', (
        '%s.REDIS_URL is %r; it must name database 0 to share the queue with '
        'the enqueuing web process' % (name, config.REDIS_URL)
    )


@pytest.mark.parametrize('value', [None, ''])
def test_docker_requires_secret(monkeypatch, value):
    if value is None:
        monkeypatch.delenv('GITNOC_SECRET_KEY', raising=False)
    else:
        monkeypatch.setenv('GITNOC_SECRET_KEY', value)
    with pytest.raises(ValueError, match='Set GITNOC_SECRET_KEY'):
        DockerConfig()


@pytest.mark.parametrize('name, config', CONFIGS)
def test_secret_loaded_from_environment(monkeypatch, caplog, name, config):
    from flask import Flask

    for secret in ('first-test-secret', 'second-test-secret'):
        monkeypatch.setenv('GITNOC_SECRET_KEY', secret)
        app = Flask(__name__)
        app.config.from_object(config())
        assert app.config['SECRET_KEY'] == secret
        assert app.secret_key == secret
    assert not caplog.records


@pytest.mark.parametrize('value', [None, ''])
def test_development_generates_temporary_keys(monkeypatch, caplog, value):
    if value is None:
        monkeypatch.delenv('GITNOC_SECRET_KEY', raising=False)
    else:
        monkeypatch.setenv('GITNOC_SECRET_KEY', value)
    first, second = LocalDevConfig(), LocalDevConfig()
    assert first.SECRET_KEY != second.SECRET_KEY
    for key in (first.SECRET_KEY, second.SECRET_KEY):
        assert len(key) == 64
        assert all(char in '0123456789abcdef' for char in key)
    assert len(caplog.records) == 2
    assert all('GITNOC_SECRET_KEY' in record.message for record in caplog.records)
    assert first.SECRET_KEY not in caplog.text
    assert second.SECRET_KEY not in caplog.text


@pytest.mark.parametrize('name, config', CONFIGS)
def test_requests_for_other_hosts_are_rejected(monkeypatch, name, config):
    from flask import Flask

    monkeypatch.setenv('GITNOC_SECRET_KEY', 'test-secret')

    def status(host):
        app = Flask(__name__)
        app.add_url_rule('/', 'home', lambda: 'ok')
        app.config.from_object(config())
        return app.test_client().get('/', headers={'Host': host}).status_code

    monkeypatch.delenv('GITNOC_TRUSTED_HOSTS', raising=False)
    assert [status(h) for h in ('localhost:5050', '127.0.0.1:5050', 'rebind.example:5050')] == [200, 200, 400]
    monkeypatch.setenv('GITNOC_TRUSTED_HOSTS', 'gitnoc.internal, localhost')
    assert [status(h) for h in ('gitnoc.internal', 'localhost', '127.0.0.1')] == [200, 200, 400]


def test_compose_publishes_the_port_on_loopback_only():
    import os
    import re

    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'docker-compose.yml')
    with open(path) as f:
        ports = re.findall(r'^\s*-\s*"([\d.:]+)"$', f.read(), flags=re.M)
    assert ports == ['127.0.0.1:5050:5050']
