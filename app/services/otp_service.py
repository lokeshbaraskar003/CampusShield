import json
import re
import secrets
import urllib.request
import urllib.error
from datetime import datetime, timedelta
from flask import current_app
from flask_mail import Message
from werkzeug.security import generate_password_hash, check_password_hash
from app import db, mail
from app.models import EmailOTP

OTP_EXPIRY_MINUTES = 10
OTP_MAX_ATTEMPTS = 5
OTP_RESEND_COOLDOWN_SECONDS = 30

# Strictly populated ONLY when app.config['TESTING'] is True (never used in production/browser UI)
LAST_TEST_OTP = {}


def is_https_mail_configured():
    """Returns True if an HTTPS (port 443) email relay (Apps Script Webhook or Brevo API) is configured."""
    if current_app.config.get('TESTING'):
        return False
    webhook = (current_app.config.get('MAIL_WEBHOOK_URL') or '').strip()
    brevo_key = (current_app.config.get('BREVO_API_KEY') or '').strip()
    return webhook.startswith('https://') or bool(brevo_key)


def is_smtp_configured():
    """Returns True when real email delivery (HTTPS relay or external SMTP) is configured in .env."""
    if current_app.config.get('TESTING'):
        return False
    if is_https_mail_configured():
        return True
    server = (current_app.config.get('MAIL_SERVER') or '').strip().lower()
    username = (current_app.config.get('MAIL_USERNAME') or '').strip()
    password = (current_app.config.get('MAIL_PASSWORD') or '').strip()
    if not server or server in ('localhost', '127.0.0.1'):
        return False
    if not username or not password or password == 'your-app-password':
        return False
    return True


def mask_email(email):
    """Masks an email address for UI display (e.g. 25mcmc40@uohyd.ac.in -> 25m***0@uohyd.ac.in)."""
    if not email or '@' not in email:
        return email or ''
    local, domain = email.split('@', 1)
    if len(local) <= 2:
        masked_local = local[0] + '*' * max(1, len(local) - 1)
    elif len(local) <= 4:
        masked_local = local[:2] + '***'
    else:
        masked_local = local[:3] + '***' + local[-1]
    return f"{masked_local}@{domain}"


