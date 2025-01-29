# models/__init__.py

from sqlalchemy.ext.declarative import declarative_base
Base = declarative_base()

# Импортируйте все модели здесь
from .user import User
from .task import Task
from .status import Status
from .executor_response import ExecutorResponse
# Добавьте другие модели при необходимости