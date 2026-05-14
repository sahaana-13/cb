from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.responses import JSONResponse, FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import func, delete, update
from api.database import get_db
from api.models.form import Form, FormResponse, FormField
from api.models.user import User
from api.models.op_user import OpUser
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime, timedelta
from jose import JWTError, jwt
import os
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests
from fastapi.responses import RedirectResponse
import httpx
import pandas as pd
import tempfile
import json
import pytz

router = APIRouter(prefix="/forms-admin", tags=["Forms Admin"])

FRONTEND_URL = os.getenv("FRONTEND_URL")
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID")
BACKEND_URL = os.getenv("BACKEND_URL")
# Use the same redirect URI as the main OAuth but with state parameter
GOOGLE_REDIRECT_URI = os.getenv("REDIRECT_URI")

# IST timezone
IST = pytz.timezone('Asia/Kolkata')

def convert_utc_to_ist(dt: datetime) -> datetime:
    """Convert UTC datetime to IST"""
    if dt is None:
        return None
    if dt.tzinfo is None:
        # Assume UTC if no timezone
        dt = pytz.UTC.localize(dt)
    return dt.astimezone(IST)

# JWT Configuration for forms admin
SECRET_KEY = os.getenv("ADMIN_SECRET_KEY")
ALGORITHM = os.getenv("ADMIN_ALGORITHM", "HS256")
FORMS_ADMIN_ACCESS_TOKEN_EXPIRE_MINUTES = 60

