from sqlalchemy import Column, BigInteger, String
from sqlalchemy.orm import relationship
from . import Base

class User(Base):
    __tablename__ = 'users'
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    telegram_id = Column(BigInteger, unique=True, nullable=False)
    username = Column(String, unique=True, nullable=True)  # Telegram username
    full_name = Column(String, unique=True, nullable=False)
    
    tasks = relationship("Task", back_populates="user")