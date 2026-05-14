from sqlalchemy import Column, String, Integer, TIMESTAMP, text, BigInteger
from ..database import Base

class User(Base):
    __tablename__ = "users"

    email_id = Column(String(150), primary_key=True, nullable=False)
    reg_no = Column(BigInteger, nullable=True, unique=True)  # Unique constraint needed for foreign keys
    name = Column(String(150), nullable=True)
    year = Column(String, nullable=True)
    deptname = Column(String, nullable=True)
    section = Column(String(150), nullable=True)
    mobile_no = Column(String(10), unique=True, nullable=True)
    profile_picture = Column(String(2000), nullable=True)
    createdat = Column(TIMESTAMP, server_default=text('CURRENT_TIMESTAMP'))
    modifiedat = Column(TIMESTAMP, server_default=text('CURRENT_TIMESTAMP'), onupdate=text('CURRENT_TIMESTAMP'))
    createdby = Column(String, server_default='ADMIN')
    modifiedby = Column(String, server_default='ADMIN')