"""Authentication, strong password validation, email verification links, and session management."""

from __future__ import annotations

import os
import re
import secrets
from datetime import datetime, timedelta, timezone

import streamlit as st

from core.database import User, get_session, hash_password, init_db, verify_password
from core.email_service import build_verification_url, send_verification_email


def get_teacher_invite_code() -> str:
    return os.getenv("TEACHER_INVITE_CODE", "ALEVEL-TEACH-2026").strip()


def is_demo_login_enabled() -> bool:
    return os.getenv("ALLOW_DEMO_LOGIN", "true").strip().lower() in ("1", "true", "yes")


def validate_password_strength(password: str) -> tuple[bool, list[str]]:
    """Require >= 6 chars, at least 1 uppercase, 1 lowercase, and 1 digit."""
    errors: list[str] = []
    if len(password) < 6:
        errors.append("at least 6 characters")
    if not re.search(r"[A-Z]", password):
        errors.append("at least one uppercase letter (A-Z)")
    if not re.search(r"[a-z]", password):
        errors.append("at least one lowercase letter (a-z)")
    if not re.search(r"\d", password):
        errors.append("at least one number (0-9)")
    return len(errors) == 0, errors


def authenticate_user_detailed(
    email: str, password: str, database_url: str | None = None
) -> tuple[User | None, str | None]:
    """Authenticate a user and block sign-in if email is not verified yet."""
    with get_session(database_url) as session:
        user = session.query(User).filter(User.email == email.strip().lower()).first()
        if not user or not verify_password(password, user.password_hash):
            return None, "Invalid email or password."
        if not user.is_verified:
            return None, "UNVERIFIED"
        return user, None


def authenticate_user(email: str, password: str, database_url: str | None = None) -> User | None:
    user, _ = authenticate_user_detailed(email, password, database_url=database_url)
    return user


def register_user(
    email: str,
    display_name: str,
    password: str,
    confirm_password: str,
    role: str = "student",
    invite_code: str = "",
    database_url: str | None = None,
) -> tuple[bool, str, User | None, str | None, str]:
    """Register a new unverified user and generate/send an email verification link.

    Returns (ok, message, user, verify_url, delivery_mode).
    """
    clean_email = email.strip().lower()
    if not display_name.strip():
        return False, "Please enter your display name.", None, None, ""
    if not clean_email or "@" not in clean_email or "." not in clean_email.split("@")[-1]:
        return False, "Please enter a valid email address.", None, None, ""

    strong, missing = validate_password_strength(password)
    if not strong:
        return False, "Password must contain " + ", ".join(missing) + ".", None, None, ""

    if password != confirm_password:
        return False, "Password and Confirm Password do not match.", None, None, ""

    clean_role = role if role in ("student", "teacher") else "student"
    if clean_role == "teacher":
        expected_code = get_teacher_invite_code()
        if not expected_code or invite_code.strip() != expected_code:
            return (
                False,
                "Invalid Teacher Invite Code. Ask your administrator or register as a student.",
                None,
                None,
                "",
            )

    token = secrets.token_urlsafe(32)
    expires_at = datetime.now(timezone.utc) + timedelta(hours=24)

    with get_session(database_url) as session:
        if session.query(User).filter(User.email == clean_email).first():
            return False, "An account with this email already exists.", None, None, ""
        user = User(
            email=clean_email,
            display_name=display_name.strip(),
            password_hash=hash_password(password),
            role=clean_role,
            is_verified=False,
            verification_token=token,
            verification_expires_at=expires_at,
        )
        session.add(user)
        session.commit()
        session.refresh(user)

    verify_url = build_verification_url(token)
    sent, mode = send_verification_email(clean_email, user.display_name, verify_url)
    if sent:
        msg = f"Account created! We sent a verification link to **{clean_email}**. Please click it before signing in."
    else:
        msg = (
            f"Account created for **{clean_email}**! Click the verification link below to activate your account "
            f"(configure SMTP in `.env` to send real emails)."
        )
    return True, msg, user, verify_url, mode


