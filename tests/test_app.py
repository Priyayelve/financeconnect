import csv
from datetime import datetime, timedelta
import pytest
from finance import create_app
from finance.models import db, Space


@pytest.fixture
def app():
    return create_app(dict(TESTING=True, SECRET_KEY='test-only',
                           SQLALCHEMY_DATABASE_URI='sqlite:///:memory:'))


def start(client):
    state = client.get('/api/state').json
    headers = {'X-CSRF-Token': state['csrf']}
    assert client.post('/api/sandbox', headers=headers).status_code == 204
    state = client.get('/api/state').json
    assert not state['demo']
    return {'X-CSRF-Token': state['csrf']}


def test_demo(app):
    client = app.test_client()
    assert client.get('/').status_code == 200
    state = client.get('/api/state').json
    assert state['demo'] and len(state['transactions']) == 168
    headers = {'X-CSRF-Token': state['csrf']}
    assert client.post('/api/sandbox').status_code == 403
    for resource in ['transactions', 'budgets', 'goals']:
        assert client.post('/api/'+resource, headers=headers, json={}).status_code == 403
        assert client.delete('/api/'+resource+'/1', headers=headers).status_code == 403


purchase = dict(name='Market', day='2025-04-01', category_id=4, cents=1899)


def test_isolation_and_crud(app):
    a, b = app.test_client(), app.test_client()
    ha, hb = start(a), start(b)
    path = '/api/transactions'
    assert a.post(path, json=purchase, headers=hb).status_code == 403
    result = a.post(path, json=purchase, headers=ha)
    assert result.status_code == 201
    url = path + '/' + str(result.json['id'])
    assert b.get(url).status_code == 404
    assert b.delete(url, headers=hb).status_code == 404
    assert b.put(url, headers=hb, json=purchase).status_code == 404
    assert a.put(url, headers=ha, json=dict(purchase, cents=101)).json['cents'] == 101
    assert a.get(url).json['cents'] == 101
    assert a.delete(url, headers=ha).status_code == 204
    assert a.get(url).status_code == 404
    assert a.delete('/api/sandbox', headers=ha).status_code == 204
    assert a.get('/api/state').json['demo']
    assert not b.get('/api/state').json['demo']


@pytest.mark.parametrize('change', [dict(cents=0), dict(cents=True), dict(cents=1.11),
                                    dict(cents=-1), dict(day='2025-02-30'), dict(name=' '),
                                    dict(category_id=999), dict(name='<a>'*30)])
def test_validation(app, change):
    client = app.test_client()
    response = client.post('/api/transactions', headers=start(client), json=dict(purchase, **change))
    assert response.status_code == 400


def test_budget_and_goals(app):
    client = app.test_client()
    headers = start(client)
    budget = dict(month='2035-06', cents=24000, category_id=4)
    path = '/api/budgets'
    assert client.post(path, headers=headers, json=dict(budget, category_id=1)).status_code == 400
    assert client.post(path, headers=headers, json=budget).status_code == 201
    assert client.post(path, headers=headers, json=budget).status_code == 409
    goal = dict(name='Holiday', saved=25000, cents=20000)
    assert client.post('/api/goals', headers=headers, json=goal).status_code == 400
    goal['saved'] = 10000
    result = client.post('/api/goals', headers=headers, json=goal)
    assert result.status_code == 201
    goal['saved'] = 20000
    url = '/api/goals/' + str(result.json['id'])
    assert client.put(url, headers=headers, json=goal).json['saved'] == 20000


def test_csv(app):
    client = app.test_client()
    headers = start(client)
    client.post('/api/transactions', headers=headers, json=dict(purchase, name='=1+2'))
    data = client.get('/api/report.csv?month=2025-04')
    assert data.mimetype == 'text/csv'
    rows = list(csv.reader(data.text.splitlines()))
    assert ['2025-04-01', "'=1+2", 'Groceries', 'expense', '18.99'] in rows
    assert all(row[0].startswith('2025-04') for row in rows[1:])


@pytest.mark.parametrize('rate,payment', [(0, 16667), (600, 19333)])
def test_loan(app, rate, payment):
    client = app.test_client()
    headers = {'X-CSRF-Token': client.get('/api/state').json['csrf']}
    data = dict(cents=1000000, months=60, basis_points=rate)
    result = client.post('/api/loan', headers=headers, json=data).json
    assert result['payment'] == payment
    assert result['schedule'][-1]['balance'] == 0
    assert sum(r['principal'] for r in result['schedule']) == data['cents']
    assert sum(r['payment'] for r in result['schedule']) == data['cents'] + result['interest']
    assert client.post('/api/loan', headers=headers, json=dict(data, months=0)).status_code == 400


def test_expiry(app):
    client = app.test_client()
    headers = start(client)
    with app.app_context():
        Space.query.filter(Space.id != 'demo').one().expires = datetime.utcnow() - timedelta(days=1)
        db.session.commit()
    assert client.post('/api/transactions', headers=headers, json=purchase).status_code == 403
    assert client.get('/api/state').json['demo']


def test_all_mutations_require_token(app):
    client = app.test_client()
    start(client)
    state = client.get('/api/state').json
    for resource in ('transactions', 'budgets', 'goals'):
        path = '/api/' + resource
        record = state[resource][0]
        url = path + '/' + str(record['id'])
        assert client.post(path, json=record).status_code == 403
        assert client.put(url, json=record).status_code == 403
        assert client.delete(url).status_code == 403
    assert client.delete('/api/sandbox').status_code == 403
    assert client.post('/api/loan', json={}).status_code == 403


