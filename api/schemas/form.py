from pydantic import BaseModel, EmailStr, validator
from typing import Optional, List, Dict, Any
from datetime import datetime


# User Profile Schemas
class UserProfileBase(BaseModel):
    student_name: str
    register_number: str
    department: str
    year: int
    section: str
    email: EmailStr
    phone_number: str


class UserProfileCreate(UserProfileBase):
    pass


class UserProfileResponse(UserProfileBase):
    id: int

    class Config:
        from_attributes = True


# ------------------------------
# 🧾 Form Field Schemas
# ------------------------------
class FormFieldBase(BaseModel):
    field_label: str
    field_type: str  # e.g. "text", "number", "dropdown", "radio", "checkbox", "email", etc.
    is_required: bool = False
    options: Optional[List[str]] = None  # For dropdown/radio/checkbox options
    is_default: bool = False  # True if default (like name, reg no, etc.)


class FormFieldCreate(FormFieldBase):
    
    @validator('field_type')
    def validate_field_type(cls, v):
        # Add 'select' to the allowed types and normalize it to 'dropdown'
        allowed_types = ['text', 'number', 'dropdown', 'select', 'radio', 'checkbox', 'email', 'phone', 'textarea']
        if v not in allowed_types:
            raise ValueError(f'field_type must be one of {allowed_types}')
        
        # Normalize 'select' to 'dropdown' for consistency
        if v == 'select':
            return 'dropdown'
        return v
    
    @validator('options')
    def validate_options(cls, v, values):
        # Check if field_type requires options (both 'dropdown' and 'select')
        if 'field_type' in values and values['field_type'] in ['dropdown', 'select', 'radio', 'checkbox']:
            if not v or len(v) == 0:
                raise ValueError(f'options are required for {values["field_type"]} fields')
        return v


class FormFieldUpdate(BaseModel):
    field_label: Optional[str] = None
    field_type: Optional[str] = None
    is_required: Optional[bool] = None
    options: Optional[List[str]] = None
    is_default: Optional[bool] = None
    
    @validator('field_type')
    def validate_field_type(cls, v):
        if v is not None:
            # Add 'select' and normalize it
            allowed_types = ['text', 'number', 'dropdown', 'select', 'radio', 'checkbox', 'email', 'phone', 'textarea']
            if v not in allowed_types:
                raise ValueError(f'field_type must be one of {allowed_types}')
            
            # Normalize 'select' to 'dropdown'
            if v == 'select':
                return 'dropdown'
        return v


class FormFieldOut(FormFieldBase):
    id: int

    class Config:
        from_attributes = True


# ------------------------------
# 📋 Form Schemas
# ------------------------------
class FormBase(BaseModel):
    form_title: str
    description: Optional[str] = None
    created_by: str
    event_id: Optional[int] = None
    event_date: Optional[datetime] = None  # Date and time of event
    event_venue: Optional[str] = None  # Venue of event
    max_capacity: Optional[int] = None  # Maximum registrations allowed
    send_qr: bool = False  # Whether to send QR code on registration


class FormCreate(FormBase):
    fields: Optional[List[FormFieldCreate]] = []


class FormUpdate(BaseModel):
    form_title: Optional[str] = None
    description: Optional[str] = None
    event_id: Optional[int] = None
    event_date: Optional[datetime] = None
    event_venue: Optional[str] = None
    max_capacity: Optional[int] = None
    send_qr: Optional[bool] = None
    close_at: Optional[datetime] = None
    modified_by: Optional[str] = None
    fields: Optional[List[FormFieldCreate]] = None


class FormOut(FormBase):
    id: int
    is_active: bool
    created_at: datetime
    updated_at: datetime
    fields: List[FormFieldOut] = []
    response_count: Optional[int] = 0  # Will be added dynamically

    class Config:
        from_attributes = True


class FormListResponse(BaseModel):
    id: int
    form_title: str
    description: Optional[str] = None
    event_id: Optional[int] = None
    event_name: Optional[str] = None
    event_date: Optional[datetime] = None
    event_venue: Optional[str] = None
    max_capacity: Optional[int] = None
    send_qr: bool = False
    response_count: int = 0
    is_active: bool
    created_by: str
    created_at: datetime

    class Config:
        from_attributes = True


# Form Response Schemas
class FormResponseCreate(BaseModel):
    form_id: int
    responses: Dict[str, Any]  # Field label -> user input mapping (can be string or list for checkboxes)
    
    @validator('responses')
    def validate_responses(cls, v):
        if not isinstance(v, dict):
            raise ValueError('responses must be a dictionary')
        
        # Validate that values are either strings, numbers, or lists
        for key, value in v.items():
            if not isinstance(value, (str, int, float, list, bool)):
                raise ValueError(f'Response for "{key}" must be a string, number, boolean, or list')
            
            # If it's a list (for checkbox), ensure all items are strings
            if isinstance(value, list):
                if not all(isinstance(item, str) for item in value):
                    raise ValueError(f'All items in "{key}" must be strings')
        return v


class FormResponseData(BaseModel):
    id: int
    form_id: int
    user_reg_no: Optional[str] = None
    user_email: str
    user_name: Optional[str] = None
    responses: Dict[str, Any]
    submitted_at: datetime
    qr_sent: bool = False
    encrypted_id: Optional[str] = None

    class Config:
        from_attributes = True


class FormSubmissionResponse(BaseModel):
    message: str
    response_id: int
    remaining_slots: Optional[int] = None
    qr_sent: bool = False  # Whether QR was sent to user


# Form Analytics
class FormAnalytics(BaseModel):
    total_responses: int
    remaining_slots: Optional[int] = None
    response_rate: Optional[float] = None  # If max_capacity is set
    responses_by_department: Dict[str, int] = {}
    responses_by_year: Dict[str, int] = {}
    latest_responses: List[FormResponseData] = []


# QR Code Email Request
class QREmailRequest(BaseModel):
    registration_id: str
    email: EmailStr
    form_title: str
    user_name: Optional[str] = None