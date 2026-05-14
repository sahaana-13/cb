from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from sqlalchemy import func, and_, delete
from typing import Optional, List, Dict, Any
from api.models.form import Form, FormField, FormResponse, UserProfile
from api.models.user import User
from api.schemas.form import FormCreate, FormUpdate, FormResponseCreate, FormFieldCreate, FormFieldUpdate
from datetime import datetime, timezone
from api.services.qr_service import send_qr_email, send_confirmation_email
import pytz


def _normalize_event_datetime(value: datetime | None) -> datetime | None:
    """Convert timezone-aware datetimes to naive UTC for DB storage."""
    if value is None:
        return None
    if value.tzinfo is None:
        return value
    return value.astimezone(timezone.utc).replace(tzinfo=None)


async def check_and_close_expired_forms(db: AsyncSession) -> None:
    """Check all active forms and close them if close_at deadline has passed."""
    now_utc = datetime.utcnow()
    
    # Find all active forms with close_at set and deadline passed
    query = select(Form).where(
        and_(
            Form.is_active == True,
            Form.close_at.isnot(None),
            Form.close_at <= now_utc
        )
    )
    result = await db.execute(query)
    expired_forms = result.scalars().all()
    
    # Deactivate expired forms
    for form in expired_forms:
        form.is_active = False
        form.updated_at = now_utc
    
    if expired_forms:
        await db.commit()


# Form CRUD operations
async def create_form(db: AsyncSession, form_data: FormCreate) -> Form:
    """Create a new form with fields"""
    # Create the form with explicit timestamps
    now = datetime.utcnow()
    db_form = Form(
        form_title=form_data.form_title,
        description=form_data.description,
        event_id=form_data.event_id,
        created_by=form_data.created_by,
        event_date=_normalize_event_datetime(form_data.event_date),
        event_venue=form_data.event_venue,
        max_capacity=form_data.max_capacity,
        send_qr=form_data.send_qr,
        created_at=now,
        updated_at=now,
        is_active=True  # Set default active status
    )
    db.add(db_form)
    await db.flush()  # Get the form ID
    
    # Add default fields if no fields provided
    if not form_data.fields:
        default_fields = [
            FormField(
                form_id=db_form.id,
                field_label="Name",
                field_type="text",
                is_required=True,
                is_default=True
            ),
            FormField(
                form_id=db_form.id,
                field_label="Regno",
                field_type="number",
                is_required=True,
                is_default=True
            ),
            FormField(
                form_id=db_form.id,
                field_label="Year",
                field_type="dropdown",
                is_required=True,
                options=["I", "II", "III", "IV"],
                is_default=True
            ),
            FormField(
                form_id=db_form.id,
                field_label="Department",
                field_type="dropdown",
                is_required=True,
                options=["AUTO", "BME", "CIVIL", "CSE", "CSE (AI&ML)", "CSE (CS)", "CSD", 
                        "EEE", "ECE", "MECH", "RA", "AI&DS", "BIOTECH", "CSBS", "IT", "MBA", "MCA"],
                is_default=True
            ),
            FormField(
                form_id=db_form.id,
                field_label="Section",
                field_type="text",
                is_required=True,
                is_default=True
            ),
            FormField(
                form_id=db_form.id,
                field_label="Phone Number",
                field_type="number",
                is_required=True,
                is_default=True
            ),
            FormField(
                form_id=db_form.id,
                field_label="Email",
                field_type="email",
                is_required=True,
                is_default=True
            )
        ]
        for field in default_fields:
            db.add(field)
    else:
        # Create form fields if provided
        for field_data in form_data.fields:
            db_field = FormField(
                form_id=db_form.id,
                field_label=field_data.field_label,
                field_type=field_data.field_type,
                is_required=field_data.is_required,
                options=field_data.options,
                is_default=field_data.is_default
            )
            db.add(db_field)
    
    await db.commit()
    await db.refresh(db_form)
    
    # Load relationships after commit
    await db.refresh(db_form, ['fields'])
    
    return db_form


async def get_form_by_id(db: AsyncSession, form_id: int) -> Optional[Form]:
    """Get form by ID with fields"""
    result = await db.execute(
        select(Form)
        .options(selectinload(Form.fields))
        .where(Form.id == form_id)
    )
    return result.scalar_one_or_none()


