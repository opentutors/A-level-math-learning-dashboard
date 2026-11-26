"""Email delivery helper for account verification links (SMTP + local dev preview fallback)."""

from __future__ import annotations

import os
import smtplib
from email.message import EmailMessage


def build_verification_url(token: str) -> str:
    base_url = os.getenv("APP_BASE_URL", "http://localhost:8501").strip().rstrip("/")
    return f"{base_url}/?verify_token={token}"


def is_smtp_configured() -> bool:
    return bool(
        os.getenv("SMTP_HOST", "").strip()
        and os.getenv("SMTP_USER", "").strip()
        and os.getenv("SMTP_PASSWORD", "").strip()
    )


def send_verification_email(to_email: str, display_name: str, verify_url: str) -> tuple[bool, str]:
    """Send a verification email with clickable link via SMTP if configured.

    Returns (sent_via_smtp, status_message_or_mode):
      - (True, "smtp") when delivered via SMTP server
      - (False, "local_preview") when SMTP is not configured (safe local dev fallback)
      - (False, "smtp_error: ...") if SMTP is configured but delivery failed
    """
    if not is_smtp_configured():
        return False, "local_preview"

    host = os.getenv("SMTP_HOST", "").strip()
    port = int(os.getenv("SMTP_PORT", "587").strip() or "587")
    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASSWORD", "").strip()
    sender = os.getenv("SMTP_FROM", "").strip() or user

    msg = EmailMessage()
    msg["Subject"] = "Verify your A-Level Maths Hub account"
    msg["From"] = sender
    msg["To"] = to_email
    msg.set_content(
        f"Hello {display_name},\n\n"
        f"Thank you for signing up for A-Level Maths Hub!\n"
        f"Please verify your email address by clicking the link below (valid for 24 hours):\n\n"
        f"{verify_url}\n\n"
        f"If you did not create this account, you can safely ignore this email.\n"
    )
    msg.add_alternative(
        f"""
        <html>
          <body style="font-family: Arial, sans-serif; color: #111827; line-height: 1.6;">
            <h2>Welcome to A-Level Maths Hub, {display_name}!</h2>
            <p>Please confirm your email address to activate your account and unlock your personal User Space:</p>
            <p style="margin: 24px 0;">
              <a href="{verify_url}" style="background:#2563EB;color:#ffffff;padding:12px 20px;border-radius:6px;text-decoration:none;font-weight:600;">
                Verify Email Address
              </a>
            </p>
            <p style="font-size: 13px; color: #6B7280;">
              Or copy this link into your browser:<br/>{verify_url}
            </p>
          </body>
        </html>
        """,
        subtype="html",
    )

    try:
        with smtplib.SMTP(host, port, timeout=10) as server:
            server.ehlo()
            server.starttls()
            server.login(user, password)
            server.send_message(msg)
        return True, "smtp"
    except Exception as exc:
        return False, f"smtp_error: {type(exc).__name__}"
