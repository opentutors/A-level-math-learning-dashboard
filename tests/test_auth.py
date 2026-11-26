"""Unit tests for password strength, confirmation, email link verification, and User Space security."""

from core.auth import (
    authenticate_user_detailed,
    change_user_password,
    register_user,
    resend_verification_email,
    validate_password_strength,
    verify_email_token,
)
from core.database import UserNote, get_session, init_db


def test_password_strength_rules():
    assert validate_password_strength("Abc123")[0] is True
    assert validate_password_strength("Maths2026")[0] is True

    # Missing uppercase
    ok, missing = validate_password_strength("maths2026")
    assert ok is False and any("uppercase" in m for m in missing)

    # Missing lowercase
    ok, missing = validate_password_strength("MATHS2026")
    assert ok is False and any("lowercase" in m for m in missing)

    # Missing number
    ok, missing = validate_password_strength("MathsOnly")
    assert ok is False and any("number" in m for m in missing)

    # Too short
    ok, missing = validate_password_strength("Aa1")
    assert ok is False and any("6 characters" in m for m in missing)


def test_registration_confirmation_and_email_verification_flow(tmp_path):
    db_url = f"sqlite:///{(tmp_path / 'auth_verify.db').as_posix()}"
    init_db(db_url)

    # Mismatched confirm password rejected
    ok_mm, msg_mm, _, _, _ = register_user(
        email="jamie@school.uk",
        display_name="Jamie Lee",
        password="MathPass1",
        confirm_password="MathPass2",
        role="student",
        database_url=db_url,
    )
    assert ok_mm is False
    assert "do not match" in msg_mm.lower()

    # Valid registration creates unverified user + verification URL
    ok, msg, user, verify_url, mode = register_user(
        email="jamie@school.uk",
        display_name="Jamie Lee",
        password="MathPass1",
        confirm_password="MathPass1",
        role="student",
        database_url=db_url,
    )
    assert ok is True
    assert user is not None and user.is_verified is False
    assert verify_url and "?verify_token=" in verify_url
    assert mode == "local_preview"

    # Login blocked BEFORE email link is clicked
    logged_in, err = authenticate_user_detailed("jamie@school.uk", "MathPass1", database_url=db_url)
    assert logged_in is None
    assert err == "UNVERIFIED"

    # Clicking verification link activates account
    token = verify_url.split("verify_token=")[1]
    v_ok, _, v_user = verify_email_token(token, database_url=db_url)
    assert v_ok is True
    assert v_user is not None and v_user.is_verified is True

    # Re-using the same token fails safely
    v_ok_again, _, _ = verify_email_token(token, database_url=db_url)
    assert v_ok_again is False

    # Login succeeds AFTER verification
    logged_in2, err2 = authenticate_user_detailed("jamie@school.uk", "MathPass1", database_url=db_url)
    assert logged_in2 is not None and err2 is None
    assert logged_in2.display_name == "Jamie Lee"

    # Password change enforces strength & confirmation
    pw_bad, _ = change_user_password(logged_in2.id, "MathPass1", "weakpw", "weakpw", database_url=db_url)
    assert pw_bad is False
    pw_ok, _ = change_user_password(logged_in2.id, "MathPass1", "NewPass99", "NewPass99", database_url=db_url)
    assert pw_ok is True
    assert authenticate_user_detailed("jamie@school.uk", "NewPass99", database_url=db_url)[0] is not None

    # Personal User Space notes persistence
    with get_session(db_url) as session:
        session.add(UserNote(user_id=logged_in2.id, title="Chain Rule", content="$\\frac{dy}{dx} = f'(g(x))g'(x)$"))
        session.commit()
        assert session.query(UserNote).filter_by(user_id=logged_in2.id).count() == 1


def test_teacher_invite_code_and_resend_verification(tmp_path, monkeypatch):
    monkeypatch.setenv("TEACHER_INVITE_CODE", "SECRET-STAFF-99")
    db_url = f"sqlite:///{(tmp_path / 'auth_teacher.db').as_posix()}"
    init_db(db_url)

    ok_bad, msg_bad, _, _, _ = register_user(
        email="newteacher@school.uk",
        display_name="Mr. Evans",
        password="StaffPass1",
        confirm_password="StaffPass1",
        role="teacher",
        invite_code="WRONG-CODE",
        database_url=db_url,
    )
    assert ok_bad is False
    assert "invite code" in msg_bad.lower()

    ok_good, _, u_good, url1, _ = register_user(
        email="newteacher@school.uk",
        display_name="Mr. Evans",
        password="StaffPass1",
        confirm_password="StaffPass1",
        role="teacher",
        invite_code="SECRET-STAFF-99",
        database_url=db_url,
    )
    assert ok_good is True and u_good is not None and u_good.role == "teacher"

    # Resend generates a new valid token
    r_ok, _, url2, _ = resend_verification_email("newteacher@school.uk", database_url=db_url)
    assert r_ok is True and url2 and url2 != url1
    new_token = url2.split("verify_token=")[1]
    assert verify_email_token(new_token, database_url=db_url)[0] is True
