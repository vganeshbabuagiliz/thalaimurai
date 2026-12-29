from datetime import datetime, timedelta, timezone
from unittest.mock import Mock
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from app.main import create_app
from app.models import Base, EmailChallenge, EmailRate, AuthSession, Museum, Membership, User, ViewerInvitation
from app.email_auth import ISSUER, normalize_email

ORIGIN="http://localhost:3000"
SECRET="synthetic-otp-test-secret-at-least-32-characters"

@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setenv("EMAIL_OTP_ENABLED","1")
    for key in ("SMTP_HOST","SMTP_FROM","SMTP_USERNAME","SMTP_PASSWORD"):
        monkeypatch.setenv(key,"synthetic")
    app=create_app('sqlite:///'+str(tmp_path/'otp.db'),SECRET,ORIGIN,run_worker=False)
    Base.metadata.create_all(app.state.engine)
    sent=[]
    app.state.send_login_code=lambda email,code: sent.append((email,code))
    with TestClient(app) as client:
        csrf=client.get('/api/v1/auth/options').json()['csrf_token']
        yield app,client,{'Origin':ORIGIN,'X-CSRF-Token':csrf},sent

def start(client,headers,email='curator@example.test',next='/'):
    return client.post('/api/v1/auth/email/start',json={'email':email,'next':next},headers=headers)

def verify(client,headers,code):
    return client.post('/api/v1/auth/email/verify',json={'code':code},headers=headers)

def test_login_no_plaintext_code_and_replay(setup):
    app,c,h,sent=setup
    response=start(c,h,email=' Curator@EXAMPLE.test ')
    assert response.status_code==200 and response.json()['expires_in']==300
    assert sent[0][0]=='curator@example.test'
    code=sent[0][1]
    assert code not in response.text and code not in str(c.cookies)
    with app.state.sessions() as db:
        row=db.scalar(select(EmailChallenge))
        assert row.code_hash!=code and len(row.code_hash)==64
    assert verify(c,h,code).status_code==200
    assert c.get('/api/v1/me').status_code==200
    fresh=c.get('/api/v1/auth/options').json()['csrf_token']
    assert verify(c,{**h,'X-CSRF-Token':fresh},code).status_code==401
    with app.state.sessions() as db:
        assert db.scalar(select(EmailChallenge)).consumed
        assert db.scalar(select(User)).issuer==ISSUER
        assert db.scalar(select(Membership)) is None

def test_csrf_and_bad_email(setup):
    _,c,h,sent=setup
    assert start(c,{}).status_code==403
    assert start(c,h,email='bad\r\nTo: other@example.test').status_code==422
    assert not sent

def test_expiry_and_five_attempts(setup):
    app,c,h,sent=setup
    start(c,h)
    wrong='999999' if sent[-1][1]!='999999' else '000000'
    for _ in range(5): assert verify(c,h,wrong).status_code==401
    assert verify(c,h,sent[-1][1]).status_code==401
    with app.state.sessions() as db:
        row=db.scalar(select(EmailChallenge));assert row.attempts==5
        row.attempts=0;row.expires_at=datetime.now(timezone.utc)-timedelta(seconds=1);db.commit()
    assert verify(c,h,sent[-1][1]).status_code==401

def test_browser_binding_and_resend_invalidates_old_code(setup):
    app,c,h,sent=setup
    start(c,h);old=sent[-1][1]
    with TestClient(app) as other:
        token=other.get('/api/v1/auth/options').json()['csrf_token']
        assert verify(other,{'Origin':ORIGIN,'X-CSRF-Token':token},old).status_code==401
    assert start(c,h).status_code==429
    with app.state.sessions() as db:
        db.scalar(select(EmailChallenge)).created_at=datetime.now(timezone.utc)-timedelta(seconds=61);db.commit()
    assert start(c,h).status_code==200
    # Even a coincidentally repeated random code is bound to a fresh browser secret.
    assert verify(c,h,sent[-1][1]).status_code==200

def test_failed_delivery_cannot_login_and_errors_are_sanitized(setup):
    app,c,h,sent=setup
    def fail(email,code):
        sent.append((email,code));raise RuntimeError('private-smtp-password-and-code')
    app.state.send_login_code=fail
    response=start(c,h)
    assert response.status_code==503 and 'private-smtp' not in response.text
    assert verify(c,h,sent[-1][1]).status_code==401

def test_creator_allowlist_and_session_revocation(setup,monkeypatch):
    app,c,h,sent=setup
    start(c,h);verify(c,h,sent[-1][1])
    token=c.get('/api/v1/auth/options').json()['csrf_token'];headers={**h,'X-CSRF-Token':token}
    assert c.post('/api/v1/museums',headers=headers,json={'title':'Test'}).status_code==403
    monkeypatch.setenv('MUSEUM_CREATOR_EMAILS','curator@example.test')
    assert c.post('/api/v1/museums',headers=headers,json={'title':'Test'}).status_code==201
    cookie=c.cookies.get('thalaimurai_session')
    assert c.post('/api/v1/auth/signout',headers=headers).status_code==200
    c.cookies.set('thalaimurai_session',cookie)
    assert c.get('/api/v1/me').status_code==401