def verify_email_token(token: str, database_url: str | None = None) -> tuple[bool, str, User | None]:
    """Activate a user account when they click their verification link."""
    clean_token = (token or "").strip()
    if not clean_token:
        return False, "Missing verification token.", None

    with get_session(database_url) as session:
        user = session.query(User).filter(User.verification_token == clean_token).first()
        if not user:
            return False, "Invalid or already-used verification link.", None

        now = datetime.now(timezone.utc)
        expires = user.verification_expires_at
        if expires is not None:
            if expires.tzinfo is None:
                expires = expires.replace(tzinfo=timezone.utc)
            if now > expires:
                return False, "This verification link has expired. Please request a new one on the Sign In tab.", None

        user.is_verified = True
        user.verification_token = None
        user.verification_expires_at = None
        session.commit()
        session.refresh(user)
        return True, f"Email verified for **{user.email}**! You can now sign in to your User Space.", user


def resend_verification_email(email: str, database_url: str | None = None) -> tuple[bool, str, str | None, str]:
    """Issue a fresh 24-hour verification link for an unverified account."""
    clean_email = email.strip().lower()
    with get_session(database_url) as session:
        user = session.query(User).filter(User.email == clean_email).first()
        if not user:
            return False, "No account found with that email.", None, ""
        if user.is_verified:
            return False, "This email is already verified — you can sign in now.", None, ""
        token = secrets.token_urlsafe(32)
        user.verification_token = token
        user.verification_expires_at = datetime.now(timezone.utc) + timedelta(hours=24)
        session.commit()
        display_name = user.display_name

    verify_url = build_verification_url(token)
    sent, mode = send_verification_email(clean_email, display_name, verify_url)
    if sent:
        return True, f"A fresh verification email has been sent to **{clean_email}**.", verify_url, mode
    return True, f"Fresh verification link generated for **{clean_email}** (local preview mode).", verify_url, mode


def change_user_password(
    user_id: int,
    current_password: str,
    new_password: str,
    confirm_password: str,
    database_url: str | None = None,
) -> tuple[bool, str]:
    """Change password inside User Space with full strength & confirmation checks."""
    strong, missing = validate_password_strength(new_password)
    if not strong:
        return False, "New password must contain " + ", ".join(missing) + "."
    if new_password != confirm_password:
        return False, "New password and confirmation do not match."

    with get_session(database_url) as session:
        user = session.get(User, user_id)
        if not user or not verify_password(current_password, user.password_hash):
            return False, "Current password is incorrect."
        user.password_hash = hash_password(new_password)
        session.commit()
    return True, "Password updated successfully!"


def _set_session_user(user: User) -> None:
    st.session_state["user"] = {
        "id": user.id,
        "email": user.email,
        "display_name": user.display_name,
        "role": user.role,
        "is_verified": bool(user.is_verified),
    }


def _handle_incoming_verification_link() -> None:
    """Detect ?verify_token=... in URL query params and verify the user immediately."""
    token = st.query_params.get("verify_token")
    if token:
        ok, msg, verified_user = verify_email_token(str(token))
        st.query_params.clear()
        st.session_state["verify_notice"] = (ok, msg)
        if ok and verified_user is not None:
            st.session_state["prefill_login_email"] = verified_user.email
            st.session_state.pop("pending_verify_preview", None)


