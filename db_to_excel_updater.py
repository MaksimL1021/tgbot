import os
import time
import logging
import psycopg2
import pandas as pd
import xlwings as xw
from urllib.parse import urlparse
from dotenv import load_dotenv

# Настройка логирования
script_dir = os.path.dirname(os.path.abspath(__file__))
logs_dir = os.path.join(script_dir, 'logs')
os.makedirs(logs_dir, exist_ok=True)

logging.basicConfig(
    filename=os.path.join(logs_dir, 'db_to_excel_updater.log'),
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s',
    encoding='utf-8'
)
logger = logging.getLogger(__name__)

# Загрузка переменных окружения
load_dotenv()
DATABASE_URL = os.environ.get('DATABASE_URL')
if not DATABASE_URL:
    logger.error("DATABASE_URL не установлена.")
    exit()

# Параметры подключения к БД
url = urlparse(DATABASE_URL)
db_params = {
    "host": url.hostname,
    "port": url.port,
    "database": url.path[1:],
    "user": url.username,
    "password": url.password
}

# Параметры Excel
excel_file = r'C:/Users/a.dashkevich.AK/Desktop/task.xlsx'
sheet_name = 'мониторинг'

# SQL-запрос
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


def kill_excel_processes():
    """Принудительно завершает все процессы Excel."""
    try:
        os.system('taskkill /f /im excel.exe > nul 2>&1')
        logger.debug("Все процессы Excel завершены.")
    except Exception as e:
        logger.warning(f"Ошибка при завершении Excel: {e}")


def check_excel_not_open(file_path: str) -> bool:
    """Проверяет, не открыт ли файл Excel вручную."""
    try:
        os.rename(file_path, file_path)
        return True
    except PermissionError:
        logger.error("Файл Excel занят. Закройте его.")
        return False
    except FileNotFoundError:
        logger.error("Файл Excel не найден.")
        return False


def get_existing_task_numbers(ws) -> set:
    """Возвращает набор существующих номеров задач из Excel."""
    try:
        existing_numbers = set()
        last_row = ws.used_range.last_cell.row

        if last_row < 2:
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
        logger.error(f"Ошибка при чтении номеров задач: {e}")
        return set()


def append_new_tasks(ws, df_new: pd.DataFrame):
    """Добавляет новые задачи в Excel."""
    try:
        first_empty_row = ws.range('A' + str(ws.cells.last_cell.row)).end('up').row + 1
        logger.debug(f"Первая пустая строка: {first_empty_row}")

        data_to_add = []
        for index, row in df_new.iterrows():
            telegram_username = str(row['Телеграмм']).lstrip('@').strip() if pd.notnull(row['Телеграмм']) else ""
            task_number = int(row['№']) if not pd.isnull(row['№']) else None
            date_created = row['Дата'].strftime('%d.%m.%Y') if pd.notnull(row['Дата']) else ""
            completion_date = row['Дата завершения задачи'].strftime('%d.%m.%Y') if pd.notnull(
                row['Дата завершения задачи']) else ""
            comment = str(row['Комментарий']) if pd.notnull(row['Комментарий']) else ""

            row_values = [
                date_created,          # A - Дата
                task_number,           # B - №
                row['Задание'],        # C - Задание
                row['Исполнитель'],    # D - Исполнитель
                row['Инициатор'],      # E - Инициатор
                completion_date,       # F - Дата завершения задачи
                row['Статус задач'],   # G - Статус задач
                comment,              # H - Комментарий
                telegram_username     # I - Телеграмм
            ]
            data_to_add.append(row_values)

        if data_to_add:
            ws.range(f'A{first_empty_row}').value = data_to_add
            logger.info(f"Добавлено {len(df_new)} новых задач.")
    except Exception as e:
        logger.error(f"Ошибка добавления задач: {e}")
        raise

