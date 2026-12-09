import pytest
from app import create_app
from app.extensions import db
from app.models import User


@pytest.fixture
def app(tmp_path):
    application = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-secret",
        "SQLALCHEMY_DATABASE_URI": "sqlite://",
        "SQLALCHEMY_ENGINE_OPTIONS": {},
        "UPLOAD_ROOT": str(tmp_path / "uploads"),
        "ALLOWED_STUDENT_EMAIL_DOMAINS": ("student.test.edu",),
        "MAIL_MODE": "console",
    })
    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def make_user(app):
    def factory(email, *, admin=False):
        user = User(name=email.split('@')[0], email=email,
                    is_verified=True, is_admin=admin)
        user.set_password("Password123")
        db.session.add(user)
        db.session.commit()
        return user.id
    return factory


def login(client, email):
    client.get('/auth/login')
    with client.session_transaction() as sess:
        token = sess['csrf_token']
    return client.post('/auth/login', data={
        'csrf_token': token, 'email': email, 'password': 'Password123'
    })


def csrf(client):
    with client.session_transaction() as sess:
        return sess['csrf_token']
