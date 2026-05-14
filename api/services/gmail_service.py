"""
Gmail SMTP Email Service
Reliable email sending using Gmail SMTP
"""
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
import os
from dotenv import load_dotenv
from typing import Optional
import base64

load_dotenv()

# Gmail SMTP Configuration
GMAIL_EMAIL = os.getenv("GMAIL_EMAIL", "campuslifetech.eec@gmail.com")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD")

if not GMAIL_APP_PASSWORD:
    print("⚠️  WARNING: GMAIL_APP_PASSWORD not set in .env file")
    print("   Get it from: https://myaccount.google.com/apppasswords")


class GmailSMTPSession:
    """
    Gmail SMTP session manager for bulk email sending
    Reuses the same SMTP connection for multiple emails
    """
    def __init__(self):
        self.server = None
        self.is_connected = False
    
    def connect(self):
        """Establish SMTP connection"""
        try:
            self.server = smtplib.SMTP_SSL('smtp.gmail.com', 465)
            self.server.login(GMAIL_EMAIL, GMAIL_APP_PASSWORD)
            self.is_connected = True
            return True
        except Exception as e:
            print(f"❌ Failed to connect to Gmail SMTP: {str(e)}")
            self.is_connected = False
            return False
    
    def send_message(self, msg):
        """Send a message using the existing connection"""
        if not self.is_connected:
            raise Exception("SMTP session not connected")
        try:
            self.server.send_message(msg)
        except (smtplib.SMTPServerDisconnected, OSError) as e:
            # Connection lost, try to reconnect
            print(f"   🔌 Connection lost, reconnecting...")
            self.is_connected = False
            if self.connect():
                print(f"   ✅ Reconnected successfully")
                self.server.send_message(msg)
            else:
                raise Exception("Failed to reconnect to SMTP server")
    
    def close(self):
        """Close SMTP connection"""
        if self.server and self.is_connected:
            try:
                self.server.quit()
            except:
                pass  # Ignore errors when closing
            self.is_connected = False


def send_email_gmail(
    to_email: str,
    subject: str,
    html_content: str,
    from_name: str = "Campus Life EEC",
    attachment_data: Optional[bytes] = None,
    attachment_name: Optional[str] = None,
    inline_image_data: Optional[bytes] = None,
    inline_image_cid: Optional[str] = None,
    smtp_session: Optional[GmailSMTPSession] = None
) -> dict:
    """
    Send email using Gmail SMTP
    
    Args:
        to_email: Recipient email address
        subject: Email subject
        html_content: HTML email body
        from_name: Sender name
        attachment_data: Optional file data to attach
        attachment_name: Name for the attachment
        inline_image_data: Optional inline image data (for QR codes)
        inline_image_cid: Content-ID for inline image
        smtp_session: Optional reusable SMTP session for bulk sending
        
    Returns:
        dict with success status and message
    """
    try:
        # Create message
        msg = MIMEMultipart('related')
        msg['From'] = f"{from_name} <{GMAIL_EMAIL}>"
        msg['To'] = to_email
        msg['Subject'] = subject
        
        # Add HTML content
        msg_alternative = MIMEMultipart('alternative')
        msg.attach(msg_alternative)
        
        html_part = MIMEText(html_content, 'html')
        msg_alternative.attach(html_part)
        
        # Add inline image if provided (for QR codes)
        if inline_image_data and inline_image_cid:
            image = MIMEBase('image', 'png')
            image.set_payload(inline_image_data)
            encoders.encode_base64(image)
            image.add_header('Content-ID', f'<{inline_image_cid}>')
            image.add_header('Content-Disposition', 'inline', filename='qr_code.png')
            msg.attach(image)
        
        # Add attachment if provided
        if attachment_data and attachment_name:
            attachment = MIMEBase('application', 'octet-stream')
            attachment.set_payload(attachment_data)
            encoders.encode_base64(attachment)
            attachment.add_header(
                'Content-Disposition',
                f'attachment; filename={attachment_name}'
            )
            msg.attach(attachment)
        
        # Send using provided session or create new connection
        if smtp_session and smtp_session.is_connected:
            # Use existing session (for bulk sending)
            smtp_session.send_message(msg)
        else:
            # Create new connection (for single emails)
            with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
                server.login(GMAIL_EMAIL, GMAIL_APP_PASSWORD)
                server.send_message(msg)
        
        return {
            "success": True,
            "message": "Email sent successfully via Gmail"
        }
        
    except smtplib.SMTPAuthenticationError:
        return {
            "success": False,
            "message": "Gmail authentication failed. Check GMAIL_APP_PASSWORD in .env"
        }
    except Exception as e:
        return {
            "success": False,
            "message": f"Failed to send email: {str(e)}"
        }


