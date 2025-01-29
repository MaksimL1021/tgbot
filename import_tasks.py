# import_tasks.py

import pandas as pd
import time
import logging
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import IntegrityError
from models import Task, User
from models.status import Status
from database import engine
import os
import sys

# Настройка логирования
logging.basicConfig(
    filename='import_tasks.log',
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Настройка сессии
Session = sessionmaker(bind=engine)

# Путь к Excel-файлу
FILE_PATH = '/Users/maks/Desktop/backup/task.xlsx'

# Состояние ранее обработанных задач
processed_numbers = set()

def is_row_complete(row, required_fields):
    """Проверяет, что все обязательные поля заполнены."""
    return all(pd.notna(row[field]) for field in required_fields)

def initialize_processed_numbers(session):
    """Инициализирует множество уже обработанных номеров задач из базы данных."""
    try:
        existing_tasks = session.query(Task.number).all()
        processed_numbers.update([task.number for task in existing_tasks])
        logger.info(f"Инициализировано {len(existing_tasks)} уже обработанных задач из базы данных.")
    except Exception as e:
        logger.error(f"Ошибка при инициализации обработанных задач из базы данных: {e}")
        sys.exit(1)

def import_tasks_from_excel(session, df):
    """Импортирует задачи из DataFrame в базу данных. Возвращает количество новых задач."""
    # Сопоставление названий столбцов Excel с полями модели Task
    column_mapping = {
        'Дата': 'date',
        '№': 'number',
        'Задание': 'task',
        'Исполнитель': 'executor_full_name',
        'Инициатор': 'initiator',
        'Дата завершения задачи': 'completion_date',
        'Статус задач': 'status',
        'Телеграмм': 'telegram_username'
    }

    # Переименование столбцов
    missing_columns = [col for col in column_mapping.keys() if col not in df.columns]
    if missing_columns:
        logger.error(f"Отсутствуют необходимые столбцы в Excel-файле: {missing_columns}")
        return 0  # Нет новых задач

    df.rename(columns=column_mapping, inplace=True)
    logger.debug(f"Столбцы после переименования: {df.columns.tolist()}")

    # Просмотр первых нескольких строк для отладки
    logger.debug(f"Пример данных:\n{df.head()}")

    # Удаление строк, где все элементы NaN
    df.dropna(how='all', inplace=True)

    # Определение обязательных полей
    required_fields = [
        'date',
        'number',
        'task',
        'executor_full_name',
        'initiator',
        'completion_date',
        'status',
        'telegram_username'
    ]

    new_tasks_count = 0  # Счётчик новых задач

    for index, row in df.iterrows():
        excel_row_number = index + 2  # Учитывая заголовок

        # Проверка заполненности обязательных полей
        if not is_row_complete(row, required_fields):
            logger.warning(f"Строка {excel_row_number} не полностью заполнена. Она будет пропущена.")
            continue

        number = row['number']

        # Проверка, обработана ли уже эта задача
        if number in processed_numbers:
            logger.info(f"Задача с номером '{number}' уже обработана. Строка {excel_row_number} пропущена.")
            continue

        # Получаем пользователя по полю 'executor_full_name' (full_name в таблице users)
        executor_full_name = row['executor_full_name']
        user = session.query(User).filter_by(full_name=executor_full_name).first()
        if not user:
            logger.warning(f"Пользователь с full_name '{executor_full_name}' не найден. Строка {excel_row_number} пропущена.")
            continue

        # Обработка telegram_username задачи
        task_telegram_username = row['telegram_username']
        if isinstance(task_telegram_username, str) and not task_telegram_username.startswith('@'):
            task_telegram_username = f"@{task_telegram_username}"

        # Проверка уникальности номера задачи
        existing_task = session.query(Task).filter_by(number=number).first()
        if existing_task:
            logger.info(f"Задача с номером '{number}' уже существует в базе данных. Строка {excel_row_number} пропущена.")
            processed_numbers.add(number)
            continue

        # Получение статуса
        status_name = row['status'].strip()
        status = session.query(Status).filter_by(name=status_name).first()
        if not status:
            logger.warning(f"Некорректный статус '{status_name}' в строке {excel_row_number}. Задача пропущена.")
            continue

        # Создание объекта Task
        try:
            task = Task(
                date=row['date'],
                number=number,
                task=row['task'],
                executor=user.id,
                initiator=row['initiator'],
                completion_date=row['completion_date'],
                status_id=status.id,
                telegram_username=task_telegram_username
            )
            session.add(task)
            processed_numbers.add(number)
            new_tasks_count += 1
            logger.info(f"Задача с номером '{number}' успешно добавлена. Строка {excel_row_number}. Статус: {status.name}.")
        except Exception as e:
            logger.error(f"Ошибка при добавлении задачи из строки {excel_row_number}: {e}")

    try:
        session.commit()
        if new_tasks_count > 0:
            logger.info(f"Новые задачи успешно импортированы: {new_tasks_count} шт.")
        else:
            logger.info("Новых задач для импорта не найдено.")
        return new_tasks_count
    except IntegrityError as e:
        session.rollback()
        logger.error(f"Ошибка целостности при импорте задач: {e}")
        return 0
    except Exception as e:
        session.rollback()
        logger.error(f"Неизвестная ошибка при импорте задач: {e}")
        return 0

def monitor_excel_file(file_path, interval=60):
    """Функция для постоянного мониторинга Excel-файла и импорта новых задач."""
    session = Session()
    try:
        initialize_processed_numbers(session)
    except Exception as e:
        logger.error(f"Ошибка при инициализации обработанных задач: {e}")
        session.close()
        sys.exit(1)

    while True:
        try:
            if os.path.exists(file_path):
                logger.info("Чтение Excel-файла для импорта задач.")
                df = pd.read_excel(file_path, sheet_name='исходные задачи')
                df.columns = df.columns.str.strip()
                logger.debug(f"Текущие столбцы в файле: {df.columns.tolist()}")

                # Вызов функции импорта и получение количества новых задач
                new_tasks = import_tasks_from_excel(session, df)

                if new_tasks == 0:
                    logger.info("Новых задач не обнаружено. Ждём 60 секунд.")
                else:
                    logger.info(f"Импортировано {new_tasks} новых задач.")
            else:
                logger.error(f"Файл '{file_path}' не найден.")
        except Exception as e:
            logger.error(f"Ошибка при мониторинге и импорте задач: {e}")
        finally:
            pass  # Не закрываем сессию здесь

        # Ожидание перед следующей проверкой
        time.sleep(interval)

if __name__ == "__main__":
    try:
        monitor_excel_file(FILE_PATH, interval=60)
    except KeyboardInterrupt:
        logger.info("Мониторинг файла остановлен пользователем.")
    except Exception as e:
        logger.error(f"Неожиданная ошибка: {e}")