from sqlalchemy import Column, String, TIMESTAMP, text
from ..database import Base

class OpUser(Base):
    __tablename__ = "op_users"

    email_id = Column(String(150), primary_key=True, nullable=False)
    profile_picture = Column(String(2000), nullable=True)
    name = Column(String(150), nullable=True)
    createdat = Column(TIMESTAMP, server_default=text('CURRENT_TIMESTAMP'))
    modifiedat = Column(TIMESTAMP, server_default=text('CURRENT_TIMESTAMP'), onupdate=text('CURRENT_TIMESTAMP'))