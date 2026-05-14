"""
Bulk send emails to form respondents using Gmail SMTP
Usage: python bulk_send_emails.py <form_id>
"""

import asyncio
import sys
import os
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.future import select
from api.models.form import Form, FormResponse

# Import Gmail email service
from api.services.gmail_service import send_qr_email_gmail, send_confirmation_email_gmail, GmailSMTPSession

# Load environment variables
from dotenv import load_dotenv
load_dotenv()

# Database configuration
DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    print("❌ ERROR: DATABASE_URL not found in environment variables")
    sys.exit(1)

# Create async engine
engine = create_async_engine(DATABASE_URL, echo=False)
AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def send_email_to_respondent(response: FormResponse, form: Form, event_name: str = None, smtp_session: GmailSMTPSession = None):
    """Send confirmation email with QR code using Gmail SMTP"""
    
    print(f"\n📧 Sending to: {response.user_email} ({response.user_name})")
    
    try:
        # Format event details
        event_date_str = None
        event_time_str = None
        event_venue_str = None
        
        if form.event_date:
            event_date_str = form.event_date.strftime("%B %d, %Y")
            event_time_str = form.event_date.strftime("%I:%M %p")
        
        if form.event_venue:
            event_venue_str = form.event_venue
        
        # Send email with QR if form has send_qr enabled AND response has encrypted_id
        if form.send_qr and response.encrypted_id:
            print(f"   🎫 Sending with QR code (encrypted_id found)...")
            
            result = send_qr_email_gmail(
                email=response.user_email,
                registration_id=str(response.id),
                form_title=form.form_title,
                user_name=response.user_name,
                event_date=event_date_str,
                event_time=event_time_str,
                event_venue=event_venue_str,
                encrypted_id=response.encrypted_id,  # Use existing encrypted_id
                smtp_session=smtp_session  # Reuse SMTP session
            )
        else:
            if form.send_qr and not response.encrypted_id:
                print(f"   ⚠️  No encrypted_id - sending without QR...")
            else:
                print(f"   📧 Sending confirmation without QR...")
            
            result = send_confirmation_email_gmail(
                email=response.user_email,
                form_title=form.form_title,
                user_name=response.user_name,
                event_date=event_date_str,
                event_time=event_time_str,
                event_venue=event_venue_str,
                smtp_session=smtp_session  # Reuse SMTP session
            )
        
        if result.get("success"):
            print(f"   ✅ SUCCESS")
            return True, "Email sent successfully"
        else:
            error_msg = result.get("message", "Unknown error")
            print(f"   ❌ FAILED: {error_msg}")
            return False, error_msg
            
    except Exception as e:
        error_msg = f"Exception: {str(e)}"
        print(f"   ❌ EXCEPTION: {error_msg}")
        import traceback
        traceback.print_exc()
        return False, error_msg


