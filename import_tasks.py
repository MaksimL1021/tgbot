# import_tasks.py
from idlelib.iomenu import encoding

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

script_dir = os.path.dirname(os.path.abspath(__file__))
logs_dir = os.path.join(script_dir, 'logs')
os.makedirs(logs_dir, exist_ok=True)

# Настройка логирования
logging.basicConfig(
    filename=os.path.join(logs_dir, 'import_tasks.log'),
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s',
    encoding='utf-8'
)
logger = logging.getLogger(__name__)

Session = sessionmaker(bind=engine)
FILE_PATH = 'C:/Users/a.dashkevich.AK/Desktop/task.xlsx'
sheet_name = 'исходные задачи'

processed_numbers = set()


def is_row_complete(row, required_fields):
    return all(pd.notna(row[field]) for field in required_fields)


def initialize_processed_numbers(session):
    try:
        existing_tasks = session.query(Task.number).all()
        processed_numbers.update([task.number for task in existing_tasks])
        logger.info(f"Инициализировано {len(existing_tasks)} уже обработанных задач из базы данных.")
    except Exception as e:
        logger.error(f"Ошибка при инициализации обработанных задач из базы данных: {e}")
        sys.exit(1)


def import_tasks_from_excel(session, df):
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

    missing_columns = [col for col in column_mapping.keys() if col not in df.columns]
    if missing_columns:
        logger.error(f"Отсутствуют необходимые столбцы в Excel-файле: {missing_columns}")
        return 0

    df.rename(columns=column_mapping, inplace=True)
    logger.debug(f"Столбцы после переименования: {df.columns.tolist()}")

    logger.debug(f"Пример данных:\n{df.head()}")

    df.dropna(how='all', inplace=True)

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

    new_tasks_count = 0
    updated_tasks_count = 0

    for index, row in df.iterrows():
        excel_row_number = index + 2

        if not is_row_complete(row, required_fields):
            logger.warning(f"Строка {excel_row_number} не полностью заполнена. Она будет пропущена.")
            continue

        number = row['number']

        executor_full_name = row['executor_full_name']
        user = session.query(User).filter_by(full_name=executor_full_name).first()
        if not user:
            logger.warning(
                f"Пользователь с full_name '{executor_full_name}' не найден. Строка {excel_row_number} пропущена.")
            continue

        task_telegram_username = row['telegram_username']
        if isinstance(task_telegram_username, str) and not task_telegram_username.startswith('@'):
            task_telegram_username = f"@{task_telegram_username}"

        existing_task = session.query(Task).filter_by(number=number).first()
        if existing_task:

            if existing_task.task != row['task']:
                existing_task.task = row['task']
                updated_tasks_count += 1
                logger.info(
                    f"Задача с номером '{number}' обновлена. Строка {excel_row_number}. Новое задание: {row['task']}.")
            else:
                logger.info(
                    f"Задача с номером '{number}' уже существует в базе данных. Строка {excel_row_number} пропущена (без изменений).")
            processed_numbers.add(number)
            continue

        status_name = row['status'].strip()
        status = session.query(Status).filter_by(name=status_name).first()
        if not status:
            logger.warning(f"Некорректный статус '{status_name}' в строке {excel_row_number}. Задача пропущена.")
            continue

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
            logger.info(
                f"Задача с номером '{number}' успешно добавлена. Строка {excel_row_number}. Статус: {status.name}.")
        except Exception as e:
            logger.error(f"Ошибка при добавлении задачи из строки {excel_row_number}: {e}")

    try:
        session.commit()
        if new_tasks_count > 0:
            logger.info(f"Новые задачи успешно импортированы: {new_tasks_count} шт.")
        else:
            logger.info("Новых задач для импорта не найдено.")
        if updated_tasks_count > 0:
            logger.info(f"Обновлено задач: {updated_tasks_count} шт.")
        return new_tasks_count + updated_tasks_count
    except IntegrityError as e:
        session.rollback()
        logger.error(f"Ошибка целостности при импорте задач: {e}")
        return 0
    except Exception as e:
        session.rollback()
        logger.error(f"Неизвестная ошибка при импорте задач: {e}")
        return 0


def monitor_excel_file(file_path, interval=60):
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

                new_tasks = import_tasks_from_excel(session, df)

                if new_tasks == 0:
                    logger.info("Новых задач не обнаружено. Ждём 60 секунд.")
                else:
                    logger.info(f"Импортировано или обновлено {new_tasks} задач.")
            else:
                logger.error(f"Файл '{file_path}' не найден.")
        except Exception as e:
            logger.error(f"Ошибка при мониторинге и импорте задач: {e}")
        finally:
            pass

        time.sleep(interval)


if __name__ == "__main__":
    try:
        monitor_excel_file(FILE_PATH, interval=60)
    except KeyboardInterrupt:
        logger.info("Мониторинг файла остановлен пользователем.")
    except Exception as e:
        logger.error(f"Неожиданная ошибка: {e}")