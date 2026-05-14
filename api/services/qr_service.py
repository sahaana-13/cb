"""
QR Code Generation and Email Service
Handles encrypted QR code generation and sending via Mailjet
"""
from mailjet_rest import Client
from cryptography.fernet import Fernet
import qrcode
import io
import base64
import os
from dotenv import load_dotenv
from typing import Optional

load_dotenv()

# Load environment variables
MAILJET_API_KEY = os.getenv("MJ_APIKEY_PUBLIC")
MAILJET_SECRET_KEY = os.getenv("MJ_APIKEY_PRIVATE")
MAIL_FROM = os.getenv("MAIL_FROM")

# Validate required environment variables
if not all([MAILJET_API_KEY, MAILJET_SECRET_KEY, MAIL_FROM]):
    raise Exception("Mailjet keys or MAIL_FROM not set in .env file")

# Load encryption key
try:
    with open("secret.key", "r") as f:
        SECRET_KEY = f.read().strip()
    fernet = Fernet(SECRET_KEY.encode())
except FileNotFoundError:
    raise Exception("secret.key file not found. Please create it with a Fernet key.")
except Exception as e:
    raise Exception(f"Error loading secret key: {str(e)}")


def generate_encrypted_qr(registration_id: str) -> tuple[str, str]:
    """
    Generate encrypted QR code
    
    Args:
        registration_id: The registration ID to encrypt
        
    Returns:
        tuple: (encrypted_id, qr_base64)
    """
    try:
        # Encrypt the registration ID
        encrypted_id = fernet.encrypt(registration_id.encode()).decode()
        
        # Generate QR code
        qr = qrcode.make(encrypted_id)
        
        # Convert to base64
        buffer = io.BytesIO()
        qr.save(buffer, format="PNG")
        qr_bytes = buffer.getvalue()
        qr_base64 = base64.b64encode(qr_bytes).decode()
        
        return encrypted_id, qr_base64
    except Exception as e:
        raise Exception(f"Error generating QR code: {str(e)}")


def get_html_template(form_title: str, user_name: str, registration_id: str = None, qr_base64: str = None, event_date: str = None, event_time: str = None, event_venue: str = None) -> str:
    """Generate HTML email template"""
    
    qr_section = f"""
        <div style="text-align: center; margin: 20px 0;">
            <img src="data:image/png;base64,{qr_base64}" alt="QR Code" style="width: 200px; height: 200px;">
            <p style="color: #666; margin-top: 10px;">Registration ID: {registration_id}</p>
        </div>
    """ if qr_base64 else ""
    
    event_details = ""
    if any([event_date, event_time, event_venue]):
        event_details = """
        <div style="background: #f7f7f7; padding: 15px; border-radius: 8px; margin: 15px 0;">
            <h3 style="color: #333; margin-bottom: 10px;">Event Details</h3>
        """
        if event_date:
            event_details += f'<p style="margin: 5px 0;">📅 Date: {event_date}</p>'
        if event_time:
            event_details += f'<p style="margin: 5px 0;">⏰ Time: {event_time}</p>'
        if event_venue:
            event_details += f'<p style="margin: 5px 0;">📍 Venue: {event_venue}</p>'
        event_details += "</div>"

    return f"""
    <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
        <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); padding: 20px; border-radius: 10px; color: white; text-align: center;">
            <h1 style="margin: 0;">Registration Confirmed!</h1>
            <p style="margin: 10px 0 0;">{form_title}</p>
        </div>
        
        <div style="background: white; padding: 20px; border-radius: 10px; margin-top: 20px; box-shadow: 0 2px 10px rgba(0,0,0,0.1);">
            <p style="color: #333;">Dear {user_name or 'Participant'},</p>
            <p style="color: #333;">Your registration has been successfully confirmed.</p>
            {event_details}
            {qr_section}
            <p style="color: #666; font-size: 14px;">Please keep this email for your reference.</p>
        </div>
        
        <div style="text-align: center; margin-top: 20px; color: #666; font-size: 12px;">
            <p>This is an automated message, please do not reply.</p>
        </div>
    </div>
    """


