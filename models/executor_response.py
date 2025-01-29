import datetime
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import relationship
from . import Base

class ExecutorResponse(Base):
    __tablename__ = 'executor_responses'
    
    id = Column(Integer, primary_key=True)
    task_id = Column(Integer, ForeignKey('tasks.id'), nullable=False)
    full_name = Column(String, nullable=False)
    comment = Column(String, nullable=True)
    date_created = Column(DateTime, default=datetime.datetime.utcnow)
    
    task = relationship("Task", back_populates="executor_responses")