from app.models import User
from app.extensions import db


def test_create_student_makes_verified_user(app):
    runner = app.test_cli_runner()
    result = runner.invoke(args=["create-student", "--name", "Sam Lee", "--email", "sam@student.test.edu", "--password", "Password123"])
    assert result.exit_code == 0, result.output
    user = db.session.query(User).filter_by(email="sam@student.test.edu").one()
    assert user.is_verified and not user.is_admin
    bad = runner.invoke(args=["create-student", "--name", "X Y", "--email", "x@gmail.com", "--password", "Password123"])
    assert bad.exit_code != 0