def _send_via_https_webhook(recipient_email, subject, body):
    """Sends email over HTTPS port 443 via Google Apps Script Web App (bypasses campus SMTP blocks)."""
    webhook_url = (current_app.config.get('MAIL_WEBHOOK_URL') or '').strip()
    secret = (current_app.config.get('MAIL_WEBHOOK_SECRET') or '').strip()
    payload = json.dumps({
        'to': recipient_email,
        'subject': subject,
        'body': body,
        'secret': secret,
    }).encode('utf-8')
    req = urllib.request.Request(
        webhook_url,
        data=payload,
        headers={'Content-Type': 'application/json', 'User-Agent': 'CampusShield/1.0'},
        method='POST',
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        resp_text = resp.read().decode('utf-8', errors='ignore').strip()
        if resp.status >= 400:
            raise RuntimeError(f"Webhook returned HTTP {resp.status}: {resp_text[:200]}")
        if resp_text.startswith('{'):
            data = json.loads(resp_text)
            if data.get('ok') is False:
                raise RuntimeError(data.get('error') or 'Webhook rejected email request')


def _send_via_brevo_api(recipient_email, subject, body):
    """Sends email over HTTPS port 443 via Brevo Transactional Email API."""
    api_key = (current_app.config.get('BREVO_API_KEY') or '').strip()
    sender_email = current_app.config.get('MAIL_DEFAULT_SENDER') or current_app.config.get('MAIL_USERNAME')
    payload = json.dumps({
        'sender': {'name': 'CampusShield UoH', 'email': sender_email},
        'to': [{'email': recipient_email}],
        'subject': subject,
        'textContent': body,
    }).encode('utf-8')
    req = urllib.request.Request(
        'https://api.brevo.com/v3/smtp/email',
        data=payload,
        headers={
            'Content-Type': 'application/json',
            'api-key': api_key,
            'accept': 'application/json',
        },
        method='POST',
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        if resp.status >= 400:
            raise RuntimeError(f"Brevo API HTTP {resp.status}")


def send_real_email(recipient_email, subject, body):
    """
    Delivers an email using the best configured channel:
      1. HTTPS Webhook (MAIL_WEBHOOK_URL — e.g. Google Apps Script on campusshield7@gmail.com)
      2. Brevo HTTP API (BREVO_API_KEY)
      3. Standard SMTP via Flask-Mail
    """
    webhook_url = (current_app.config.get('MAIL_WEBHOOK_URL') or '').strip()
    if webhook_url.startswith('https://'):
        _send_via_https_webhook(recipient_email, subject, body)
        return

    if (current_app.config.get('BREVO_API_KEY') or '').strip():
        _send_via_brevo_api(recipient_email, subject, body)
        return

    msg = Message(subject=subject, recipients=[recipient_email], body=body)
    mail.send(msg)


def generate_and_send_otp(user, purpose, respect_cooldown=False):
    """
    Generates a cryptographically secure 6-digit OTP, stores its hash in email_otps,
    invalidates older unused OTPs for the same user+purpose, and emails it.
    NEVER exposes the OTP in the web UI.
    Returns: (ok: bool, message: str, sent_real: bool)
    """
    now = datetime.utcnow()
    is_testing = bool(current_app.config.get('TESTING'))

    if not is_testing and not is_smtp_configured():
        return (
            False,
            "Email service is not configured yet. Please configure MAIL_WEBHOOK_URL (for campus Wi-Fi) or SMTP credentials in .env and restart the server.",
            False,
        )

    if respect_cooldown and not is_testing:
        latest = EmailOTP.query.filter_by(
            user_id=user.id,
            purpose=purpose
        ).order_by(EmailOTP.created_at.desc()).first()
        if latest and (now - latest.created_at).total_seconds() < OTP_RESEND_COOLDOWN_SECONDS:
            wait_secs = int(OTP_RESEND_COOLDOWN_SECONDS - (now - latest.created_at).total_seconds()) + 1
            return False, f"Please wait {wait_secs} second(s) before requesting a new OTP.", False

    otp_code = f"{secrets.randbelow(900000) + 100000}"

    if purpose == 'REGISTRATION':
        subject = "[CampusShield] Email Verification OTP — Complete Your Registration"
        body = (
            f"Dear {user.username},\n\n"
            f"Thank you for registering on CampusShield (University of Hyderabad).\n\n"
            f"Your 6-digit Email Verification OTP is: {otp_code}\n\n"
            f"This OTP is valid for {OTP_EXPIRY_MINUTES} minutes. "
            f"Enter this code on the verification page to forward your registration to the CampusShield Administrator for approval.\n\n"
            f"If you did not initiate this registration, please ignore this email.\n\n"
            f"Regards,\nCampusShield Security Team\nUniversity of Hyderabad"
        )
    else:
        subject = "[CampusShield] Password Reset OTP"
        body = (
            f"Dear {user.username},\n\n"
            f"We received a request to reset the password for your CampusShield account ({user.username}).\n\n"
            f"Your 6-digit Password Reset OTP is: {otp_code}\n\n"
            f"This OTP is valid for {OTP_EXPIRY_MINUTES} minutes and can only be used once.\n\n"
            f"If you did not request a password reset, you can safely ignore this email — your password will remain unchanged.\n\n"
            f"Regards,\nCampusShield Security Team\nUniversity of Hyderabad"
        )

    sent_real = False
    if is_testing:
        LAST_TEST_OTP[(user.id, purpose)] = otp_code
    else:
        try:
            send_real_email(user.email, subject, body)
            sent_real = True
        except Exception as mail_err:
            current_app.logger.error(f"Email OTP delivery failed for {user.email}: {mail_err}")
            err_str = str(mail_err)
            if '534' in err_str or 'Application-specific password' in err_str or 'Connection unexpectedly closed' in err_str:
                return (
                    False,
                    "Gmail rejected the SMTP login (Error 534: App Password required). Please generate a 16-letter Google App Password (myaccount.google.com/apppasswords) for MAIL_PASSWORD in .env instead of your normal Gmail password.",
                    False,
                )
            return (
                False,
                f"Could not send OTP email to {mask_email(user.email)} ({err_str}).",
                False,
            )

    # Invalidate previously issued unused OTPs and store the newly delivered OTP hash
    EmailOTP.query.filter_by(
        user_id=user.id,
        purpose=purpose,
        is_used=False
    ).update({'is_used': True})

    otp_record = EmailOTP(
        user_id=user.id,
        email=user.email,
        purpose=purpose,
        otp_hash=generate_password_hash(otp_code),
        attempts=0,
        max_attempts=OTP_MAX_ATTEMPTS,
        is_used=False,
        created_at=now,
        expires_at=now + timedelta(minutes=OTP_EXPIRY_MINUTES)
    )
    db.session.add(otp_record)
    db.session.commit()

    return True, f"A 6-digit verification OTP has been sent to {mask_email(user.email)}. Please check your email inbox (and spam folder).", sent_real


def verify_email_otp(user_id, purpose, submitted_otp):
    """
    Verifies the submitted 6-digit OTP against the latest active EmailOTP record.
    Enforces expiry, max failed attempts, and single-use invalidation.
    Returns: (ok: bool, message: str)
    """
    code = (submitted_otp or '').strip()
    if not re.fullmatch(r'[0-9]{6}', code):
        return False, "Please enter a valid 6-digit numeric OTP."

    record = EmailOTP.query.filter_by(
        user_id=user_id,
        purpose=purpose,
        is_used=False
    ).order_by(EmailOTP.created_at.desc()).first()

    if not record:
        return False, "No active OTP found or OTP has already been used. Please click 'Resend OTP' to receive a new code."

    if datetime.utcnow() > record.expires_at:
        record.is_used = True
        db.session.commit()
        return False, "This OTP has expired (valid for 10 minutes). Please click 'Resend OTP' to get a fresh code."

    if record.attempts >= record.max_attempts:
        record.is_used = True
        db.session.commit()
        return False, "Maximum OTP verification attempts exceeded. Please click 'Resend OTP' to generate a new code."

    if not check_password_hash(record.otp_hash, code):
        record.attempts += 1
        remaining = max(0, record.max_attempts - record.attempts)
        if remaining == 0:
            record.is_used = True
        db.session.commit()
        if remaining == 0:
            return False, "Incorrect OTP. Maximum attempts reached — please click 'Resend OTP' for a new code."
        return False, f"Incorrect OTP. You have {remaining} attempt(s) remaining."

    record.is_used = True
    db.session.commit()
    return True, "OTP verified successfully."
