from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import and_
from typing import List, Dict, Any
from api.database import get_db
from api.models.user import User
from api.models.form import FormResponse
from api.schemas.form import (
    FormCreate, 
    FormUpdate, 
    FormOut, 
    FormFieldOut,
    FormFieldCreate,
    FormFieldUpdate,
    FormResponseCreate, 
    FormResponseData, 
    FormSubmissionResponse,
    FormAnalytics
)
from api.crud import form as form_crud
from api.crud import user as user_crud
from api.routers.admin import get_current_admin
import pytz
from datetime import datetime

router = APIRouter(prefix="/forms", tags=["Forms"])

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


# Admin endpoints for form management
@router.post("/", response_model=FormOut, status_code=status.HTTP_201_CREATED)
async def create_form(
    form_data: FormCreate,
    current_admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """
    Create a new form (admin only)
    
    - **form_title**: Title of the form
    - **description**: Optional description
    - **event_id**: Optional event ID to link the form
    - **created_by**: Admin who created the form
    - **fields**: List of form fields to create
    """
    # Ensure created_by is set from admin info
    if not form_data.created_by:
        form_data.created_by = current_admin.get("email", "admin")
    
    form = await form_crud.create_form(db, form_data)
    return form


@router.get("/")
async def list_forms(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db)
):
    """
    Get all forms (public endpoint for users to see available forms)
    """
    forms = await form_crud.get_all_forms(db, skip=skip, limit=limit)
    
    # Add response count and convert times to IST
    result = []
    for form in forms:
        response_count = await form_crud.get_form_response_count(db, form.id)
        result.append({
            "id": form.id,
            "form_title": form.form_title,
            "description": form.description,
            "created_by": form.created_by,
            "event_id": form.event_id,
            "event_date": convert_utc_to_ist(form.event_date) if form.event_date else None,
            "event_venue": form.event_venue,
            "max_capacity": form.max_capacity,
            "send_qr": form.send_qr,
            "close_at": convert_utc_to_ist(form.close_at) if form.close_at else None,
            "is_active": form.is_active,
            "created_at": form.created_at,
            "updated_at": form.updated_at,
            "response_count": response_count,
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
        })
    
    return result


@router.get("/{form_id}")
async def get_form(
    form_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Get form details by ID (public endpoint)
    """
    # Check and close expired forms
    await form_crud.check_and_close_expired_forms(db)
    
    form = await form_crud.get_form_by_id(db, form_id)
    if not form:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Form not found"
        )
    
    response_count = await form_crud.get_form_response_count(db, form_id)
    
    return {
        "id": form.id,
        "form_title": form.form_title,
        "description": form.description,
        "created_by": form.created_by,
        "event_id": form.event_id,
        "event_date": convert_utc_to_ist(form.event_date) if form.event_date else None,
        "event_venue": form.event_venue,
        "max_capacity": form.max_capacity,
        "send_qr": form.send_qr,
        "close_at": convert_utc_to_ist(form.close_at) if form.close_at else None,
        "is_active": form.is_active,
        "created_at": form.created_at,
        "updated_at": form.updated_at,
        "response_count": response_count,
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


@router.put("/{form_id}", response_model=FormOut)
async def update_form(
    form_id: int,
    form_update: FormUpdate,
    current_admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """
    Update form (admin only)
    """
    form = await form_crud.update_form(db, form_id, form_update)
    if not form:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Form not found"
        )
    
    return form


@router.delete("/{form_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_form(
    form_id: int,
    current_admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """
    Delete form and all responses (admin only)
    """
    success = await form_crud.delete_form(db, form_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Form not found"
        )


# User endpoints for form responses
@router.post("/{form_id}/submit", response_model=FormSubmissionResponse)
async def submit_form_response(
    form_id: int,
    response_data: FormResponseCreate,
    current_user: User = Depends(user_crud.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Submit a response to a form (authenticated users only)
    
    User information is automatically captured from authentication
    """
    # Ensure form_id matches
    if response_data.form_id != form_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Form ID mismatch"
        )
    
    # Check if form is available
    availability = await form_crud.check_form_availability(db, form_id)
    if not availability["available"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=availability["reason"]
        )
    
    # Check if user already responded
    existing_response = await form_crud.get_user_response_for_form(
        db, form_id, current_user.email_id
    )
    if existing_response:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You have already submitted a response to this form"
        )
    
    # Create the response
    form_response = await form_crud.create_form_response(
        db, 
        response_data, 
        str(current_user.reg_no) if current_user.reg_no else None, 
        current_user.email_id,
        current_user.name
    )
    
    if not form_response:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unable to submit response."
        )
    
    return FormSubmissionResponse(
        message="Response submitted successfully",
        response_id=form_response.id,
        remaining_slots=None
    )


