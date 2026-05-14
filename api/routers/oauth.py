from fastapi import APIRouter, Depends, HTTPException, status, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from google.oauth2 import id_token
from google.auth.transport import requests
from jose import JWTError, jwt
from datetime import datetime, timedelta
from typing import Optional
import httpx
import random
from starlette.responses import RedirectResponse
from api.database import get_db
from api.models.user import User
from api.models.op_user import OpUser
from api.schemas.user import UserResponse, TokenResponse
from api.crud.user import get_current_user
import os

router = APIRouter(prefix="/auth", tags=["auth"])
BACKEND_URL = os.getenv("BACKEND_URL")
# Configuration
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID")
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET")
GOOGLE_REDIRECT_URI = f"{BACKEND_URL}/auth/callback"

# JWT Configuration
SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM")
ACCESS_TOKEN_EXPIRE_MINUTES = 480

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

@router.get("/login")
async def login():
    return {
        "url": f"https://accounts.google.com/o/oauth2/v2/auth?"
        f"response_type=code&"
        f"client_id={GOOGLE_CLIENT_ID}&"
        f"redirect_uri={GOOGLE_REDIRECT_URI}&"
        f"scope=openid%20email%20profile"
    }


@router.post("/token")
async def get_token(request: dict, db: AsyncSession = Depends(get_db)):
    """Exchange Google auth code for access token"""
    code = request.get("code")
    
    if not code:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Authorization code is required"
        )
    
    try:
        # Exchange authorization code for tokens
        async with httpx.AsyncClient() as client:
            token_response = await client.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "client_id": GOOGLE_CLIENT_ID,
                    "client_secret": GOOGLE_CLIENT_SECRET,
                    "code": code,
                    "redirect_uri": GOOGLE_REDIRECT_URI,
                    "grant_type": "authorization_code",
                }
            )
            token_data = token_response.json()

        if "error" in token_data:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"OAuth error: {token_data.get('error_description', token_data['error'])}"
            )

        # Get user info from Google
        google_user_info = await get_google_user_info(token_data["access_token"])
        google_email = google_user_info["email"]
        google_profile_picture = google_user_info.get("picture", "")

        # Check if user exists in users table
        result = await db.execute(select(User).where(User.email_id == google_email))
        user = result.scalar_one_or_none()

        if not user:
            # Create new user directly from Google data - only email and name
            new_user = User(
                email_id=google_email,
                name=google_user_info.get("name", ""),
                profile_picture=google_profile_picture,
            )
            db.add(new_user)
            await db.commit()
            await db.refresh(new_user)
            user = new_user
        else:
            # Update profile picture
            user.profile_picture = google_profile_picture
            await db.commit()
            await db.refresh(user)
        
        # ✅ Create and return access token directly
        access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            data={"sub": user.email_id}, expires_delta=access_token_expires
        )

        return {
            "access_token": access_token,
            "token_type": "bearer",
            "expires_in": ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            "user": {
                "email": user.email_id,
                "name": user.name,
                "profile_picture": user.profile_picture,
                "reg_no": user.reg_no
            }
        }

    except HTTPException:
        raise
    except Exception as e:
        print(f"OAuth token exchange error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication failed"
        )

@router.get("/callback")
async def callback(code: str, request: Request, state: Optional[str] = None, db: AsyncSession = Depends(get_db)):
    """Handle OAuth callback for both regular auth and forms-admin auth"""
    FRONTEND_URL = os.getenv("FRONTEND_URL")
    CL_ADMIN_URL = os.getenv("CL_ADMIN_URL")
    
    # Check if this is a forms-admin login
    if state == "forms-admin":
        # Handle forms-admin authentication
        try:
            # Exchange authorization code for tokens
            async with httpx.AsyncClient() as client:
                token_response = await client.post(
                    "https://oauth2.googleapis.com/token",
                    data={
                        "client_id": GOOGLE_CLIENT_ID,
                        "client_secret": GOOGLE_CLIENT_SECRET,
                        "code": code,
                        "redirect_uri": GOOGLE_REDIRECT_URI,
                        "grant_type": "authorization_code",
                    }
                )
                token_data = token_response.json()

            if "error" in token_data:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"OAuth error: {token_data.get('error_description', token_data['error'])}"
                )

            # Get user info from Google
            google_user_info = await get_google_user_info(token_data["access_token"])
            email = google_user_info.get("email")
            name = google_user_info.get("name")
            picture = google_user_info.get("picture")

            # Check if user exists in op_users table
            result = await db.execute(select(OpUser).where(OpUser.email_id == email))
            op_user = result.scalar_one_or_none()
            
            if not op_user:
                # User not found in op_users table - deny access
                print(f"User {email} not authorized for forms-admin")
                return RedirectResponse(url=f"{CL_ADMIN_URL}/login?error=unauthorized")
            
            # User exists in op_users - check if name or profile_picture need updating
            updated = False
            if not op_user.name and name:
                op_user.name = name
                updated = True
            if not op_user.profile_picture and picture:
                op_user.profile_picture = picture
                updated = True
            
            if updated:
                op_user.modifiedat = datetime.utcnow()
                await db.commit()
                await db.refresh(op_user)

            # Create forms-admin JWT token using forms-admin settings
            from api.routers.forms_admin import create_forms_admin_access_token, FORMS_ADMIN_ACCESS_TOKEN_EXPIRE_MINUTES
            access_token_expires = timedelta(minutes=FORMS_ADMIN_ACCESS_TOKEN_EXPIRE_MINUTES)
            jwt_token = create_forms_admin_access_token(
                data={"sub": email}, expires_delta=access_token_expires
            )

            # Redirect to CL_ADMIN_URL (forms-admin frontend) with token
            redirect_url = f"{CL_ADMIN_URL}/login?token={jwt_token}"
            return RedirectResponse(url=redirect_url)
            
        except Exception as e:
            print(f"Forms-admin OAuth error: {e}")
            # Redirect to forms admin page with error
            return RedirectResponse(url=f"{CL_ADMIN_URL}/login?error=auth_failed")
    
    else:
        # Regular auth callback - redirect to frontend with code
        callback_url = f"{FRONTEND_URL}/auth/callback?code={code}"
        return RedirectResponse(url=callback_url)

async def get_google_user_info(access_token: str):
    async with httpx.AsyncClient() as client:
        response = await client.get(
            "https://www.googleapis.com/oauth2/v3/userinfo",
            headers={"Authorization": f"Bearer {access_token}"}
        )
        if response.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to get user info from Google"
            )
        return response.json()

@router.get("/profile", response_model=UserResponse)
async def get_profile(current_user: User = Depends(get_current_user)):
    """Get profile information for the current user"""
    return current_user