async def send_emails_for_form(form_id: int, resume_from_email: str = None):
    """Send emails to all respondents of a form"""
    
    async with AsyncSessionLocal() as db:
        # Get form details
        print(f"🔍 Fetching form with ID {form_id}...")
        form_result = await db.execute(
            select(Form).where(Form.id == form_id)
        )
        form = form_result.scalar_one_or_none()
        
        if not form:
            print(f"❌ Form with ID {form_id} not found")
            return
        
        print(f"✅ Found form: {form.form_title}")
        print(f"   Send QR: {'Yes' if form.send_qr else 'No'}")
        
        # Use form title as event name
        event_name = form.form_title
        
        # Get all responses
        print(f"\n🔍 Fetching all responses...")
        responses_result = await db.execute(
            select(FormResponse).where(FormResponse.form_id == form_id)
        )
        responses = responses_result.scalars().all()
        
        if not responses:
            print(f"❌ No responses found for form: {form.form_title}")
            return
        
        print(f"✅ Found {len(responses)} response(s)")
        
        # Resume logic: skip already processed emails
        start_index = 0
        if resume_from_email:
            print(f"\n🔄 Resuming from: {resume_from_email}")
            for idx, response in enumerate(responses):
                if response.user_email == resume_from_email:
                    start_index = idx
                    print(f"✅ Found position: {start_index + 1}/{len(responses)}")
                    break
            
            if start_index == 0 and resume_from_email:
                print(f"⚠️  Could not find email '{resume_from_email}', starting from beginning")
        
        # Filter responses to process (from start_index onwards)
        responses_to_process = responses[start_index:]
        
        # Warning for large batches
        if len(responses_to_process) > 500:
            print(f"\n⚠️  WARNING: You have {len(responses_to_process)} emails to send")
            print(f"   Gmail limit: 500 emails/day")
            print(f"   This will exceed your daily limit!")
            print(f"   Consider running this over multiple days\n")
            
            # Use asyncio to run input in executor
            loop = asyncio.get_event_loop()
            user_response = await loop.run_in_executor(None, input, "Continue anyway? (yes/no): ")
            
            if user_response.lower() != 'yes':
                print("❌ Aborted by user")
                return
        elif len(responses_to_process) > 100:
            estimated_time = (len(responses_to_process) * 2) / 60
            print(f"\n💡 Info: Sending {len(responses_to_process)} emails will take ~{estimated_time:.1f} minutes")
            print(f"   (2 seconds per email to avoid rate limiting)\n")
        
        print(f"\n{'='*60}")
        print(f"📧 BULK EMAIL SENDING")
        print(f"{'='*60}")
        print(f"Form: {form.form_title}")
        print(f"Recipients: {len(responses_to_process)} (Total: {len(responses)})")
        if start_index > 0:
            print(f"Resume: Starting from position {start_index + 1}")
        print(f"QR Codes: {'Enabled' if form.send_qr else 'Disabled'}")
        print(f"{'='*60}\n")
        
        # Create single SMTP session for all emails
        print("🔌 Connecting to Gmail SMTP...")
        smtp_session = GmailSMTPSession()
        if not smtp_session.connect():
            print("❌ Failed to connect to Gmail SMTP. Aborting.")
            return
        print("✅ Connected! Using single session for all emails\n")
        
        # Send emails with proper rate limiting
        success_count = 0
        fail_count = 0
        rate_limit_errors = 0
        last_processed_email = None
        
        try:
            for idx, response in enumerate(responses_to_process, start=start_index + 1):
                print(f"[{idx}/{len(responses)}] Processing...")
                last_processed_email = response.user_email
                
                # Try sending with retry logic
                max_retries = 3
                retry_delay = 5  # seconds
                
                for attempt in range(max_retries):
                    success, message = await send_email_to_respondent(response, form, event_name, smtp_session)
                    
                    if success:
                        success_count += 1
                        break
                    else:
                        # Check if it's a rate limit error or connection issue
                        if "rate" in message.lower() or "limit" in message.lower() or "421" in message:
                            rate_limit_errors += 1
                            if attempt < max_retries - 1:
                                print(f"   ⚠️  Rate limit hit, waiting {retry_delay} seconds...")
                                await asyncio.sleep(retry_delay)
                                retry_delay *= 2  # Exponential backoff
                            else:
                                print(f"   ❌ Failed after {max_retries} attempts")
                                fail_count += 1
                        else:
                            fail_count += 1
                            break
                
                # Rate limiting: Send emails slower to avoid Gmail throttling
                # Gmail recommends: 1 email per 2-3 seconds for bulk sending
                if idx < len(responses):  # Don't wait after last email
                    await asyncio.sleep(2)  # 2 seconds between emails
                
                # Progress checkpoint every 50 emails
                if idx % 50 == 0:
                    print(f"\n📊 Progress: {idx}/{len(responses)} processed")
                    print(f"   ✅ Success: {success_count} | ❌ Failed: {fail_count}")
                    if rate_limit_errors > 0:
                        print(f"   ⚠️  Rate limit warnings: {rate_limit_errors}")
                    print(f"   💾 Last processed: {last_processed_email}")
                    print()
        
        except KeyboardInterrupt:
            print(f"\n\n⚠️  Script interrupted by user!")
            print(f"📊 Progress: {success_count} sent, {fail_count} failed")
            print(f"💾 Last processed: {last_processed_email}")
            print(f"\n🔄 To resume from where you left off, run:")
            print(f"   python bulk_send_emails.py {form_id} --resume {last_processed_email}")
            
        finally:
            # Always close the SMTP connection
            print("\n🔌 Closing SMTP connection...")
            try:
                smtp_session.close()
                print("✅ Connection closed\n")
            except:
                print("⚠️  Connection already closed\n")
        
        print(f"\n{'='*60}")
        print(f"📊 SUMMARY")
        print(f"{'='*60}")
        print(f"✅ Successfully sent: {success_count}")
        print(f"❌ Failed: {fail_count}")
        print(f"📧 Total processed: {success_count + fail_count}/{len(responses)}")
        if rate_limit_errors > 0:
            print(f"⚠️  Rate limit warnings: {rate_limit_errors}")
        print(f"{'='*60}\n")
        
        # Show resume command if not all emails sent
        if fail_count > 0 and last_processed_email:
            print(f"🔄 To retry failed emails, run:")
            print(f"   python bulk_send_emails.py {form_id} --resume {last_processed_email}\n")
        
        # Estimate time for reference
        if len(responses) > 0:
            estimated_time = (len(responses) * 2) / 60  # minutes
            print(f"💡 Tip: Sending {len(responses)} emails takes ~{estimated_time:.1f} minutes")
            print(f"   Gmail limit: 500 emails/day")
            print(f"   Remaining today: {max(0, 500 - success_count)} emails\n")


async def main():
    """Main function"""
    if len(sys.argv) < 2:
        print("❌ Usage: python bulk_send_emails.py <form_id> [--resume <email>]")
        print("\nExamples:")
        print("  python bulk_send_emails.py 1")
        print("  python bulk_send_emails.py 1 --resume john@example.com")
        sys.exit(1)
    
    try:
        form_id = int(sys.argv[1])
    except ValueError:
        print("❌ ERROR: form_id must be a number")
        sys.exit(1)
    
    # Check for --resume flag
    resume_from = None
    if len(sys.argv) >= 4 and sys.argv[2] == "--resume":
        resume_from = sys.argv[3]
        print(f"\n🔄 Resume mode: Will continue from {resume_from}")
    
    print("\n" + "="*60)
    print("📧 BULK EMAIL SENDER (Gmail SMTP)")
    print("="*60 + "\n")
    
    await send_emails_for_form(form_id, resume_from_email=resume_from)
    
    # Close engine
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
