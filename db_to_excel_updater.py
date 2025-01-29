import os
import time
import logging
import psycopg2
import pandas as pd
import xlwings as xw
from urllib.parse import urlparse
from dotenv import load_dotenv
from datetime import datetime


script_dir = os.path.dirname(os.path.abspath(__file__))
logs_dir = os.path.join(script_dir, 'logs')
os.makedirs(logs_dir, exist_ok=True)

# Настройка логирования
logging.basicConfig(
    filename=os.path.join(logs_dir, 'db_to_excel_updater.log'),
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

load_dotenv()

DATABASE_URL = os.environ.get('DATABASE_URL')
if not DATABASE_URL:
    logger.error("DATABASE_URL не установлена.")
    exit()

url = urlparse(DATABASE_URL)
db_params = {
    "host": url.hostname,
    "port": url.port,
    "database": url.path[1:],  
    "user": url.username,
    "password": url.password
}

# Параметры Excel
excel_file = '/Users/maks/Desktop/backup/task.xlsx'
sheet_name = 'мониторинг'


query = """
SELECT
    t.date AS "Дата",
    t.number AS "№",
    t.task AS "Задание",
    u.full_name AS "Исполнитель",
    t.initiator AS "Инициатор",
    t.completion_date AS "Дата завершения задачи",
    s.name AS "Статус задач",
    t.telegram_username AS "Телеграмм",
    er.comment AS "Комментарий"
FROM tasks t
LEFT JOIN users u ON t.executor = u.id
LEFT JOIN statuses s ON t.status_id = s.id
LEFT JOIN executor_responses er ON t.id = er.task_id
"""

def get_existing_task_numbers(ws) -> set:
    try:
        existing_numbers = set()
        last_row = ws.used_range.last_cell.row
        if (last_row < 2):
            return existing_numbers  

        
        column_b = ws.range(f'B2:B{last_row}').value
        column_b = column_b if isinstance(column_b, list) else [column_b]

        for cell in column_b:
            if cell is not None:
                try:
                    existing_numbers.add(int(cell))
                except ValueError:
                    logger.warning(f"Некорректный номер задачи: {cell}")

        logger.debug(f"Найдены существующие номера задач: {existing_numbers}")
        return existing_numbers
    except Exception as e:
        logger.error(f"Ошибка при чтении существующих номеров задач из Excel: {e}")
        return set()

def find_first_empty_row(ws, col=2, start_row=2):
    """
    Находит первую пустую строку в указанном столбце.
    """
    for row in range(start_row, ws.max_row + 2):
        cell_value = ws.cell(row=row, column=col).value
        if cell_value is None or str(cell_value).strip() == "":
            return row
    return ws.max_row + 1

def initialize_excel(file_path: str, sheet_name: str, df_new: pd.DataFrame):
    try:
        if not os.path.exists(file_path):
            logger.error(f"Файл {file_path} не найден. Завершаем работу.")
            exit()
        app = xw.App(visible=False)
        wb = app.books.open(file_path)
        if sheet_name not in [sh.name for sh in wb.sheets]:
            logger.error(f"Лист '{sheet_name}'  найден в книге. Завершаем работу.")
            exit()

        ws = wb.sheets[sheet_name]
        used_range = ws.used_range

        # Ниже проверка, нужна ли запись заголовков (если A1 пустая)
        if used_range.rows.count == 1 and ws.range('A1').value is None:
            ws.range('A1').value = list(df_new.columns)
            logger.debug(f"Записаны заголовки: {list(df_new.columns)}")

        logger.info("Excel инициализирован успешно (без создания нового файла и листа).")
        return app, wb, ws
    except Exception as e:
        logger.error(f"Ошибка инициализации Excel: {e}")
        exit()

def append_new_tasks(ws, df_new: pd.DataFrame):
    try:
        
        first_empty_row = ws.range('A' + str(ws.cells.last_cell.row)).end('up').row + 1
        logger.debug(f"Первая пустая строка для записи: {first_empty_row}")

        
        data_to_add = []
        for index, row in df_new.iterrows():
            telegram_username = str(row['Телеграмм']).lstrip('@').strip() if pd.notnull(row['Телеграмм']) else ""
            task_number = int(row['№']) if not pd.isnull(row['№']) else None
            date_created = row['Дата'].strftime('%d.%m.%Y') if pd.notnull(row['Дата']) else ""
            completion_date = row['Дата завершения задачи'].strftime('%d.%м.%Y') if pd.notnull(row['Дата завершения задачи']) else ""
            row_values = [
                date_created,
                task_number,
                row['Задание'],
                row['Исполнитель'],
                row['Инициатор'],
                completion_date,
                row['Статус задач'],
                row['Комментарий'],
                telegram_username
            ]
            data_to_add.append(row_values)
            logger.debug(f"Добавлена задача: {row_values}")
        
        ws.range(f'A{first_empty_row}').value = data_to_add
        logger.info(f"Добавлено {len(df_new)} новых задач.")
    except Exception as e:
        logger.error(f"Ошибка при добавлении задач в Excel с использованием xlwings: {e}")

def update_task_status_in_excel(ws, df_db: pd.DataFrame):
    """
    Обновляет столбец 'Статус задач' в Excel только для уже существующих задач.
    """
    try:
        existing_numbers = get_existing_task_numbers(ws)
        
        column_b = ws.range('B2:B' + str(ws.range('B' + str(ws.cells.last_cell.row)).end('up').row)).value
        if not isinstance(column_b, list):
            column_b = [column_b]
        
        for _, row in df_db.iterrows():
            task_number = row['№']
            if pd.notnull(task_number) and int(task_number) in existing_numbers:
                try:
                    row_index = column_b.index(int(task_number)) + 2  
                    ws.range(f'G{row_index}').value = row['Статус задач']
                    logger.debug(f"Обновлен статус задачи №{task_number}.")
                except ValueError:
                    logger.warning(f"Задача №{task_number} не найдена в Excel.")
        logger.info("Обновление статусов завершено.")
    except Exception as e:
        logger.error(f"Ошибка при обновлении статусов задач: {e}")

def load_data_to_excel(app, wb, ws):
    """
    Загружает данные из БД и добавляет/обновляет их в существующем файле Excel.
    """
    try:
        with psycopg2.connect(**db_params) as conn:
            df = pd.read_sql(query, conn)
            logger.debug(f"Прочитано {len(df)} записей из БД.")
    except Exception as e:
        logger.error(f"Ошибка чтения из БД: {e}")
        return

    if df.empty:
        logger.info("Нет данных для записи в Excel.")
        return

    existing_numbers = get_existing_task_numbers(ws)

    df['№'] = pd.to_numeric(df['№'], errors='coerce').astype('Int64')

    
    df_new = df[~df['№'].isin(existing_numbers)]
    if not df_new.empty:
        df_new = df_new.sort_values(by='№')  
        append_new_tasks(ws, df_new)
    else:
        logger.info("Нет новых задач для добавления.")

    
    update_task_status_in_excel(ws, df)

def main():
    logger.info("Запуск скрипта db_to_excel_updater.")
    with psycopg2.connect(**db_params) as conn:
        df = pd.read_sql(query, conn)
        logger.debug(f"Прочитано {len(df)} записей из БД.")
    
    if df.empty:
        logger.info("Нет данных для записи в Excel.")
        return

    df['№'] = pd.to_numeric(df['№'], errors='coerce').astype('Int64')

    
    df_new = df[~df['№'].isnull()]

    app, wb, ws = initialize_excel(excel_file, sheet_name, df_new)
    try:
        while True:
            logger.info("Начало обновления Excel файла.")
            load_data_to_excel(app, wb, ws)
            logger.info("Обновление Excel файла завершено. Ожидание 63 секунд.")
            time.sleep(63)
    except KeyboardInterrupt:
        logger.info("Получен сигнал завершения. Закрытие Excel.")
    finally:
        wb.save()
        wb.close()
        app.quit()

        logger.info("Excel закрыт и приложение завершено.")

if __name__ == '__main__':
    main()
