from fastapi.testclient import TestClient
from tunnel_app.app import create_app

URL = 'https://hub.example.org'
PASSWORD = 'operator test secret only'
MEMBER = 'long fake passphrase for tests'


def auth(c, username, password, signup=False):
    data = dict(username=username, password=password)
    route = '/api/operator/login' if username == 'operator' else '/api/login'
    r = c.post('/api/signup' if signup else route, json=data)
    if r.is_success:
        c.headers['X-CSRF-Token'] = r.json()['csrf']
    return r


def test_separate_accounts(tmp_path):
    app = create_app(tmp_path, PASSWORD, {URL})
    with TestClient(app, base_url=URL, headers={'Origin': URL}) as c:
        assert c.post('/api/invitations', json={}).status_code == 404
        assert c.get('/operator/login').status_code == 200
        assert c.post('/api/login', json={'username':'operator','password':PASSWORD}).status_code == 401
        assert auth(c,'OPERATOR',MEMBER,True).status_code == 400
        assert auth(c,'Alice','short',True).status_code == 400
        assert auth(c,'operator',PASSWORD).is_success
        state = app.state.manager
        job = dict(id='sample', owner='operator', status='complete', created_at='today',
                   result=dict(subscriptions=[dict(name='test',label='Test',url='https://private.example')],panels=[]))
        state.jobs['sample'] = job
        assert c.get('/api/jobs/sample/download').is_success
        assert c.get('/api/jobs/sample/qr/test').is_success
        state.save({k:v for k,v in job.items() if k != 'owner'})
        assert auth(c,'operator',MEMBER,True).status_code == 400
        assert auth(c,'Alice',MEMBER,True).json()['username'] == 'alice'
        assert auth(c,'ALICE',MEMBER,True).status_code == 400
        assert c.post('/api/operator/login', json={'username':'alice','password':MEMBER}).status_code == 401
        assert c.get('/api/jobs').json()['jobs'] == []
        for path in ('', '/download', '/qr/test'):
            assert c.get('/api/jobs/sample'+path).status_code == 404
        assert c.post('/api/jobs/sample/cancel',json={}).status_code == 404
        assert b'private.example' not in (tmp_path/'job-sample.enc').read_bytes()
    db = (tmp_path/'accounts.sqlite3').read_bytes()
    assert all(v.encode() not in db for v in (PASSWORD,MEMBER))
    with TestClient(create_app(tmp_path,None,{URL}),base_url=URL,headers={'Origin':URL}) as c:
        assert auth(c,'alice',MEMBER).is_success
        assert c.get('/api/jobs/sample').status_code == 404
        assert auth(c,'operator',PASSWORD).is_success
        assert c.get('/api/jobs/sample').is_success