def send_qr_email_gmail(
    email: str,
    registration_id: str,
    form_title: str,
    user_name: Optional[str] = None,
    event_date: Optional[str] = None,
    event_time: Optional[str] = None,
    event_venue: Optional[str] = None,
    encrypted_id: Optional[str] = None,
    smtp_session: Optional[GmailSMTPSession] = None
) -> dict:
    """
    Send QR code email using Gmail SMTP
    If encrypted_id is provided, use it directly. Otherwise, encrypt the registration_id.
    
    Args:
        smtp_session: Optional reusable SMTP session for bulk sending
    """
    from cryptography.fernet import Fernet
    import qrcode
    import io
    
    try:
        # Use provided encrypted_id or encrypt the registration_id
        if encrypted_id:
            final_encrypted_id = encrypted_id
        else:
            # Load encryption key and encrypt
            with open("secret.key", "r") as f:
                SECRET_KEY = f.read().strip()
            fernet = Fernet(SECRET_KEY.encode())
            final_encrypted_id = fernet.encrypt(registration_id.encode()).decode()
        
        # Generate QR code from encrypted ID
        qr = qrcode.make(final_encrypted_id)
        buffer = io.BytesIO()
        qr.save(buffer, format="PNG")
        qr_bytes = buffer.getvalue()
        
        # Use Content-ID for inline image (Gmail compatible)
        qr_cid = "qr_code_image"
        
        # Build event details
        event_details = ""
        if any([event_date, event_time, event_venue]):
            event_details = '<div style="background: #f7f7f7; padding: 15px; border-radius: 8px; margin: 15px 0;"><h3 style="color: #333; margin-bottom: 10px;">Event Details</h3>'
            if event_date:
                event_details += f'<p style="margin: 5px 0;">📅 Date: {event_date}</p>'
            if event_time:
                event_details += f'<p style="margin: 5px 0;">⏰ Time: {event_time}</p>'
            if event_venue:
                event_details += f'<p style="margin: 5px 0;">📍 Venue: {event_venue}</p>'
            event_details += "</div>"
        
        # Build HTML with CID image reference
        html_content = f"""
        <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); padding: 20px; border-radius: 10px; color: white; text-align: center;">
                <h1 style="margin: 0;">Registration Confirmed! 🎉</h1>
                <p style="margin: 10px 0 0;">{form_title}</p>
            </div>
            
            <div style="background: white; padding: 20px; border-radius: 10px; margin-top: 20px; box-shadow: 0 2px 10px rgba(0,0,0,0.1);">
                <p style="color: #333;">Dear {user_name or 'Participant'},</p>
                <p style="color: #333;">Your registration has been successfully confirmed.</p>
                {event_details}
                
                <div style="text-align: center; margin: 20px 0; padding: 20px; background: #f9f9f9; border-radius: 8px;">
                    <p style="color: #666; margin-bottom: 10px;"><strong>Your QR Code:</strong></p>
                    <img src="cid:{qr_cid}" alt="QR Code" style="width: 200px; height: 200px; border: 2px solid #ddd; padding: 10px; background: white; display: block; margin: 0 auto;">
                    <p style="color: #666; margin-top: 10px; font-size: 12px;">Registration ID: {registration_id}</p>
                </div>
                
                <p style="color: #666; font-size: 14px; margin-top: 20px;">Please keep this email for your reference and bring your QR code to the event.</p>
            </div>
            
            <div style="text-align: center; margin-top: 20px; color: #999; font-size: 12px;">
                <p>Campus Life EEC | Engineering Excellence</p>
            </div>
        </div>
        """
        
        # Send email with inline QR image using CID
        result = send_email_gmail(
            to_email=email,
            subject=f"Registration Confirmed - {form_title}",
            html_content=html_content,
            from_name="Campus Life EEC",
            inline_image_data=qr_bytes,
            inline_image_cid=qr_cid,
            smtp_session=smtp_session
        )
        
        return result
        
    except Exception as e:
        return {
            "success": False,
            "message": f"Error sending QR email: {str(e)}"
        }


def send_confirmation_email_gmail(
    email: str,
    form_title: str,
    user_name: Optional[str] = None,
    event_date: Optional[str] = None,
    event_time: Optional[str] = None,
    event_venue: Optional[str] = None,
    smtp_session: Optional[GmailSMTPSession] = None
) -> dict:
    """
    Send confirmation email (without QR) using Gmail SMTP
    
    Args:
        smtp_session: Optional reusable SMTP session for bulk sending
    """
    event_details = ""
    if any([event_date, event_time, event_venue]):
        event_details = '<div style="background: #f7f7f7; padding: 15px; border-radius: 8px; margin: 15px 0;"><h3 style="color: #333; margin-bottom: 10px;">Event Details</h3>'
        if event_date:
            event_details += f'<p style="margin: 5px 0;">📅 Date: {event_date}</p>'
        if event_time:
            event_details += f'<p style="margin: 5px 0;">⏰ Time: {event_time}</p>'
        if event_venue:
            event_details += f'<p style="margin: 5px 0;">📍 Venue: {event_venue}</p>'
        event_details += "</div>"
    
    html_content = f"""
    <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
        <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); padding: 20px; border-radius: 10px; color: white; text-align: center;">
            <h1 style="margin: 0;">Registration Confirmed! ✅</h1>
            <p style="margin: 10px 0 0;">{form_title}</p>
        </div>
        
        <div style="background: white; padding: 20px; border-radius: 10px; margin-top: 20px; box-shadow: 0 2px 10px rgba(0,0,0,0.1);">
            <p style="color: #333;">Dear {user_name or 'Participant'},</p>
            <p style="color: #333;">Your registration has been successfully confirmed.</p>
            {event_details}
            <p style="color: #666; font-size: 14px; margin-top: 20px;">Please keep this email for your reference.</p>
        </div>
        
        <div style="text-align: center; margin-top: 20px; color: #999; font-size: 12px;">
            <p>Campus Life EEC | Engineering Excellence</p>
        </div>
    </div>
    """
    
    return send_email_gmail(
        to_email=email,
        subject=f"Registration Confirmed - {form_title}",
        html_content=html_content,
        from_name="Campus Life EEC",
        smtp_session=smtp_session
    )