def update_task_details_in_excel(ws, df_db: pd.DataFrame):
    """Обновляет статусы, задания и комментарии задач в Excel."""
    try:
        existing_numbers = get_existing_task_numbers(ws)

        column_b = ws.range('B2:B' + str(ws.range('B' + str(ws.cells.last_cell.row)).end('up').row)).value
        column_b = column_b if isinstance(column_b, list) else [column_b]

        for _, row in df_db.iterrows():
            task_number = row['№']
            if pd.notnull(task_number) and int(task_number) in existing_numbers:
                try:
                    row_index = column_b.index(int(task_number)) + 2
                    # Обновляем статус
                    ws.range(f'G{row_index}').value = row['Статус задач']
                    # Обновляем задание
                    ws.range(f'C{row_index}').value = row['Задание']
                    # Обновляем комментарий
                    comment = str(row['Комментарий']) if pd.notnull(row['Комментарий']) else ""
                    ws.range(f'H{row_index}').value = comment
                    logger.debug(f"Обновлены статус, задание и комментарий задачи №{task_number}")
                except ValueError:
                    logger.warning(f"Задача №{task_number} не найдена")
        logger.info("Статусы, задания и комментарии обновлены")
    except Exception as e:
        logger.error(f"Ошибка обновления статусов, заданий и комментариев: {e}")
        raise


def process_excel_update(app=None, wb=None):
    """Основная функция обработки обновления Excel."""
    try:
        excel_file_is_open = False
        if app:
            for book in app.books:
                if book.name == os.path.basename(excel_file):
                    wb = book
                    excel_file_is_open = True
                    break

        if not excel_file_is_open:
            if not check_excel_not_open(excel_file):
                return False, None, None

        # Создаем новый экземпляр Excel только если его нет или файл не открыт
        if app is None or wb is None:
            try:
                app = xw.App(visible=True)  # Делаем Excel видимым
                # Проверяем, открыт ли уже task.xlsx
                if not excel_file_is_open:
                    wb = app.books.open(excel_file)
                logger.info("Создан новый экземпляр Excel или использован существующий")
            except Exception as e:
                logger.error(f"Ошибка при создании Excel: {e}")
                return False, None, None

        ws = wb.sheets[sheet_name]

        # Загрузка данных из БД
        with psycopg2.connect(**db_params) as conn:
            df = pd.read_sql(query, conn)
            logger.debug(f"Прочитано {len(df)} записей из БД")

        if df.empty:
            logger.info("Нет данных для записи")
            return True, app, wb

        df['№'] = pd.to_numeric(df['№'], errors='coerce').astype('Int64')

        # Добавление новых задач
        existing_numbers = get_existing_task_numbers(ws)
        df_new = df[~df['№'].isin(existing_numbers)]
        if not df_new.empty:
            append_new_tasks(ws, df_new)

        # Обновление статусов, заданий и комментариев
        update_task_details_in_excel(ws, df)

        wb.save()
        return True, app, wb

    except Exception as e:
        logger.error(f"Критическая ошибка: {e}")
        if app:
            try:
                app.kill()
            except:
                pass
        return False, None, None



def is_excel_healthy(app, wb):
    """Проверяет работоспособность Excel."""
    try:
        if app and wb:
            _ = wb.sheets[sheet_name]
            return True
        return False
    except:
        return False


def main():
    """Главная функция."""
    logger.info("Скрипт запущен")
    app = None
    wb = None

    # Завершаем все существующие процессы Excel перед началом
    kill_excel_processes()
    time.sleep(2)

    try:
        while True:
            start_time = time.time()

            # Проверяем здоровье Excel
            if not is_excel_healthy(app, wb):
                logger.warning("Excel нестабилен, перезапуск...")
                if app:
                    try:
                        app.kill()
                    except:
                        pass
                app = None
                wb = None
                time.sleep(5)

            success, new_app, new_wb = process_excel_update(app, wb)

            if success:
                app, wb = new_app, new_wb
                logger.info("Обновление завершено успешно")
            else:
                logger.warning("Обновление не удалось, повтор через 60 сек")
                time.sleep(60)
                continue

            elapsed = time.time() - start_time
            sleep_time = max(63 - elapsed, 5)
            logger.info(f"Ожидание {sleep_time:.1f} сек")
            time.sleep(sleep_time)

    except KeyboardInterrupt:
        logger.info("Остановлено пользователем")
    except Exception as e:
        logger.error(f"Фатальная ошибка: {e}")
    finally:
        if wb:
            try:
                wb.save()
                wb.close()
            except:
                pass
        if app:
            try:
                app.kill()
            except:
                pass


if __name__ == '__main__':
    main()