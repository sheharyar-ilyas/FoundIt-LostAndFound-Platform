from datetime import date
from io import BytesIO
from urllib.parse import urlsplit
from PIL import Image
from app.extensions import db
from app.models import Claim, Notification, Report, ReportFlag, User, VerificationToken
from .conftest import csrf, login


def report_data(client, kind='found', title='Black headphones'):
    return dict(csrf_token=csrf(client), kind=kind, title=title,
                category='Electronics', description='Black headphones with silver case',
                location='Main Library', item_date=date.today().isoformat())


def add_found_report(app, client, user_email='finder@student.test.edu'):
    login(client, user_email)
    result = client.post('/reports/new', data=report_data(client))
    assert result.status_code == 302
    with app.app_context():
        return db.session.query(Report).order_by(Report.id.desc()).first().id


def png_file():
    image = Image.new('RGB', (32, 32), 'red')
    stream = BytesIO()
    image.save(stream, format='PNG')
    stream.seek(0)
    return stream


def test_registration_and_email_verification(app, client, monkeypatch):
    import app.auth as auth
    links = []
    monkeypatch.setattr(auth, 'send_verification_email', lambda u, link: links.append(link))
    client.get('/auth/register')
    response = client.post('/auth/register', data={
        'csrf_token': csrf(client), 'name': 'Campus Student',
        'email': 'student@other.edu', 'password': 'Password123',
        'confirm_password': 'Password123'
    })
    assert response.status_code == 200
    with app.app_context():
        assert db.session.query(User).count() == 0
    response = client.post('/auth/register', data={
        'csrf_token': csrf(client), 'name': 'Campus Student',
        'email': 'student@student.test.edu', 'password': 'Password123',
        'confirm_password': 'Password123'
    })
    assert response.status_code == 302
    with app.app_context():
        user = db.session.query(User).filter_by(email='student@student.test.edu').first()
        assert user and not user.is_verified
    assert client.get('/reports/new').status_code == 302
    assert len(links) == 1
    response = client.get(urlsplit(links[0]).path)
    assert response.status_code == 302
    with app.app_context():
        assert db.session.query(User).filter_by(email='student@student.test.edu').first().is_verified
    assert client.get('/reports/new').status_code == 200
    assert client.get(urlsplit(links[0]).path).status_code == 302  # token cannot be reused


def test_claim_approval_notifications_and_private_messages(app, client, make_user):
    finder_id = make_user('finder@student.test.edu')
    claimant_id = make_user('claimant@student.test.edu')
    stranger_id = make_user('stranger@student.test.edu')
    admin_id = make_user('admin@staff.test.edu', admin=True)
    report_id = add_found_report(app, client)
    assert client.get(f'/reports/{report_id}').status_code == 200

    client.post('/auth/logout', data={'csrf_token': csrf(client)})
    login(client, 'claimant@student.test.edu')
    response = client.post(f'/claims/new/{report_id}', data={
        'csrf_token': csrf(client), 'explanation': 'The item has my initials inside the earcup.',
        'evidence': (png_file(), 'proof.png')
    }, content_type='multipart/form-data')
    assert response.status_code == 302
    with app.app_context():
        claim = db.session.query(Claim).first()
        claim_id = claim.id
        assert claim.status == 'pending' and claim.evidence_filename
        assert db.session.get(Report, report_id).status == 'claimed'
        assert db.session.query(Notification).filter_by(user_id=finder_id).count() == 1

    assert client.get(f'/claims/{claim_id}/evidence').status_code == 200
    response = client.post(f'/messages/claim/{claim_id}', data={
        'csrf_token': csrf(client), 'body': 'Please contact me through this conversation.'
    })
    assert response.status_code == 302
    client.post('/auth/logout', data={'csrf_token': csrf(client)})
    login(client, 'stranger@student.test.edu')
    assert client.get(f'/claims/{claim_id}').status_code == 403
    assert client.get(f'/claims/{claim_id}/evidence').status_code == 403
    assert client.get(f'/messages/claim/{claim_id}').status_code == 403
    assert client.post(f'/reports/{report_id}/status', data={'csrf_token': csrf(client), 'action': 'close'}).status_code == 403
    client.post('/auth/logout', data={'csrf_token': csrf(client)})
    login(client, 'admin@staff.test.edu')
    assert client.get('/admin/').status_code == 200
    # Admin can see ownership evidence but NOT private messages.
    assert client.get(f'/claims/{claim_id}/evidence').status_code == 200
    assert client.get(f'/messages/claim/{claim_id}').status_code == 403
    response = client.post(f'/admin/claims/{claim_id}/review', data={
        'csrf_token': csrf(client), 'decision': 'approve', 'note': 'Identifying details match.'
    })
    assert response.status_code == 302
    with app.app_context():
        assert db.session.get(Claim, claim_id).status == 'approved'
        assert db.session.get(Report, report_id).status == 'returned'
        assert db.session.query(Notification).filter_by(user_id=claimant_id).count() >= 1
    assert client.post(f'/admin/claims/{claim_id}/review', data={
        'csrf_token': csrf(client), 'decision': 'approve'
    }).status_code == 400


def test_flagged_reports_and_csrf(app, client, make_user):
    finder = make_user('finder@student.test.edu')
    make_user('student@student.test.edu')
    make_user('admin@staff.test.edu', admin=True)
    report_id = add_found_report(app, client)
    assert client.post(f'/reports/{report_id}/status', data={'action': 'close'}).status_code == 400
    client.post('/auth/logout', data={'csrf_token': csrf(client)})
    login(client, 'student@student.test.edu')
    assert client.post(f'/reports/{report_id}/flag', data={
        'csrf_token': csrf(client), 'reason': 'The picture is from a different source.'
    }).status_code == 302
    client.post('/auth/logout', data={'csrf_token': csrf(client)})
    login(client, 'admin@staff.test.edu')
    with app.app_context():
        flag_id = db.session.query(ReportFlag).first().id
    assert client.post(f'/admin/flags/{flag_id}/review', data={
        'csrf_token': csrf(client), 'decision': 'close'
    }).status_code == 302
    with app.app_context():
        assert db.session.get(Report, report_id).status == 'closed'
        assert db.session.get(ReportFlag, flag_id).status == 'resolved'
        assert db.session.query(Notification).filter_by(user_id=finder).count() >= 1