def test_demo_ownership_and_expired_copy_cleanup(app):
    visitor, demo = app.test_client(), app.test_client()
    original = demo.get('/api/state').json
    token = {'X-CSRF-Token': original['csrf']}
    assert demo.delete('/api/sandbox', headers=token).status_code == 403
    auth = start(visitor)
    copy = visitor.get('/api/state').json
    for resource in ('transactions', 'budgets', 'goals'):
        row = original[resource][0]
        url = f"/api/{resource}/{row['id']}"
        assert demo.put(url, headers=token, json=row).status_code == 403
        assert visitor.delete(url, headers=auth).status_code == 404
        private = copy[resource][0]
        private_url = f"/api/{resource}/{private['id']}"
        assert visitor.put(private_url, headers=auth, json=dict(private, space_id='demo')).status_code == 200
        assert demo.get(private_url).status_code == 404
    with app.app_context():
        space = Space.query.filter(Space.id != 'demo').one()
        assert timedelta(hours=23, minutes=59) < space.expires - datetime.utcnow() <= timedelta(days=1)
        space.expires = datetime.utcnow() - timedelta(seconds=1)
        db.session.commit()
    assert visitor.get('/api/state').json['demo']
    assert demo.get('/api/state').json == original
    start(demo)
    with app.app_context():
        assert Space.query.count() == 2


def test_limits_and_export_isolation(app):
    app.config.update(MAX_SANDBOXES=1, MAX_RECORDS=169)
    a, b = app.test_client(), app.test_client()
    token = start(a)
    other = {'X-CSRF-Token': b.get('/api/state').json['csrf']}
    assert b.post('/api/sandbox', headers=other).status_code == 429
    record = dict(purchase, name='Private, "purchase"', cents=123)
    assert a.post('/api/transactions', headers=token, json=record).status_code == 201
    assert a.post('/api/transactions', headers=token, json=record).status_code == 429
    url = '/api/report.csv?month=2025-04'
    assert 'Private' not in b.get(url).text
    assert any(r[1] == record['name'] and r[-1] == '1.23'
               for r in csv.reader(a.get(url).text.splitlines()))
    assert a.get('/api/report.csv?month=2025-13').status_code == 400


def test_production_configuration():
    config = dict(FINANCE_ENV='production', SQLALCHEMY_DATABASE_URI='sqlite:///:memory:',
                  SECRET_KEY='', HOST_LIST='portfolio.example', DEBUG=False)
    with pytest.raises(RuntimeError):
        create_app(config)
    config['SECRET_KEY'] = 'testing-only-' * 4
    app = create_app(config)
    client = app.test_client()
    assert client.get('/api/state', base_url='https://other.example').status_code == 400
    response = client.get('/api/state', base_url='https://portfolio.example')
    assert response.status_code == 200
    assert all(flag in response.headers['Set-Cookie']
               for flag in ['__Host-financeconnect', 'Secure', 'HttpOnly', 'SameSite=Lax'])
    assert 'Strict-Transport-Security' in response.headers
    assert "frame-ancestors 'none'" in response.headers['Content-Security-Policy']


@pytest.mark.parametrize('bad', [None, True, 1.25, '200', -1, 0, 100_000_000_001])
def test_invalid_amounts(app, bad):
    client = app.test_client()
    auth = start(client)
    for resource, fields in [('goals', dict(name='Goal', saved=0)),
                             ('budgets', dict(category_id=4, month='2030-05')),
                             ('loan', dict(months=12, basis_points=600))]:
        response = client.post('/api/'+resource, headers=auth, json=dict(fields, cents=bad))
        assert response.status_code == 400


def test_render_restart(tmp_path, monkeypatch):
    import secrets
    host = 'portfolio-demo.onrender.com'
    url = 'https://' + host
    monkeypatch.setenv('RENDER_EXTERNAL_HOSTNAME', host)
    monkeypatch.delenv('TRUSTED_HOSTS', raising=False)
    monkeypatch.setenv('FINANCE_ENV', 'production')
    monkeypatch.setenv('SECRET_KEY', secrets.token_hex(32))

    def boot(filename):
        return create_app(dict(SQLALCHEMY_DATABASE_URI='sqlite:///' + str(tmp_path / filename)))

    first = boot('first.db').test_client()
    token = first.get('/api/state', base_url=url).json['csrf']
    assert first.post('/api/sandbox', base_url=url, headers={'X-CSRF-Token': token}).status_code == 204
    old = first.get('/api/state', base_url=url).json
    cookie = first.get_cookie('__Host-financeconnect', domain=host)
    assert cookie.secure and not old['demo']

    # The deployment has a fresh filesystem but the browser keeps its signed cookie.
    second = boot('fresh.db').test_client()
    second.set_cookie(cookie.key, cookie.value, domain=host)
    stale = second.post('/api/transactions', base_url=url, json=purchase,
                        headers={'X-CSRF-Token': old['csrf']})
    assert stale.status_code == 403 and stale.json['reset']
    second.set_cookie(cookie.key, cookie.value, domain=host)
    state = second.get('/api/state', base_url=url).json
    assert state['demo'] and state['csrf'] != old['csrf']
    assert len(state['transactions']) == 168
    assert len(state['budgets']) == 84 and len(state['goals']) == 3
    assert second.get('/', base_url='https://unrelated.onrender.com').status_code == 400
    auth = {'X-CSRF-Token': state['csrf']}
    assert second.post('/api/sandbox', base_url=url, headers=auth).status_code == 204
    assert not second.get('/api/state', base_url=url).json['demo']
    again = boot('fresh.db').test_client()
    assert len(again.get('/api/state', base_url=url).json['transactions']) == 168
