from fastapi import APIRouter, Depends, HTTPException, status, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import func, delete, distinct, Integer
from api.database import get_db
from api.models.user import User
from api.models.form import Form as FormModel, FormResponse, FormField
from api.crud import form as form_crud
from jose import JWTError, jwt
from datetime import datetime, timedelta
from typing import Optional
import os
import json

router = APIRouter(prefix="/admin", tags=["Admin"])
templates = Jinja2Templates(directory="api/templates")

# Simple admin credentials from environment
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")

# JWT Configuration for admin
SECRET_KEY = os.getenv("ADMIN_SECRET_KEY")
ALGORITHM = os.getenv("ADMIN_ALGORITHM")
ADMIN_ACCESS_TOKEN_EXPIRE_MINUTES = 60


def create_admin_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


async def get_current_admin_from_cookie(request: Request):
    token = request.cookies.get("admin_session")
    if not token:
        return None
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        if payload.get("sub") == "admin":
            return {"username": "admin"}
    except JWTError:
        return None
    return None


async def get_current_admin(request: Request) -> dict:
    """
    Verify admin JWT token - supports both header and cookie auth
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Admin authentication required",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    token = None
    
    # First try Authorization header
    auth_header = request.headers.get("Authorization")
    if auth_header:
        parts = auth_header.split()
        if len(parts) == 2 and parts[0].lower() == "bearer":
            token = parts[1]
        elif len(parts) != 1:
            raise credentials_exception
    
    # Fallback to cookie-based auth
    if not token:
        token = request.cookies.get("admin_session")
    
    if not token:
        raise credentials_exception
    
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        if payload.get("sub") != "admin":
            raise credentials_exception
        return {"username": "admin"}
    except JWTError:
        raise credentials_exception


@router.get("/login", response_class=HTMLResponse)
async def admin_login_form(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})


@router.post("/login")
async def admin_login_for_access_token(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
):
    if username != ADMIN_USERNAME or password != ADMIN_PASSWORD:
        return templates.TemplateResponse(
            "login.html",
            {"request": request, "error": "Invalid admin credentials"},
            status_code=401,
        )

    access_token_expires = timedelta(minutes=ADMIN_ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_admin_access_token(
        data={"sub": "admin"}, expires_delta=access_token_expires
    )

    response = RedirectResponse(url="/admin/dashboard", status_code=status.HTTP_303_SEE_OTHER)
    response.set_cookie(
        key="admin_session",
        value=access_token,
        httponly=True,
        max_age=access_token_expires.total_seconds(),
        samesite="lax",
    )
    return response


@router.get("/logout")
async def admin_logout():
    response = RedirectResponse(url="/admin/login", status_code=status.HTTP_303_SEE_OTHER)
    response.delete_cookie("admin_session")
    return response


@router.get("/dashboard", response_class=HTMLResponse)
async def admin_dashboard(
    request: Request,
    admin_user: dict = Depends(get_current_admin_from_cookie),
    db: AsyncSession = Depends(get_db)
):
    if not admin_user:
        return RedirectResponse(url="/admin/login", status_code=status.HTTP_303_SEE_OTHER)
    
    # Get system statistics (count by email_id since reg_no can be null)
    user_count_result = await db.execute(select(func.count(User.email_id)))
    user_count = user_count_result.scalar()
    
    # Get form statistics
    form_count_result = await db.execute(select(func.count(FormModel.id)))
    form_count = form_count_result.scalar()
    
    # Get form response count (total form submissions)
    form_response_count_result = await db.execute(select(func.count(FormResponse.id)))
    form_response_count = form_response_count_result.scalar() or 0
    
    # Get recent forms with response counts
    recent_forms_result = await db.execute(
        select(
            FormModel.id,
            FormModel.form_title,
            FormModel.is_active,
            FormModel.created_at,
            func.count(FormResponse.id).label('response_count')
        )
        .outerjoin(FormResponse, FormModel.id == FormResponse.form_id)
        .group_by(FormModel.id, FormModel.form_title, FormModel.is_active, FormModel.created_at)
        .order_by(FormModel.created_at.desc())
        .limit(5)
    )
    recent_forms_raw = recent_forms_result.all()
    
    # Format recent forms
    recent_forms = []
    for form_id, form_title, is_active, created_at, response_count in recent_forms_raw:
        recent_forms.append({
            'id': form_id,
            'form_title': form_title,
            'response_count': response_count or 0,
            'is_active': is_active,
            'created_at': created_at
        })
    
    # Get recent form responses for dashboard
    recent_form_responses_result = await db.execute(
        select(
            FormResponse.id,
            FormResponse.user_name,
            FormResponse.user_email,
            FormResponse.user_reg_no,
            FormResponse.submitted_at,
            FormResponse.attended,
            FormModel.form_title
        )
        .join(FormModel, FormResponse.form_id == FormModel.id)
        .order_by(FormResponse.submitted_at.desc())
        .limit(10)
    )
    recent_form_responses_raw = recent_form_responses_result.all()
    
    # Format recent form responses
    recent_form_responses = []
    for resp_id, user_name, user_email, reg_no, submitted_at, attended, form_title in recent_form_responses_raw:
        recent_form_responses.append({
            'id': resp_id,
            'user_name': user_name or reg_no,
            'user_email': user_email,
            'form_title': form_title,
            'submitted_at': submitted_at,
            'attended': attended
        })
    
    # Get forms with response counts for stats
    forms_with_stats_result = await db.execute(
        select(
            FormModel.id,
            FormModel.form_title,
            FormModel.is_active,
            func.count(FormResponse.id).label('response_count'),
            func.sum(func.cast(FormResponse.attended, Integer)).label('attended_count')
        )
        .outerjoin(FormResponse, FormModel.id == FormResponse.form_id)
        .group_by(FormModel.id, FormModel.form_title, FormModel.is_active)
        .order_by(func.count(FormResponse.id).desc())
        .limit(10)
    )
    forms_with_stats_raw = forms_with_stats_result.all()
    
    # Format forms with stats
    forms_with_stats = []
    for form_id, form_title, is_active, response_count, attended_count in forms_with_stats_raw:
        forms_with_stats.append({
            'id': form_id,
            'form_title': form_title,
            'is_active': is_active,
            'response_count': response_count or 0,
            'attended_count': attended_count or 0
        })
    
    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "admin_user": admin_user,
        "active_page": "dashboard",
        "user_count": user_count,
        "form_count": form_count,
        "form_response_count": form_response_count,
        "recent_forms": recent_forms,
        "recent_form_responses": recent_form_responses,
        "forms_with_stats": forms_with_stats
    })

# Forms Management Routes
@router.get("/forms", response_class=HTMLResponse)
async def admin_forms_page(
    request: Request,
    admin_user: dict = Depends(get_current_admin_from_cookie),
    db: AsyncSession = Depends(get_db)
):
    if not admin_user:
        return RedirectResponse(url="/admin/login", status_code=status.HTTP_303_SEE_OTHER)
    
    # Get all forms with response counts and field counts
    forms_result = await db.execute(
        select(
            FormModel,
            func.count(distinct(FormResponse.id)).label('response_count'),
            func.count(distinct(FormField.id)).label('field_count')
        )
        .outerjoin(FormResponse, FormModel.id == FormResponse.form_id)
        .outerjoin(FormField, FormModel.id == FormField.form_id)
        .group_by(FormModel.id, FormModel.form_title, FormModel.description, 
                 FormModel.is_active, FormModel.created_at)
        .order_by(FormModel.created_at.desc())
    )
    forms_raw = forms_result.all()
    
    # Format forms data
    forms = []
    for form, response_count, field_count in forms_raw:
        forms.append({
            'id': form.id,
            'form_title': form.form_title,
            'description': form.description,
            'response_count': response_count or 0,
            'field_count': field_count or 0,
            'is_active': form.is_active,
            'created_at': form.created_at,
            'created_by': form.created_by
        })
    
    return templates.TemplateResponse("forms.html", {
        "request": request,
        "admin_user": admin_user,
        "active_page": "forms",
        "forms": forms
    })


# Additional Form Management Routes
@router.get("/forms/{form_id}", response_class=HTMLResponse)
async def view_form_details(
    form_id: int,
    request: Request,
    admin_user: dict = Depends(get_current_admin_from_cookie),
    db: AsyncSession = Depends(get_db)
):
    """View detailed form information and responses"""
    if not admin_user:
        return RedirectResponse(url="/admin/login", status_code=status.HTTP_303_SEE_OTHER)
    
    form = await form_crud.get_form_by_id(db, form_id)
    if not form:
        raise HTTPException(status_code=404, detail="Form not found")
    
    # Get all responses for this form
    responses = await form_crud.get_form_responses(db, form_id)
    
    # Get response count
    response_count = await form_crud.get_form_response_count(db, form_id)
    
    # Get attended count
    attended_count_result = await db.execute(
        select(func.count(FormResponse.id)).where(
            FormResponse.form_id == form_id,
            FormResponse.attended == True
        )
    )
    attended_count = attended_count_result.scalar() or 0
    
    return templates.TemplateResponse("form_responses.html", {
        "request": request,
        "admin_user": admin_user,
        "active_page": "forms",
        "form": form,
        "responses": responses,
        "response_count": response_count,
        "attended_count": attended_count
    })


@router.get("/forms/{form_id}/responses", response_class=HTMLResponse)
async def view_form_responses(
    form_id: int,
    request: Request,
    admin_user: dict = Depends(get_current_admin_from_cookie),
    db: AsyncSession = Depends(get_db)
):
    """Redirect to form responses page"""
    if not admin_user:
        return RedirectResponse(url="/admin/login", status_code=status.HTTP_303_SEE_OTHER)
    
    return RedirectResponse(url=f"/admin/forms/{form_id}", status_code=status.HTTP_303_SEE_OTHER)

@router.get("/forms/{form_id}/builder", response_class=HTMLResponse)
async def form_builder_page(
    form_id: int,
    request: Request,
    admin_user: dict = Depends(get_current_admin_from_cookie),
    db: AsyncSession = Depends(get_db)
):
    """Form builder page for managing form fields"""
    if not admin_user:
        return RedirectResponse(url="/admin/login", status_code=status.HTTP_303_SEE_OTHER)
    
    form = await form_crud.get_form_by_id(db, form_id)
    if not form:
        raise HTTPException(status_code=404, detail="Form not found")
    
    return templates.TemplateResponse("form_builder.html", {
        "request": request,
        "admin_user": admin_user,
        "active_page": "forms",
        "form": form
    })

@router.post("/forms/{form_id}/toggle-status")
async def toggle_form_status(
    form_id: int,
    admin_user: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """Toggle form active/inactive status"""
    form = await form_crud.get_form_by_id(db, form_id)
    if not form:
        raise HTTPException(status_code=404, detail="Form not found")
    
    form.is_active = not form.is_active
    await db.commit()
    
    return {"message": f"Form {'activated' if form.is_active else 'deactivated'} successfully"}


# ==================== LOGS VIEWER ====================

def formatLogs(logs: str) -> str:
    """Format logs with HTML color coding"""
    import html
    lines = logs.split('\n')
    formatted = []
    
    for line in lines:
        escaped = html.escape(line)
        css_class = ""
        
        # Main log line types
        if "ERROR" in line or "❌" in line:
            css_class = "error"
        elif "WARNING" in line or "⚠️" in line:
            css_class = "warning"
        elif "➡️" in line:
            css_class = "request"
        elif "⬅️" in line:
            css_class = "response"
        elif "INFO" in line:
            css_class = "info"
        # Traceback lines (indented or special chars)
        elif (line.startswith('  ') or 
              line.startswith('|') or 
              line.startswith('+') or
              'Traceback' in line or
              'File "' in line or
              line.strip().startswith('|') or
              line.strip().startswith('+')):
            css_class = "traceback"
        
        formatted.append(f'<span class="log-line {css_class}">{escaped}</span>')
    
    return '\n'.join(formatted)


@router.get("/logs", response_class=HTMLResponse)
async def view_logs(
    request: Request,
    lines: int = 200,
    level: str = "all"
):
    """View application logs in browser - protected by admin auth"""
    admin_user = await get_current_admin_from_cookie(request)
    if not admin_user:
        return RedirectResponse(url="/admin/login", status_code=status.HTTP_303_SEE_OTHER)
    
    log_file = "logs/app.log"
    logs_content = ""
    
    try:
        import os as os_module
        if os_module.path.exists(log_file):
            with open(log_file, 'r', encoding='utf-8') as f:
                all_lines = f.readlines()
                
                # Filter by level if specified
                if level != "all":
                    level_map = {
                        "error": ["ERROR", "❌"],
                        "warning": ["WARNING", "⚠️"],
                        "info": ["INFO", "➡️", "⬅️", "🚀", "🛑", "📍"]
                    }
                    filters = level_map.get(level, [])
                    if filters:
                        all_lines = [l for l in all_lines if any(f in l for f in filters)]
                
                # Get last N lines
                logs_content = "".join(all_lines[-lines:])
        else:
            logs_content = "Log file not found. Logs will appear after some API requests."
    except Exception as e:
        logs_content = f"Error reading logs: {str(e)}"
    
    return templates.TemplateResponse("logs.html", {
        "request": request,
        "admin_user": admin_user,
        "active_page": "logs",
        "logs_html": formatLogs(logs_content),
        "lines": lines,
        "level": level,
        "timestamp": datetime.now().strftime("%H:%M:%S")
    })


@router.get("/logs/api")
async def get_logs_api(
    request: Request,
    lines: int = 200,
    level: str = "all"
):
    """API endpoint for fetching logs (used by auto-refresh)"""
    admin_user = await get_current_admin_from_cookie(request)
    if not admin_user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    log_file = "logs/app.log"
    logs_content = ""
    
    try:
        import os as os_module
        if os_module.path.exists(log_file):
            with open(log_file, 'r', encoding='utf-8') as f:
                all_lines = f.readlines()
                
                if level != "all":
                    level_map = {
                        "error": ["ERROR", "❌"],
                        "warning": ["WARNING", "⚠️"],
                        "info": ["INFO", "➡️", "⬅️", "🚀", "🛑", "📍"]
                    }
                    filters = level_map.get(level, [])
                    if filters:
                        all_lines = [l for l in all_lines if any(f in l for f in filters)]
                
                logs_content = "".join(all_lines[-lines:])
        else:
            logs_content = "Log file not found."
    except Exception as e:
        logs_content = f"Error reading logs: {str(e)}"
    
    return {
        "logs": formatLogs(logs_content),
        "timestamp": datetime.now().strftime("%H:%M:%S")
    }


@router.get("/logs/error-detail")
async def get_error_detail(
    request: Request,
    timestamp: str
):
    """Get full error traceback for a specific timestamp"""
    admin_user = await get_current_admin_from_cookie(request)
    if not admin_user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    log_file = "logs/app.log"
    
    try:
        import os as os_module
        if os_module.path.exists(log_file):
            with open(log_file, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Find the error entry matching this timestamp
            lines = content.split('\n')
            traceback_lines = []
            found_error = False
            collecting = False
            
            for i, line in enumerate(lines):
                # Look for the error line with matching timestamp
                if timestamp in line and ('ERROR' in line or 'WARNING' in line):
                    found_error = True
                    traceback_lines.append(line)
                    collecting = True
                    continue
                
                # Collect traceback lines (they start with spaces or special chars)
                if collecting:
                    # Traceback lines typically start with spaces, |, +, or contain "File" or "Traceback"
                    if (line.startswith('  ') or 
                        line.startswith('|') or 
                        line.startswith('+') or
                        line.startswith('    ') or
                        'Traceback' in line or
                        'File "' in line or
                        line.strip().startswith('|') or
                        line.strip().startswith('+')):
                        traceback_lines.append(line)
                    # Stop if we hit a new log entry (starts with date pattern)
                    elif line and len(line) > 10 and line[0:4].isdigit() and '-' in line[:11]:
                        break
                    # Empty lines within traceback are ok
                    elif not line.strip():
                        traceback_lines.append(line)
            
            if traceback_lines:
                return {"traceback": '\n'.join(traceback_lines)}
            else:
                return {"traceback": f"No detailed traceback found for timestamp: {timestamp}"}
        else:
            return {"traceback": "Log file not found"}
    except Exception as e:
        return {"traceback": f"Error reading logs: {str(e)}"}