@router.get("/{form_id}/check-response")
async def check_user_response(
    form_id: int,
    current_user: User = Depends(user_crud.get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Check if current user has already responded to the form
    """
    response = await form_crud.get_user_response_for_form(
        db, form_id, current_user.email_id
    )
    
    return {
        "has_responded": response is not None,
        "response_id": response.id if response else None,
        "submitted_at": response.submitted_at if response else None
    }


@router.get("/{form_id}/availability")
async def check_form_availability(
    form_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Check if form is available for new responses
    """
    return await form_crud.check_form_availability(db, form_id)


# Admin endpoints for form analytics and responses
@router.get("/{form_id}/responses", response_model=List[FormResponseData])
async def get_form_responses(
    form_id: int,
    current_admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """
    Get all responses for a form (admin only)
    """
    # Check if form exists
    form = await form_crud.get_form_by_id(db, form_id)
    if not form:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Form not found"
        )
    
    responses = await form_crud.get_form_responses(db, form_id)
    return responses


@router.get("/{form_id}/analytics", response_model=FormAnalytics)
async def get_form_analytics(
    form_id: int,
    current_admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """
    Get analytics for a form (admin only)
    """
    form = await form_crud.get_form_by_id(db, form_id)
    if not form:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Form not found"
        )
    
    analytics = await form_crud.get_form_analytics(db, form_id)
    return FormAnalytics(**analytics)


@router.get("/event/{event_id}")
async def get_forms_by_event(
    event_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Get all forms for a specific event
    """
    forms = await form_crud.get_forms_by_event(db, event_id)
    
    # Convert times to IST
    result = []
    for form in forms:
        response_count = await form_crud.get_form_response_count(db, form.id)
        result.append({
            "id": form.id,
            "form_title": form.form_title,
            "description": form.description,
            "created_by": form.created_by,
            "event_id": form.event_id,
            "event_date": convert_utc_to_ist(form.event_date) if form.event_date else None,
            "event_venue": form.event_venue,
            "max_capacity": form.max_capacity,
            "send_qr": form.send_qr,
            "close_at": convert_utc_to_ist(form.close_at) if form.close_at else None,
            "is_active": form.is_active,
            "created_at": form.created_at,
            "updated_at": form.updated_at,
            "response_count": response_count,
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
        })
    
    return result


# Field Management Endpoints
@router.post("/{form_id}/fields", response_model=FormFieldOut, status_code=status.HTTP_201_CREATED)
async def add_field_to_form(
    form_id: int,
    field_data: FormFieldCreate,
    current_admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """
    Add a new field to an existing form (admin only)
    """
    # Check if form exists
    form = await form_crud.get_form_by_id(db, form_id)
    if not form:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Form not found"
        )
    
    # Create the field
    field = await form_crud.add_field_to_form(db, form_id, field_data)
    return field


@router.put("/{form_id}/fields/{field_id}", response_model=FormFieldOut)
async def update_form_field(
    form_id: int,
    field_id: int,
    field_data: FormFieldUpdate,
    current_admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """
    Update a specific form field (admin only)
    """
    field = await form_crud.update_form_field(db, field_id, field_data)
    if not field:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Field not found"
        )
    return field


@router.get("/{form_id}/fields/{field_id}", response_model=FormFieldOut)
async def get_form_field(
    form_id: int,
    field_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Get a specific form field by ID
    """
    field = await form_crud.get_form_field(db, field_id)
    if not field:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Field not found"
        )
    return field


@router.delete("/{form_id}/fields/{field_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_form_field(
    form_id: int,
    field_id: int,
    current_admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """
    Delete a form field (admin only)
    """
    success = await form_crud.delete_form_field(db, field_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Field not found"
        )
    return None


@router.post("/{form_id}/toggle-status")
async def toggle_form_status(
    form_id: int,
    current_admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """Toggle form active/inactive status (admin only)"""
    form = await form_crud.get_form_by_id(db, form_id)
    if not form:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Form not found"
        )
    
    # Toggle the status
    form.is_active = not form.is_active
    await db.commit()
    
    return {"message": f"Form {'activated' if form.is_active else 'deactivated'} successfully"}


@router.delete("/{form_id}/responses/email/{email}")
async def delete_response_by_email(
    form_id: int,
    email: str,
    db: AsyncSession = Depends(get_db)
):
    """Delete a form response by user's email (public endpoint)"""
    # Find and delete the response
    result = await db.execute(
        select(FormResponse).where(
            and_(
                FormResponse.form_id == form_id,
                FormResponse.user_email == email
            )
        )
    )
    response = result.scalar_one_or_none()
    
    if not response:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Response not found"
        )
    
    await db.delete(response)
    await db.commit()
    
    return {"message": "Response deleted successfully"}


@router.delete("/{form_id}/responses/{response_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_response_by_id(
    form_id: int,
    response_id: int,
    current_admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """Delete a specific form response by ID (admin only)"""
    # Find the response
    result = await db.execute(
        select(FormResponse).where(
            and_(
                FormResponse.form_id == form_id,
                FormResponse.id == response_id
            )
        )
    )
    response = result.scalar_one_or_none()
    
    if not response:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Response not found"
        )
    
    await db.delete(response)
    await db.commit()
    
    return None
