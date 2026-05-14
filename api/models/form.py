from sqlalchemy import Column, Integer, String, Boolean, ForeignKey, JSON, Text, DateTime
from sqlalchemy.orm import relationship
from api.database import Base
from datetime import datetime


class UserProfile(Base):
    __tablename__ = "user_profile"

    id = Column(Integer, primary_key=True, index=True)
    student_name = Column(String(100), nullable=False)
    register_number = Column(String(20), nullable=False, unique=True)
    department = Column(String(50), nullable=False)
    year = Column(Integer, nullable=False)
    section = Column(String(5), nullable=False)
    email = Column(String(100), nullable=False, unique=True)
    phone_number = Column(String(15), nullable=False)


class Form(Base):
    __tablename__ = "form"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(Integer, nullable=True)  # Legacy field - kept for data compatibility
    form_title = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    created_by = Column(String(150), ForeignKey("op_users.email_id"), nullable=False)
    modified_by = Column(String(150), ForeignKey("op_users.email_id"), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)  # Form active/inactive status
    
    # Event details (optional)
    event_date = Column(DateTime, nullable=True)  # Date and time of the event
    event_venue = Column(String(200), nullable=True)  # Venue of the event
    
    # Registration settings
    max_capacity = Column(Integer, nullable=True)  # Maximum number of registrations allowed
    send_qr = Column(Boolean, default=False, nullable=False)  # Whether to send QR code on registration
    close_at = Column(DateTime, nullable=True)  # Automatic form closure deadline (IST timezone)
    
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    fields = relationship("FormField", back_populates="form", cascade="all, delete-orphan")
    responses = relationship("FormResponse", back_populates="form")
    creator = relationship("OpUser", foreign_keys=[created_by], backref="forms_created")
    modifier = relationship("OpUser", foreign_keys=[modified_by], backref="forms_modified")


class FormField(Base):
    __tablename__ = "form_field"

    id = Column(Integer, primary_key=True, index=True)
    form_id = Column(Integer, ForeignKey("form.id", ondelete="CASCADE"))
    field_label = Column(String(100), nullable=False)
    field_type = Column(String(30), nullable=False)  # text, number, dropdown, email, phone, textarea, etc.
    is_required = Column(Boolean, default=False)
    options = Column(JSON, nullable=True)  # For dropdown/radio fields
    is_default = Column(Boolean, default=False)  # For fields auto-filled from user profile

    form = relationship("Form", back_populates="fields")


class FormResponse(Base):
    __tablename__ = "form_response"

    id = Column(Integer, primary_key=True, index=True)
    form_id = Column(Integer, ForeignKey("form.id", ondelete="CASCADE"))
    user_reg_no = Column(String(20), nullable=True)  # From logged-in user (nullable for external users)
    user_email = Column(String(100), nullable=False)  # From logged-in user
    user_name = Column(String(100), nullable=True)  # From logged-in user
    responses = Column(JSON, nullable=False)  # e.g. {"Skill": "Python", "Experience": "3 years"}
    submitted_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # QR code tracking
    qr_sent = Column(Boolean, default=False, nullable=False)  # Whether QR was sent
    encrypted_id = Column(String(500), nullable=True)  # Encrypted registration ID for QR
    attended = Column(Boolean, default=False, nullable=False)  # Whether user attended the event

    form = relationship("Form", back_populates="responses")