def create_forms_admin_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_forms_admin(request: Request, db: AsyncSession = Depends(get_db)) -> OpUser:
    """
    Verify forms admin JWT token and fetch user from op_users table
    Works exactly like get_current_user but fetches from op_users instead of users table
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Forms Admin authentication required",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    # Get token from Authorization header only (no cookie support)
    token = request.headers.get("Authorization")
    if not token:
        raise credentials_exception
    
    # Parse "Bearer <token>" format
    parts = token.split()
    if len(parts) == 2 and parts[0].lower() == "bearer":
        token = parts[1]
    elif len(parts) != 1:
        raise credentials_exception
    
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    
    # Fetch user from op_users table
    result = await db.execute(select(OpUser).where(OpUser.email_id == email))
    op_user = result.scalar_one_or_none()
    
    if op_user is None:
        raise credentials_exception
    
    return op_user

# Response Models
class OpUserProfile(BaseModel):
    email_id: str
    name: Optional[str]
    profile_picture: Optional[str]
    createdat: datetime
    modifiedat: datetime

class FormStats(BaseModel):
    total_forms: int
    active_forms: int
    inactive_forms: int
    total_responses: int

class IndividualFormStats(BaseModel):
    form_id: int
    form_title: str
    total_responses: int
    attended_count: int
    not_attended_count: int
    attendance_rate: float
    is_active: bool
    max_capacity: Optional[int]
    remaining_slots: Optional[int]

class FormListItem(BaseModel):
    id: int
    form_title: str
    description: Optional[str]
    is_active: bool
    created_at: datetime
    response_count: int
    max_capacity: Optional[int]
    close_at: Optional[datetime] = None
    created_by: str
    modified_by: Optional[str] = None

class FormsListResponse(BaseModel):
    forms: List[FormListItem]
    total_count: int

class FieldCreateRequest(BaseModel):
    field_label: str
    field_type: str
    is_required: bool = False
    options: Optional[List[str]] = None
    is_default: bool = False

class FormUpdateRequest(BaseModel):
    form_title: Optional[str] = None
    description: Optional[str] = None
    event_date: Optional[datetime] = None
    event_venue: Optional[str] = None
    max_capacity: Optional[int] = None
    send_qr: Optional[bool] = None
    close_at: Optional[datetime] = None

class FormCreateRequest(BaseModel):
    form_title: str
    description: Optional[str] = None
    event_date: Optional[datetime] = None
    event_venue: Optional[str] = None
    max_capacity: Optional[int] = None
    send_qr: bool = False
    close_at: Optional[datetime] = None
    fields: Optional[List[FieldCreateRequest]] = []

# Authentication Routes - Google OAuth based

@router.get("/login")
async def forms_admin_login_redirect():
    """
    Step 1️⃣: Redirect user to Google OAuth login page with forms-admin state
    """
    return {
        "url":f"https://accounts.google.com/o/oauth2/v2/auth"
        f"?client_id={GOOGLE_CLIENT_ID}"
        f"&redirect_uri={GOOGLE_REDIRECT_URI}"
        f"&response_type=code"
        f"&scope=openid%20email%20profile"
        f"&state=forms-admin"
    }


# Callback will be handled by the existing /auth/callback endpoint in oauth.py
# The state parameter will be used to determine if it's a forms-admin login

@router.get("/profile", response_model=OpUserProfile)
async def get_forms_admin_profile(
    current_admin: OpUser = Depends(get_current_forms_admin)
):
    """
    Get current forms admin profile information from op_users table
    Returns user details including email, name, profile picture, and timestamps
    """
    return OpUserProfile(
        email_id=current_admin.email_id,
        name=current_admin.name,
        profile_picture=current_admin.profile_picture,
        createdat=current_admin.createdat,
        modifiedat=current_admin.modifiedat
    )

@router.post("/logout")
async def forms_admin_logout(current_admin: OpUser = Depends(get_current_forms_admin)):
    """
    Forms admin logout API endpoint
    
    Note: Since JWT tokens are stateless, logout is handled client-side
    by discarding the token. This endpoint confirms successful authentication.
    """
    return {"message": "Logout successful", "detail": "Please discard your access token"}

# Dashboard Routes  
@router.get("/dashboard", response_model=FormStats)
async def forms_admin_dashboard(
    request: Request,
    current_admin: OpUser = Depends(get_current_forms_admin),
    db: AsyncSession = Depends(get_db)
):
    """
    Forms admin dashboard API endpoint
    
    Returns dashboard statistics for forms management
    Requires authentication via Bearer token
    """
    # Total forms count
    total_forms_query = select(func.count(Form.id))
    total_forms = (await db.execute(total_forms_query)).scalar() or 0
    
    # Active forms count
    active_forms_query = select(func.count(Form.id)).where(Form.is_active == True)
    active_forms = (await db.execute(active_forms_query)).scalar() or 0
    
    # Inactive forms count
    inactive_forms = total_forms - active_forms
    
    # Total responses count
    total_responses_query = select(func.count(FormResponse.id))
    total_responses = (await db.execute(total_responses_query)).scalar() or 0
    
    return FormStats(
        total_forms=total_forms,
        active_forms=active_forms,
        inactive_forms=inactive_forms,
        total_responses=total_responses
    )

# API Routes for Form Management
@router.get("/stats", response_model=FormStats)
async def get_all_forms_stats(
    current_admin: OpUser = Depends(get_current_forms_admin),
    db: AsyncSession = Depends(get_db)
):
    """Get overall forms statistics"""
    # Total forms count
    total_forms_query = select(func.count(Form.id))
    total_forms = (await db.execute(total_forms_query)).scalar()
    
    # Active forms count
    active_forms_query = select(func.count(Form.id)).where(Form.is_active == True)
    active_forms = (await db.execute(active_forms_query)).scalar()
    
    # Inactive forms count
    inactive_forms = total_forms - active_forms
    
    # Total responses count
    total_responses_query = select(func.count(FormResponse.id))
    total_responses = (await db.execute(total_responses_query)).scalar()
    
    return FormStats(
        total_forms=total_forms,
        active_forms=active_forms,
        inactive_forms=inactive_forms,
        total_responses=total_responses
    )

class FormCountResponse(BaseModel):
    form_id: int
    count: int

@router.get("/count/{form_id}", response_model=FormCountResponse)
async def get_form_count_by_id(
    form_id: int,
    current_admin: OpUser = Depends(get_current_forms_admin),
    db: AsyncSession = Depends(get_db)
):
    """Get response count for a specific form by ID"""
    
    # Check if form exists
    form_query = select(Form).where(Form.id == form_id)
    result = await db.execute(form_query)
    form = result.scalar_one_or_none()
    
    if not form:
        raise HTTPException(status_code=404, detail="Form not found")
    
    # Total responses count for this form
    total_responses_query = select(func.count(FormResponse.id)).where(FormResponse.form_id == form_id)
    total_responses = (await db.execute(total_responses_query)).scalar() or 0
    
    return FormCountResponse(
        form_id=form_id,
        count=total_responses
    )

@router.get("/forms", response_model=FormsListResponse)
async def get_all_forms(
    skip: int = 0, 
    limit: int = 100, 
    status_filter: Optional[str] = None,
    current_admin: OpUser = Depends(get_current_forms_admin),
    db: AsyncSession = Depends(get_db)
):
    """Get all forms with pagination and filtering"""
    from api.crud import form as form_crud
    
    # Check and close expired forms first
    await form_crud.check_and_close_expired_forms(db)
    
    # Base query
    query = select(Form, func.count(FormResponse.id).label('response_count')).outerjoin(
        FormResponse, FormResponse.form_id == Form.id
    ).group_by(Form.id)
    
    # Apply status filter
    if status_filter == "active":
        query = query.where(Form.is_active == True)
    elif status_filter == "inactive":
        query = query.where(Form.is_active == False)
    
    # Get total count
    count_query = select(func.count(Form.id))
    if status_filter == "active":
        count_query = count_query.where(Form.is_active == True)
    elif status_filter == "inactive":
        count_query = count_query.where(Form.is_active == False)
    
    total_count = (await db.execute(count_query)).scalar()
    
    # Apply pagination
    query = query.offset(skip).limit(limit).order_by(Form.created_at.desc())
    
    result = await db.execute(query)
    forms_data = result.all()
    
    forms = []
    for form, response_count in forms_data:
        forms.append(FormListItem(
            id=form.id,
            form_title=form.form_title,
            description=form.description,
            is_active=form.is_active,
            created_at=form.created_at,
            response_count=response_count or 0,
            max_capacity=form.max_capacity,
            close_at=convert_utc_to_ist(form.close_at) if form.close_at else None,
            created_by=form.created_by,
            modified_by=form.modified_by
        ))
    
    return FormsListResponse(forms=forms, total_count=total_count)

@router.post("/forms", status_code=status.HTTP_201_CREATED)
async def create_form_admin(
    form_data: FormCreateRequest,
    current_admin: OpUser = Depends(get_current_forms_admin),
    db: AsyncSession = Depends(get_db)
):
    """Create a new form (forms admin only)"""
    from api.crud import form as form_crud
    from api.schemas.form import FormCreate, FormFieldCreate
    
    # Convert fields from request format to schema format
    fields_create = []
    for field in form_data.fields:
        fields_create.append(FormFieldCreate(
            field_label=field.field_label,
            field_type=field.field_type,
            is_required=field.is_required,
            options=field.options,
            is_default=field.is_default
        ))
    
    # Create form data object
    form_create = FormCreate(
        form_title=form_data.form_title,
        description=form_data.description,
        event_date=form_data.event_date,
        event_venue=form_data.event_venue,
        max_capacity=form_data.max_capacity,
        send_qr=form_data.send_qr,
        close_at=form_data.close_at,
        created_by=current_admin.email_id,
        fields=fields_create
    )
    
    # Create the form
    form = await form_crud.create_form(db, form_create)
    
    # Return form data
    return {
        "id": form.id,
        "form_title": form.form_title,
        "description": form.description,
        "event_date": convert_utc_to_ist(form.event_date) if form.event_date else None,
        "event_venue": form.event_venue,
        "max_capacity": form.max_capacity,
        "send_qr": form.send_qr,
        "close_at": convert_utc_to_ist(form.close_at) if form.close_at else None,
        "is_active": form.is_active,
        "created_at": form.created_at,
        "created_by": form.created_by
    }

@router.post("/forms/{form_id}/toggle-status")
async def toggle_form_status(
    form_id: int, 
    current_admin: OpUser = Depends(get_current_forms_admin),
    db: AsyncSession = Depends(get_db)
):
    """Toggle form active/inactive status"""
    # Get the form
    query = select(Form).where(Form.id == form_id)
    result = await db.execute(query)
    form = result.scalar_one_or_none()
    
    if not form:
        raise HTTPException(status_code=404, detail="Form not found")
    
    # Toggle status
    form.is_active = not form.is_active
    form.modified_by = current_admin.email_id
    form.updated_at = datetime.utcnow()
    await db.commit()
    
    return {"message": f"Form {'activated' if form.is_active else 'deactivated'} successfully"}

@router.delete("/forms/{form_id}")
async def delete_form(
    form_id: int, 
    current_admin: OpUser = Depends(get_current_forms_admin),
    db: AsyncSession = Depends(get_db)
):
    """Delete a form and all its related data"""
    # Check if form exists
    form_query = select(Form).where(Form.id == form_id)
    result = await db.execute(form_query)
    form = result.scalar_one_or_none()
    
    if not form:
        raise HTTPException(status_code=404, detail="Form not found")
    
    try:
        # Delete form responses
        await db.execute(delete(FormResponse).where(FormResponse.form_id == form_id))
        
        # Delete form fields
        await db.execute(delete(FormField).where(FormField.form_id == form_id))
        
        # Delete form
        await db.execute(delete(Form).where(Form.id == form_id))
        
        await db.commit()
        return {"message": "Form deleted successfully"}
        
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to delete form: {str(e)}")

@router.get("/forms/{form_id}/responses")
async def get_form_responses(
    form_id: int, 
    current_admin: OpUser = Depends(get_current_forms_admin),
    db: AsyncSession = Depends(get_db)
):
    """Get all responses for a specific form"""
    # Check if form exists
    form_query = select(Form).where(Form.id == form_id)
    result = await db.execute(form_query)
    form = result.scalar_one_or_none()
    
    if not form:
        raise HTTPException(status_code=404, detail="Form not found")
    
    # Get responses
    responses_query = select(FormResponse).where(FormResponse.form_id == form_id).order_by(FormResponse.submitted_at.desc())
    result = await db.execute(responses_query)
    responses = result.scalars().all()
    
    return {
        "form_title": form.form_title,
        "total_responses": len(responses),
        "responses": [
            {
                "id": response.id,
                "user_email": response.user_email,
                "user_name": response.user_name,
                "responses": response.responses,
                "submitted_at": response.submitted_at,
                "attended": response.attended
            }
            for response in responses
        ]
    }

@router.get("/forms/{form_id}/download-forms")
async def download_form_responses_excel(
    form_id: int,
    current_admin: OpUser = Depends(get_current_forms_admin),
    db: AsyncSession = Depends(get_db)
):
    """Download form responses as Excel file (forms admin only)"""
    # Check if form exists
    form_query = select(Form).where(Form.id == form_id)
    result = await db.execute(form_query)
    form = result.scalar_one_or_none()
    
    if not form:
        raise HTTPException(status_code=404, detail="Form not found")
    
    # Get form fields to create proper column headers
    fields_query = select(FormField).where(FormField.form_id == form_id).order_by(FormField.id)
    fields_result = await db.execute(fields_query)
    form_fields = fields_result.scalars().all()
    
    # Get responses
    responses_query = select(FormResponse).where(FormResponse.form_id == form_id).order_by(FormResponse.submitted_at.desc())
    result = await db.execute(responses_query)
    responses = result.scalars().all()
    
    # Prepare data for Excel export
    excel_data = []
    
    # Create column headers - Start with ID
    headers = ["ID"]
    
    # Add field labels as columns (these contain Name, Email, Register Number, etc.)
    field_labels = [field.field_label for field in form_fields]
    headers.extend(field_labels)
    
    # Add Attended column only if form has QR enabled
    if form.send_qr:
        headers.append("Attended")
    
    # Add Submitted At at the end
    headers.append("Submitted At")
    
    # Process each response
    for response in responses:
        # Start with ID
        row_data = [response.id]
        
        # Parse response data and match with fields
        try:
            response_dict = json.loads(response.responses) if isinstance(response.responses, str) else response.responses
        except (json.JSONDecodeError, TypeError):
            response_dict = {}
        
        # Add field responses in order (this includes Name, Email, etc. from the form)
        for field in form_fields:
            field_value = response_dict.get(field.field_label, "")
            # Handle list values (for multi-select fields)
            if isinstance(field_value, list):
                field_value = ", ".join(str(v) for v in field_value)
            row_data.append(str(field_value) if field_value is not None else "")
        
        # Add Attended only if form has QR enabled
        if form.send_qr:
            row_data.append("Yes" if response.attended else "No")
        
        # Add Submitted At at the end
        row_data.append(response.submitted_at.strftime("%Y-%m-%d %H:%M:%S") if response.submitted_at else "")
        
        excel_data.append(row_data)
    
    # Create DataFrame
    df = pd.DataFrame(excel_data, columns=headers)
    
    # Create temporary file
    with tempfile.NamedTemporaryFile(delete=False, suffix='.xlsx') as tmp_file:
        # Write to Excel
        with pd.ExcelWriter(tmp_file.name, engine='openpyxl') as writer:
            df.to_excel(writer, sheet_name='Form Responses', index=False)
            
            # Get the workbook and worksheet to add formatting
            workbook = writer.book
            worksheet = writer.sheets['Form Responses']
            
            # Auto-adjust column widths
            for column in worksheet.columns:
                max_length = 0
                column_letter = column[0].column_letter
                for cell in column:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass
                adjusted_width = min(max_length + 2, 50)  # Cap at 50 characters
                worksheet.column_dimensions[column_letter].width = adjusted_width
        
        # Generate filename - replace spaces with underscores for better compatibility
        safe_form_title = "".join(c for c in form.form_title if c.isalnum() or c in (' ', '-', '_')).rstrip()
        safe_form_title = safe_form_title.replace(' ', '_')  # Replace spaces with underscores
        filename = f"{safe_form_title}_responses_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        
        return FileResponse(
            path=tmp_file.name,
            filename=filename,
            media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )

@router.get("/forms/{form_id}/builder")
async def get_form_builder_data(
    form_id: int,
    current_admin: OpUser = Depends(get_current_forms_admin),
    db: AsyncSession = Depends(get_db)
):
    """Get form data for the form builder interface"""
    from api.crud import form as form_crud
    
    # Get form with fields
    form = await form_crud.get_form_by_id(db, form_id)
    if not form:
        raise HTTPException(status_code=404, detail="Form not found")
    
    # Get response count
    response_count = await form_crud.get_form_response_count(db, form_id)
    
    return {
        "form": {
            "id": form.id,
            "form_title": form.form_title,
            "description": form.description,
            "event_date": convert_utc_to_ist(form.event_date) if form.event_date else None,
            "event_venue": form.event_venue,
            "max_capacity": form.max_capacity,
            "send_qr": form.send_qr,
            "close_at": convert_utc_to_ist(form.close_at) if form.close_at else None,
            "is_active": form.is_active,
            "response_count": response_count,
            "created_by": form.created_by,
            "modified_by": form.modified_by,
            "fields": [
                {
                    "id": field.id,
                    "field_label": field.field_label,
                    "field_type": field.field_type,
                    "is_required": field.is_required,
                    "options": field.options,
                    "is_default": field.is_default
                }
                for field in form.fields
            ]
        }
    }

# Field Management Endpoints for Forms Admin
@router.post("/forms/{form_id}/fields")
async def add_field_to_form_admin(
    form_id: int,
    field_data: FieldCreateRequest,
    current_admin: OpUser = Depends(get_current_forms_admin),
    db: AsyncSession = Depends(get_db)
):
    """Add a new field to an existing form (forms admin only)"""
    from api.crud import form as form_crud
    from api.schemas.form import FormFieldCreate
    
    # Check if form exists
    form = await form_crud.get_form_by_id(db, form_id)
    if not form:
        raise HTTPException(status_code=404, detail="Form not found")
    
    # Create field data object
    field_create = FormFieldCreate(
        field_label=field_data.field_label,
        field_type=field_data.field_type,
        is_required=field_data.is_required,
        options=field_data.options,
        is_default=field_data.is_default
    )
    
    # Create the field
    field = await form_crud.add_field_to_form(db, form_id, field_create)
    return {
        "id": field.id,
        "field_label": field.field_label,
        "field_type": field.field_type,
        "is_required": field.is_required,
        "options": field.options,
        "is_default": field.is_default
    }

@router.put("/forms/{form_id}/fields/{field_id}")
async def update_form_field_admin(
    form_id: int,
    field_id: int,
    field_data: FieldCreateRequest,
    current_admin: OpUser = Depends(get_current_forms_admin),
    db: AsyncSession = Depends(get_db)
):
    """Update a specific form field (forms admin only)"""
    from api.crud import form as form_crud
    from api.schemas.form import FormFieldUpdate
    
    # Create field update object
    field_update = FormFieldUpdate(
        field_label=field_data.field_label,
        field_type=field_data.field_type,
        is_required=field_data.is_required,
        options=field_data.options,
        is_default=field_data.is_default
    )
    
    field = await form_crud.update_form_field(db, field_id, field_update)
    if not field:
        raise HTTPException(status_code=404, detail="Field not found")
    
    return {
        "id": field.id,
        "field_label": field.field_label,
        "field_type": field.field_type,
        "is_required": field.is_required,
        "options": field.options,
        "is_default": field.is_default
    }

@router.get("/forms/{form_id}/fields/{field_id}")
async def get_form_field_admin(
    form_id: int,
    field_id: int,
    current_admin: OpUser = Depends(get_current_forms_admin),
    db: AsyncSession = Depends(get_db)
):
    """Get a specific form field by ID (forms admin only)"""
    from api.crud import form as form_crud
    
    field = await form_crud.get_form_field(db, field_id)
    if not field:
        raise HTTPException(status_code=404, detail="Field not found")
    
    return {
        "id": field.id,
        "field_label": field.field_label,
        "field_type": field.field_type,
        "is_required": field.is_required,
        "options": field.options,
        "is_default": field.is_default
    }

@router.delete("/forms/{form_id}/fields/{field_id}")
async def delete_form_field_admin(
    form_id: int,
    field_id: int,
    current_admin: OpUser = Depends(get_current_forms_admin),
    db: AsyncSession = Depends(get_db)
):
    """Delete a form field (forms admin only)"""
    from api.crud import form as form_crud
    
    success = await form_crud.delete_form_field(db, field_id)
    if not success:
        raise HTTPException(status_code=404, detail="Field not found")
    
    return {"message": "Field deleted successfully"}

@router.put("/forms/{form_id}")
async def update_form_admin(
    form_id: int,
    form_data: FormUpdateRequest,
    current_admin: OpUser = Depends(get_current_forms_admin),
    db: AsyncSession = Depends(get_db)
):
    """Update form information (forms admin only)"""
    from api.crud import form as form_crud
    from api.schemas.form import FormUpdate
    
    # Get only the fields that were explicitly set in the request
    update_dict = form_data.model_dump(exclude_unset=True)
    
    # Always set modified_by to current admin
    update_dict["modified_by"] = current_admin.email_id
    
    form_update = FormUpdate(**update_dict)
    
    form = await form_crud.update_form(db, form_id, form_update)
    if not form:
        raise HTTPException(status_code=404, detail="Form not found")
    
    return {
        "id": form.id,
        "form_title": form.form_title,
        "description": form.description,
        "event_date": convert_utc_to_ist(form.event_date) if form.event_date else None,
        "event_venue": form.event_venue,
        "max_capacity": form.max_capacity,
        "send_qr": form.send_qr,
        "close_at": convert_utc_to_ist(form.close_at) if form.close_at else None,
        "is_active": form.is_active
    }