@pytest.mark.parametrize('window', ['', 'invalid', '2099-01-01T00:00:00', '2000-01-01T00:00:00Z'])
def test_open_signup_invalid_or_expired_denies_creation(setup, monkeypatch, window):
    _, c, h, sent = setup
    monkeypatch.setenv('MUSEUM_CREATOR_EMAILS', '')
    monkeypatch.setenv('MUSEUM_OPEN_SIGNUP_UNTIL', window)
    start(c, h); verify(c, h, sent[-1][1])
    headers = {**h, 'X-CSRF-Token': c.get('/api/v1/auth/options').json()['csrf_token']}
    assert c.post('/api/v1/museums', headers=headers, json={'title': 'Test'}).status_code == 403


def test_open_signup_requires_login_expires_and_preserves_membership(setup, monkeypatch):
    _, c, h, sent = setup
    monkeypatch.setenv('MUSEUM_CREATOR_EMAILS', '')
    monkeypatch.setenv('MUSEUM_OPEN_SIGNUP_UNTIL', (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat())
    assert c.post('/api/v1/museums', headers=h, json={'title': 'Test'}).status_code == 401
    start(c, h); verify(c, h, sent[-1][1])
    headers = {**h, 'X-CSRF-Token': c.get('/api/v1/auth/options').json()['csrf_token']}
    created = c.post('/api/v1/museums', headers=headers, json={'title': 'Test'})
    assert created.status_code == 201
    museum_id = created.json()['id']
    monkeypatch.setenv('MUSEUM_OPEN_SIGNUP_UNTIL', '2000-01-01T00:00:00Z')
    assert c.post('/api/v1/museums', headers=headers, json={'title': 'Another'}).status_code == 403
    assert c.get(f'/api/v1/museums/{museum_id}/exhibits').status_code == 200
    monkeypatch.setenv('MUSEUM_CREATOR_EMAILS', 'curator@example.test')
    assert c.post('/api/v1/museums', headers=headers, json={'title': 'Allowed after expiry'}).status_code == 201

def test_disabled_provider_rejects_old_email_sessions(setup,monkeypatch):
    _,c,h,sent=setup
    start(c,h);verify(c,h,sent[-1][1])
    monkeypatch.setenv('EMAIL_OTP_ENABLED','0')
    assert c.get('/api/v1/me').status_code==401
    fresh=c.get('/api/v1/auth/options').json()['csrf_token']
    assert start(c,{**h,'X-CSRF-Token':fresh}).status_code==404

def test_hourly_rate_limit_and_external_redirect(setup):
    app,c,h,sent=setup
    assert start(c,h,next='https://evil.example/').status_code==200
    assert verify(c,h,sent[-1][1]).json()['url']=='/'
    with app.state.sessions() as db:
        for row in db.scalars(select(EmailRate)): row.count=1000
        db.scalar(select(EmailChallenge)).created_at=datetime.now(timezone.utc)-timedelta(seconds=61);db.commit()
    headers={**h,'X-CSRF-Token':c.get('/api/v1/auth/options').json()['csrf_token']}
    assert start(c,headers).status_code==429

def test_unredeemed_viewer_invitation_survives_rotation(setup):
    app,c,h,sent=setup
    from itsdangerous import TimestampSigner
    from base64 import b64encode
    import json
    with app.state.sessions() as db:
        owner=User(id='owner',issuer='test',subject='owner',display_name='Owner');db.add(owner);db.flush()
        db.add(Museum(id='museum',owner_id='owner',title='Test'));db.flush()
        db.add(ViewerInvitation(id='invite',museum_id='museum',token_hash='a'*64,expires_at=datetime.now(timezone.utc)+timedelta(days=1)));db.commit()
    payload=b64encode(json.dumps({'csrf':h['X-CSRF-Token'],'viewer_invite':'invite'}).encode())
    c.cookies.set('thalaimurai_session',TimestampSigner(SECRET).sign(payload).decode(),domain='testserver.local',path='/')
    start(c,h)
    assert verify(c,h,sent[-1][1]).json()['url']=='/join'

def test_smtp_uses_verified_tls_and_no_debug(monkeypatch):
    from app.email_auth import smtp_send
    smtp=Mock();context=Mock();context.__enter__=Mock(return_value=smtp);context.__exit__=Mock(return_value=False)
    factory=Mock(return_value=context)
    monkeypatch.setattr('app.email_auth.smtplib.SMTP',factory)
    for key,value in {'SMTP_HOST':'smtp.example.test','SMTP_FROM':'login@example.test','SMTP_USERNAME':'user','SMTP_PASSWORD':'secret'}.items():monkeypatch.setenv(key,value)
    smtp_send('user@example.test','123456')
    factory.assert_called_once_with('smtp.example.test',587,timeout=15)
    assert smtp.starttls.call_args.kwargs['context'].check_hostname
    smtp.set_debuglevel.assert_not_called()