async def get_all_forms(db: AsyncSession, skip: int = 0, limit: int = 100) -> List[Form]:
    """Get all forms with response counts"""
    result = await db.execute(
        select(Form)
        .options(selectinload(Form.fields))
        .order_by(Form.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    return result.scalars().all()


async def get_forms_by_event(db: AsyncSession, event_id: int) -> List[Form]:
    """Get all forms for a specific event"""
    result = await db.execute(
        select(Form)
        .options(selectinload(Form.fields))
        .where(Form.event_id == event_id)
        .order_by(Form.created_at.desc())
    )
    return result.scalars().all()


async def update_form(db: AsyncSession, form_id: int, form_update: FormUpdate) -> Optional[Form]:
    """Update form and optionally its fields"""
    # Get existing form
    form = await get_form_by_id(db, form_id)
    if not form:
        return None
    
    # Get only the fields that were explicitly set
    update_data = form_update.model_dump(exclude_unset=True)
    
    # Update form fields that were provided
    if "form_title" in update_data:
        form.form_title = update_data["form_title"]
    if "description" in update_data:
        form.description = update_data["description"]
    if "event_id" in update_data:
        form.event_id = update_data["event_id"]
    if "event_date" in update_data:
        form.event_date = _normalize_event_datetime(update_data["event_date"])
    if "event_venue" in update_data:
        form.event_venue = update_data["event_venue"]
    if "max_capacity" in update_data:
        form.max_capacity = update_data["max_capacity"]
    if "send_qr" in update_data:
        form.send_qr = update_data["send_qr"]
    if "close_at" in update_data:
        # Allow explicit None to clear the deadline
        form.close_at = _normalize_event_datetime(update_data["close_at"]) if update_data["close_at"] else None
    if "modified_by" in update_data:
        form.modified_by = update_data["modified_by"]
    
    form.updated_at = datetime.utcnow()
    
    # Update fields if provided
    if form_update.fields is not None:
        # Delete existing fields
        await db.execute(delete(FormField).where(FormField.form_id == form_id))
        
        # Add new fields
        for field_data in form_update.fields:
            db_field = FormField(
                form_id=form_id,
                field_label=field_data.field_label,
                field_type=field_data.field_type,
                is_required=field_data.is_required,
                options=field_data.options,
                is_default=field_data.is_default
            )
            db.add(db_field)
    
    await db.commit()
    await db.refresh(form)
    return form


async def delete_form(db: AsyncSession, form_id: int) -> bool:
    """Delete form and all associated responses"""
    result = await db.execute(select(Form).where(Form.id == form_id))
    form = result.scalar_one_or_none()
    if not form:
        return False
    
    await db.delete(form)
    await db.commit()
    return True


# Form Response CRUD operations
async def create_form_response(
    db: AsyncSession, 
    response_data: FormResponseCreate, 
    user_reg_no: str, 
    user_email: str,
    user_name: str = None
) -> Optional[FormResponse]:
    """Create a form response for a user"""
    # Get form first to access fields
    form = await get_form_by_id(db, response_data.form_id)
    if not form:
        return None
    
    # Check if user already responded (use email as unique identifier since reg_no can be null)
    existing_response = await db.execute(
        select(FormResponse).where(
            and_(
                FormResponse.form_id == response_data.form_id,
                FormResponse.user_email == user_email
            )
        )
    )
    if existing_response.scalar_one_or_none():
        return None  # User already responded
    
    # Check capacity if set
    if form.max_capacity:
        current_count = await get_form_response_count(db, response_data.form_id)
        if current_count >= form.max_capacity:
            return None  # Form is full
    
    # Create the response
    db_response = FormResponse(
        form_id=response_data.form_id,
        user_reg_no=user_reg_no,
        user_email=user_email,
        user_name=user_name,
        responses=response_data.responses,
        qr_sent=False
    )
    db.add(db_response)
    await db.commit()
    await db.refresh(db_response)
    
    # Get event details for email
    event_date = form.event_date.strftime("%B %d, %Y") if form.event_date else None
    event_time = form.event_date.strftime("%I:%M %p") if form.event_date else None
    event_venue = form.event_venue
    
    # Send appropriate email based on form settings
    try:
        if form.send_qr:
            # Send email with QR code
            registration_id = f"{form.id}-{db_response.id}"
            result = send_qr_email(
                email=user_email,
                registration_id=registration_id,
                form_title=form.form_title,
                user_name=user_name,
                event_date=event_date,
                event_time=event_time,
                event_venue=event_venue
            )
            if result.get("success"):
                db_response.qr_sent = True
                db_response.encrypted_id = result.get("encrypted_id")
                await db.commit()
                await db.refresh(db_response)
        else:
            # Send simple confirmation email
            send_confirmation_email(
                email=user_email,
                form_title=form.form_title,
                user_name=user_name,
                event_date=event_date,
                event_time=event_time,
                event_venue=event_venue
            )
    except Exception as e:
        print(f"Error sending email: {str(e)}")
    
    return db_response


async def get_form_responses(db: AsyncSession, form_id: int) -> List[FormResponse]:
    """Get all responses for a form"""
    result = await db.execute(
        select(FormResponse)
        .where(FormResponse.form_id == form_id)
        .order_by(FormResponse.submitted_at.desc())
    )
    return result.scalars().all()


async def get_user_response_for_form(
    db: AsyncSession, 
    form_id: int, 
    user_email: str
) -> Optional[FormResponse]:
    """Check if user has already responded to a form"""
    result = await db.execute(
        select(FormResponse).where(
            and_(
                FormResponse.form_id == form_id,
                FormResponse.user_email == user_email
            )
        )
    )
    return result.scalar_one_or_none()


async def get_form_response_count(db: AsyncSession, form_id: int) -> int:
    """Get total number of responses for a form"""
    result = await db.execute(
        select(func.count(FormResponse.id)).where(FormResponse.form_id == form_id)
    )
    return result.scalar() or 0


async def get_form_analytics(db: AsyncSession, form_id: int) -> Dict[str, Any]:
    """Get analytics data for a form"""
    form = await get_form_by_id(db, form_id)
    if not form:
        return {}
    
    # Get total responses
    total_responses = await get_form_response_count(db, form_id)
    
    # Calculate remaining slots and response rate
    remaining_slots = None
    response_rate = None
    if form.max_capacity:
        remaining_slots = max(0, form.max_capacity - total_responses)
        response_rate = (total_responses / form.max_capacity) * 100 if form.max_capacity > 0 else 0
    
    # Get responses with user data
    responses = await get_form_responses(db, form_id)
    
    # Get responses by department and year (from response data)
    responses_by_dept = {}
    responses_by_year = {}
    
    for response in responses:
        if isinstance(response.responses, dict):
            dept = response.responses.get('Department', 'Unknown')
            year = response.responses.get('Year', 'Unknown')
            
            responses_by_dept[dept] = responses_by_dept.get(dept, 0) + 1
            responses_by_year[str(year)] = responses_by_year.get(str(year), 0) + 1
    
    return {
        "total_responses": total_responses,
        "remaining_slots": remaining_slots,
        "response_rate": response_rate,
        "responses_by_department": responses_by_dept,
        "responses_by_year": responses_by_year,
        "latest_responses": responses[:10]  # Last 10 responses
    }


async def check_form_availability(db: AsyncSession, form_id: int) -> Dict[str, Any]:
    """Check if form is available for new responses"""
    # First check and close any expired forms
    await check_and_close_expired_forms(db)
    
    form = await get_form_by_id(db, form_id)
    if not form:
        return {"available": False, "reason": "Form not found"}
    
    if not form.is_active:
        return {"available": False, "reason": "Form is not active"}
    
    # Check if form has expired (close_at deadline passed)
    if form.close_at:
        now_utc = datetime.utcnow()
        if now_utc >= form.close_at:
            # Automatically close the form
            form.is_active = False
            form.updated_at = now_utc
            await db.commit()
            return {"available": False, "reason": "Form registration deadline has passed"}
    
    # Check capacity
    if form.max_capacity:
        current_count = await get_form_response_count(db, form_id)
        if current_count >= form.max_capacity:
            return {"available": False, "reason": "Form has reached maximum capacity"}
    
    return {"available": True, "remaining_slots": form.max_capacity - await get_form_response_count(db, form_id) if form.max_capacity else None}


# Field Management CRUD Functions
async def add_field_to_form(db: AsyncSession, form_id: int, field_data: FormFieldCreate) -> FormField:
    """Add a new field to an existing form"""
    db_field = FormField(
        form_id=form_id,
        field_label=field_data.field_label,
        field_type=field_data.field_type,
        is_required=field_data.is_required,
        options=field_data.options,
        is_default=field_data.is_default
    )
    db.add(db_field)
    await db.commit()
    await db.refresh(db_field)
    return db_field


async def update_form_field(db: AsyncSession, field_id: int, field_data: FormFieldUpdate) -> Optional[FormField]:
    """Update an existing form field"""
    result = await db.execute(select(FormField).where(FormField.id == field_id))
    field = result.scalar_one_or_none()
    
    if not field:
        return None
    
    # Update fields
    if field_data.field_label is not None:
        field.field_label = field_data.field_label
    if field_data.field_type is not None:
        field.field_type = field_data.field_type
    if field_data.is_required is not None:
        field.is_required = field_data.is_required
    if field_data.options is not None:
        field.options = field_data.options
    if field_data.is_default is not None:
        field.is_default = field_data.is_default
    
    await db.commit()
    await db.refresh(field)
    return field


async def delete_form_field(db: AsyncSession, field_id: int) -> bool:
    """Delete a form field"""
    result = await db.execute(select(FormField).where(FormField.id == field_id))
    field = result.scalar_one_or_none()
    
    if not field:
        return False
    
    await db.delete(field)
    await db.commit()
    return True


async def get_form_field(db: AsyncSession, field_id: int) -> Optional[FormField]:
    """Get a specific form field by ID"""
    result = await db.execute(select(FormField).where(FormField.id == field_id))
    return result.scalar_one_or_none()