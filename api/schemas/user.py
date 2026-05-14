from pydantic import BaseModel, EmailStr
from typing import Optional
from datetime import datetime

class UserBase(BaseModel):
    name: Optional[str] = None
    year: Optional[str] = None
    deptname: Optional[str] = None
    section: Optional[str] = None
    email_id: EmailStr
    mobile_no: Optional[str] = None
    profile_picture: Optional[str] = None

class UserCreate(UserBase):
    pass

class MobileUpdate(BaseModel):
    mobile_no: Optional[str] = None

class UserUpdateFull(BaseModel):
    name: Optional[str] = None
    reg_no: Optional[int] = None
    year: Optional[str] = None
    deptname: Optional[str] = None
    section: Optional[str] = None
    mobile_no: Optional[str] = None

class UserResponse(UserBase):
    reg_no: Optional[int] = None
    profile_picture: Optional[str] = None
    createdat: datetime
    modifiedat: Optional[datetime] = None
    createdby: str
    modifiedby: str

    class Config:
        from_attributes = True

class UserLogin(BaseModel):
    email_id: EmailStr

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class UserStatsResponse(BaseModel):
    reg_no: Optional[int] = None
    name: Optional[str] = None
    email_id: str
    events_registered_count: int