def send_confirmation_email(email: str, form_title: str, user_name: str = None, event_date: str = None, event_time: str = None, event_venue: str = None) -> dict:
    """Send registration confirmation email without QR code"""
    try:
        html_content = get_html_template(
            form_title=form_title, 
            user_name=user_name,
            event_date=event_date,
            event_time=event_time,
            event_venue=event_venue
        )
        send_email(
            to_email=email,
            subject=f"Registration Confirmed - {form_title}",
            html_content=html_content
        )
        return {"success": True, "message": "Confirmation email sent"}
    except Exception as e:
        print(f"Error sending confirmation email: {str(e)}")
        return {"success": False, "message": str(e)}


def send_qr_email(email: str, registration_id: str, form_title: str, user_name: str = None, event_date: str = None, event_time: str = None, event_venue: str = None) -> dict:
    """Generate QR code and send email with embedded QR"""
    try:
        encrypted_id, qr_base64 = generate_encrypted_qr(registration_id)
        html_content = get_html_template(
            form_title=form_title,
            user_name=user_name,
            registration_id=registration_id,
            qr_base64=qr_base64,
            event_date=event_date,
            event_time=event_time,
            event_venue=event_venue
        )
        
        message_data = {
            "Messages": [{
                "From": {
                    "Email": MAIL_FROM,
                    "Name": "Campus Life - Event Registration"
                },
                "To": [{
                    "Email": email,
                    "Name": user_name or "Participant"
                }],
                "Subject": f"Registration Confirmed - {form_title}",
                "HTMLPart": html_content,
                "Attachments": [{
                    "ContentType": "image/png",
                    "Filename": "qr-code.png",
                    "ContentID": "qr-code",
                    "Base64Content": qr_base64
                }]
            }]
        }
        
        mailjet = Client(auth=(MAILJET_API_KEY, MAILJET_SECRET_KEY), version='v3.1')
        result = mailjet.send.create(data=message_data)
        
        if result.status_code != 200:
            raise Exception(f"Mailjet error: {result.status_code}")
        
        return {
            "success": True,
            "encrypted_id": encrypted_id
        }
        
    except Exception as e:
        print(f"Error sending QR email: {str(e)}")
        return {"success": False, "message": str(e)}


def send_email(to_email: str, subject: str, html_content: str):
    """Send email using Mailjet"""
    try:
        # Initialize Mailjet client
        mailjet = Client(auth=(MAILJET_API_KEY, MAILJET_SECRET_KEY), version='v3.1')
        
        # Prepare email message
        message_data = {
            "Messages": [
                {
                    "From": {
                        "Email": MAIL_FROM,
                        "Name": "Campus Life - Event Registration"
                    },
                    "To": [
                        {
                            "Email": to_email,
                            "Name": "Participant"
                        }
                    ],
                    "Subject": subject,
                    "HTMLPart": html_content
                }
            ]
        }
        
        # Send email
        result = mailjet.send.create(data=message_data)
        
        # Check response
        if result.status_code != 200:
            raise Exception(f"Mailjet error: {result.status_code}, {result.text}")
        
    except Exception as e:
        raise Exception(f"Error sending email: {str(e)}")


def decrypt_registration_id(encrypted_id: str) -> str:
    """
    Decrypt an encrypted registration ID
    
    Args:
        encrypted_id: The encrypted registration ID
        
    Returns:
        str: The decrypted registration ID
    """
    try:
        decrypted = fernet.decrypt(encrypted_id.encode()).decode()
        return decrypted
    except Exception as e:
        raise Exception(f"Error decrypting ID: {str(e)}")


def encrypt_registration_id(registration_id: str) -> str:
    """
    Encrypt a registration ID
    
    Args:
        registration_id: The registration ID to encrypt
        
    Returns:
        str: The encrypted registration ID
    """
    try:
        encrypted = fernet.encrypt(registration_id.encode()).decode()
        return encrypted
    except Exception as e:
        raise Exception(f"Error encrypting ID: {str(e)}")


def generate_qr_base64(data: str) -> str:
    """
    Generate QR code as base64 string
    
    Args:
        data: The data to encode in QR
        
    Returns:
        str: Base64 encoded QR code image
    """
    try:
        qr = qrcode.make(data)
        buffer = io.BytesIO()
        qr.save(buffer, format="PNG")
        qr_bytes = buffer.getvalue()
        return base64.b64encode(qr_bytes).decode()
    except Exception as e:
        raise Exception(f"Error generating QR code: {str(e)}")