def _render_login_gate() -> None:
    """Render full-page Sign In / Create Account gate with email verification workflow."""
    _, center, _ = st.columns([1, 1.7, 1])
    with center:
        st.title("📐 A-Level Maths Hub")
        st.caption("Sign in or create a verified account to access your personal User Space and learning dashboard.")

        # Display verification link outcome banner if user just clicked a link
        notice = st.session_state.pop("verify_notice", None)
        if notice:
            ok_v, msg_v = notice
            if ok_v:
                st.success(f"✅ {msg_v}")
            else:
                st.error(f"❌ {msg_v}")

        # Show local dev verification email preview card if user just signed up / resent without SMTP
        preview = st.session_state.get("pending_verify_preview")
        if preview:
            with st.container(border=True):
                st.markdown("#### 📧 Verification Email (Local Preview)")
                st.caption(
                    f"To: `{preview['email']}` · Click the link below to verify your email "
                    f"(or configure `SMTP_*` in `.env` to send real emails)."
                )
                st.markdown(f"👉 [**Click here to verify {preview['email']}**]({preview['url']})")
                st.code(preview["url"], language="text")

        tab_login, tab_signup = st.tabs(["🔐 Sign In", "✨ Create Account"])

        with tab_login:
            with st.form("login_gate_form"):
                email = st.text_input(
                    "Email",
                    value=st.session_state.get("prefill_login_email", ""),
                    placeholder="you@school.edu",
                )
                password = st.text_input("Password", type="password")
                submitted = st.form_submit_button("Sign In", type="primary", use_container_width=True)
                if submitted:
                    u, err = authenticate_user_detailed(email, password)
                    if u:
                        _set_session_user(u)
                        st.session_state.pop("pending_verify_preview", None)
                        st.session_state.pop("unverified_login_email", None)
                        st.rerun()
                    elif err == "UNVERIFIED":
                        st.session_state["unverified_login_email"] = email.strip().lower()
                        st.warning(
                            "📧 Your email address is not verified yet. Please click the verification link sent to your email."
                        )
                    else:
                        st.error(err or "Invalid email or password.")

            unverified_email = st.session_state.get("unverified_login_email")
            if unverified_email:
                if st.button(f"🔄 Resend Verification Link to {unverified_email}", use_container_width=True):
                    ok_r, msg_r, url_r, mode_r = resend_verification_email(unverified_email)
                    if ok_r:
                        st.info(msg_r)
                        if mode_r != "smtp" and url_r:
                            st.session_state["pending_verify_preview"] = {
                                "email": unverified_email,
                                "url": url_r,
                            }
                            st.rerun()
                    else:
                        st.error(msg_r)

        with tab_signup:
            st.caption(
                "Password requirements: **≥ 6 characters**, at least **1 uppercase letter (A-Z)**, "
                "**1 lowercase letter (a-z)**, and **1 number (0-9)**."
            )
            s_role = st.selectbox("Account Role", ["student", "teacher"], key="gate_signup_role")
            with st.form("signup_gate_form"):
                s_name = st.text_input("Full Name / Display Name", placeholder="e.g. Jamie Lee")
                s_email = st.text_input("Email Address", placeholder="jamie@school.edu")
                s_pw = st.text_input("Create Password", type="password")
                s_pw2 = st.text_input("Confirm Password", type="password")
                invite_code = ""
                if s_role == "teacher":
                    invite_code = st.text_input(
                        "Teacher Invite Code",
                        type="password",
                        help="Configured via TEACHER_INVITE_CODE in .env (default local code: ALEVEL-TEACH-2026).",
                    )
                created = st.form_submit_button("Sign Up & Send Verification Link", type="primary", use_container_width=True)
                if created:
                    ok, msg, new_user, verify_url, mode = register_user(
                        email=s_email,
                        display_name=s_name,
                        password=s_pw,
                        confirm_password=s_pw2,
                        role=s_role,
                        invite_code=invite_code,
                    )
                    if ok and new_user is not None:
                        st.success(msg)
                        if mode != "smtp" and verify_url:
                            st.session_state["pending_verify_preview"] = {
                                "email": new_user.email,
                                "url": verify_url,
                            }
                            st.rerun()
                    else:
                        st.error(msg)

        if is_demo_login_enabled():
            st.divider()
            st.caption("Quick Local Demo Access (disable in `.env` with `ALLOW_DEMO_LOGIN=false` before publishing):")
            d1, d2 = st.columns(2)
            if d1.button("📘 Try Demo Student", use_container_width=True):
                u = authenticate_user("student@alevel.edu", "student123")
                if u:
                    _set_session_user(u)
                    st.rerun()
            if d2.button("👩‍🏫 Try Demo Teacher", use_container_width=True):
                u = authenticate_user("teacher@alevel.edu", "teacher123")
                if u:
                    _set_session_user(u)
                    st.rerun()


def render_sidebar_account() -> dict:
    """Handle email verification links, enforce login gate, and render user sidebar card."""
    init_db()
    _handle_incoming_verification_link()

    if "user" not in st.session_state:
        _render_login_gate()
        st.stop()

    user = st.session_state["user"]

    with st.sidebar:
        st.markdown("### 🎓 A-Level Maths Hub")
        role_badge = "👩‍🏫 Teacher" if user["role"] == "teacher" else "📘 Student"
        st.markdown(f"{role_badge} · **{user['display_name']}**")
        st.caption(f"✅ Verified · {user['email']}")

        st.page_link("pages/0_User_Space.py", label="👤 My User Space", use_container_width=True)

        if st.button("🚪 Sign Out", use_container_width=True):
            for key in ("user", "active_quiz", "tutor_context"):
                st.session_state.pop(key, None)
            st.rerun()

        st.divider()

    return user
