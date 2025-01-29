from sqlalchemy import Column, BigInteger, String, Date, ForeignKey, Integer
from sqlalchemy.orm import relationship
from . import Base
from .status import Status

class Task(Base):
    __tablename__ = 'tasks'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    date = Column(Date, nullable=True)
    number = Column(Integer, unique=True, nullable=False)
    task = Column(String, nullable=False)
    executor = Column(BigInteger, ForeignKey('users.id'), nullable=False)  # Changed to BigInteger
    initiator = Column(String, nullable=False)
    completion_date = Column(Date, nullable=True)
    status_id = Column(Integer, ForeignKey('statuses.id'), nullable=False)
    
    telegram_username = Column(String, nullable=True)
    
    user = relationship("User", back_populates="tasks")
    status = relationship("Status", back_populates="tasks")
    executor_responses = relationship("ExecutorResponse", back_populates="task")