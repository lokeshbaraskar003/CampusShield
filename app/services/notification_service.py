from flask import current_app
from flask_mail import Message
from app import db, mail
from app.models import Notification, User

def create_notification(recipient_user_id, title, message, notif_type='INFO'):
    """Stores notification in database and dispatches email."""
    try:
        notif = Notification(
            recipient_user_id=recipient_user_id,
            title=title,
            message=message,
            type=notif_type
        )
        db.session.add(notif)
        db.session.commit()
        
        user = User.query.get(recipient_user_id)
        if user and user.email:
            try:
                # If testing or email delivery not configured, simulate gracefully
                from app.services.otp_service import is_smtp_configured, send_real_email
                if current_app.config.get('TESTING') or not is_smtp_configured():
                    print(f"SIMULATED EMAIL to {user.email} | Subject: [CampusShield] {title}")
                else:
                    send_real_email(
                        user.email,
                        f"[CampusShield] {title}",
                        f"Dear User,\n\n{message}\n\nRegards,\nCampusShield Security Team\nUniversity of Hyderabad"
                    )
            except Exception as mail_err:
                print(f"SMTP Notification log (simulated): {mail_err}")
                
        return notif
    except Exception as e:
        db.session.rollback()
        print(f"Notification creation failed: {e}")
        return None

def send_approval_email(user):
    """Sends immediate account registration approval email to the user's registered college email."""
    subject = "CampusShield Registration Approved"
    body_text = (
        "Your CampusShield account has been approved by the administrator. "
        "You can now log in using your registered college credentials."
    )
    
    # Store internal notification
    create_notification(
        recipient_user_id=user.id,
        title=subject,
        message=body_text,
        notif_type='ACCOUNT_APPROVAL'
    )
    
    try:
        from app.services.otp_service import is_smtp_configured, send_real_email
        if current_app.config.get('TESTING') or not is_smtp_configured():
            print(f"APPROVAL EMAIL DISPATCHED (SIMULATED) to {user.email} | Subject: {subject}")
        else:
            send_real_email(
                user.email,
                subject,
                f"Dear {user.username},\n\n{body_text}\n\nPortal: http://127.0.0.1:5000/login\n\nRegards,\nCampusShield Security & Administration Team\nUniversity of Hyderabad"
            )
    except Exception as err:
        print(f"SMTP Email Delivery log (simulated gracefully): {err}")
    return True
