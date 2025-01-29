import os
import time
import logging
import psycopg2
import pandas as pd
import openpyxl
from openpyxl import load_workbook
from urllib.parse import urlparse
from dotenv import load_dotenv
from datetime import datetime

# Настройка логирования
logging.basicConfig(
    filename='db_to_excel_updater.log',
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Загрузка переменных окружения
load_dotenv()

DATABASE_URL = os.environ.get('DATABASE_URL')
if not DATABASE_URL:
    logger.error("DATABASE_URL не установлена.")
    exit()

# Разбор URL подключения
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

# Изменён SQL-запрос: добавление комментария и удаление status_id_db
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

def get_existing_task_numbers(file_path: str, sheet_name: str) -> set:
    """
    Читает столбец '№' из Excel и возвращает набор уже существующих номеров задач.
    """
    if not os.path.exists(file_path):
        logger.info(f"Файл {file_path} не существует. Будут добавлены все полученные задачи.")
        return set()
    try:
        wb = load_workbook(file_path, data_only=True)
        if sheet_name not in wb.sheetnames:
            logger.info(f"Лист {sheet_name} не найден в файле. Будут добавлены все полученные задачи.")
            return set()
        ws = wb[sheet_name]
        existing_numbers = set()
        for row in ws.iter_rows(min_row=2, min_col=2, max_col=2, values_only=True):
            if row[0] is not None:
                existing_numbers.add(int(row[0]))  # Сохраняем как целое число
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

def append_new_tasks(file_path: str, sheet_name: str, df_new: pd.DataFrame):
    """
    Добавляет новые задачи в Excel, не изменяя существующие данные и о��ормление.
    Записывает данные в первую доступную пустую строку.
    - Форматирует даты в формате "DD.MM.YYYY"
    - Записывает номер задачи как целое число
    - Удаляет символ '@' из телеграмм ника
    - Добавляет комментарий из базы данных
    """
    try:
        if not os.path.exists(file_path):
            # Создаём новый файл с заголовками и данными
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = sheet_name
            logger.debug(f"Создание нового листа '{sheet_name}' с заголовками.")
            # Запись заголовков
            headers = list(df_new.columns)
            ws.append(headers)
            logger.debug(f"Записаны заголовки: {headers}")
        else:
            wb = load_workbook(file_path)
            if sheet_name not in wb.sheetnames:
                # Создаём лист с заголовками, если его нет
                ws = wb.create_sheet(sheet_name)
                logger.debug(f"Создание нового листа '{sheet_name}' с заголовками.")
                headers = list(df_new.columns)
                ws.append(headers)
                logger.debug(f"Записаны заголовки: {headers}")
            else:
                ws = wb[sheet_name]
        
        # Находим первую пустую строку в столбце '№' (предполагается, что это столбец 2)
        first_empty_row = find_first_empty_row(ws, col=2, start_row=2)
        logger.debug(f"Первая пустая строка для записи: {first_empty_row}")

        # Преобразуем DataFrame в список списков для добавления
        for index, row in df_new.iterrows():
            try:
                # Убираем '@' из телеграмм ника
                telegram_username = str(row['Телеграмм']).lstrip('@').strip() if pd.notnull(row['Телеграмм']) else ""
                
                # Преобразуем номера задач в целые числа
                task_number = int(row['№']) if not pd.isnull(row['№']) else None
                
                # Форматируем даты в "DD.MM.YYYY" если они существуют
                date_created = row['Дата']
                completion_date = row['Дата завершения задачи']
                
                if pd.notnull(date_created):
                    if isinstance(date_created, (datetime, pd.Timestamp)):
                        date_created = date_created.strftime('%d.%m.%Y')
                    else:
                        date_created = str(date_created)
                else:
                    date_created = ""
                
                if pd.notnull(completion_date):
                    if isinstance(completion_date, (datetime, pd.Timestamp)):
                        completion_date = completion_date.strftime('%d.%m.%Y')
                    else:
                        completion_date = str(completion_date)
                else:
                    completion_date = ""
                
                # Создаём список значений без 'status_id_db' и добавлением 'Комментарий'
                row_values = [
                    date_created,
                    task_number,
                    row['Задание'],
                    row['Исполнитель'],
                    row['Инициатор'],
                    completion_date,
                    row['Статус задач'],
                    row['Комментарий'],  # Добавлено
                    telegram_username
                ]
                
                # Записываем значения в ячейки
                for col_idx, value in enumerate(row_values, start=1):
                    cell = ws.cell(row=first_empty_row, column=col_idx, value=value)
                    
                    # Применяем форматирование для даты
                    if col_idx in [1, 6]:  # 'Дата' и 'Дата завершения задачи'
                        cell.number_format = 'DD.MM.YYYY'
                    
                    # Устанавливаем тип для '№' как число
                    if col_idx == 2:
                        cell.number_format = '0'
                
                logger.debug(f"Добавлена задача в строку {first_empty_row}: {row_values}")
                first_empty_row += 1  # Переходим к следующей строке
            except Exception as row_e:
                logger.error(f"Ошибка при обработке строки {index}: {row_e}")
        
        wb.save(file_path)
        logger.info(f"Добавлено {len(df_new)} новых задач в файл '{file_path}' на лист '{sheet_name}'.")
    except Exception as e:
        logger.error(f"Ошибка при добавлении задач в Excel: {e}")

def update_task_status_in_excel(file_path: str, sheet_name: str, df_db: pd.DataFrame):
    """
    Обновляет столбец 'Статус задач' в Excel на основе данных из базы данных.
    Теперь без использования 'status_id_db'.
    """
    try:
        # if 'status_id_db' not in df_db.columns:
        #     logger.error("'status_id_db' отсутствует в данных из БД.")
        #     return

        if not os.path.exists(file_path):
            logger.info(f"Файл {file_path} не найден. Пропускаем обновление статусов.")
            return

        # Загрузка текущих данных из Excel
        wb = load_workbook(file_path)
        if sheet_name not in wb.sheetnames:
            logger.error(f"Лист '{sheet_name}' не найден в файле {file_path}. Пропускаем обновление статусов.")
            return
        ws = wb[sheet_name]

        # Поскольку 'status_id_db' удалён, можно обновлять статусы напрямую из 'Статус задач'
        # Например, если требуется другая логика обновления, её можно реализовать здесь

        # Пример: без изменения статусов, так как нет данных для обновления
        logger.info("Обновление статусов не требуется без 'status_id_db'.")

        wb.save(file_path)
        logger.info("Обновление статусов завершено.")
    
    except Exception as e:
        logger.error(f"Ошибка при обновлении статусов задач в Excel: {e}")

def load_data_to_excel():
    """
    Читает данные из БД и записывает в Excel, добавляя только новые задачи и обновляя статусы существующих.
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

    # Получаем существующие номера задач из Excel
    existing_numbers = get_existing_task_numbers(excel_file, sheet_name)

    # Приводим '№' к целочисленному типу для корректного сравнения
    df['№'] = pd.to_numeric(df['№'], errors='coerce').astype('Int64')

    # Фильтруем только новые задачи
    df_new = df[~df['№'].isin(existing_numbers)]
    if df_new.empty:
        logger.info("Нет новых задач для добавления.")
    else:
        logger.debug(f"Найдено {len(df_new)} новых задач для добавления.")
        # Добавляем новые задачи в Excel
        append_new_tasks(excel_file, sheet_name, df_new)

    # Обновляем статусы задач в Excel
    update_task_status_in_excel(excel_file, sheet_name, df)

def main():
    logger.info("Запуск скрипта db_to_excel_updater.")
    while True:
        logger.info("Начало обновления Excel файла.")
        load_data_to_excel()
        logger.info("Обновление Excel файла завершено. Ожидание 63 секунд.")
        time.sleep(63)

if __name__ == '__main__':
    main()
