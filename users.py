import xlwings as xw
import psycopg2
import os
from dotenv import load_dotenv

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")
EXCEL_FILE = r"C:/Users/a.dashkevich.AK/Desktop/task.xlsx"
EXCEL_SHEET_NAME = "Пользователи"
OUTPUT_FILE = "users.txt"


def get_all_users_from_db():
    try:
        conn = psycopg2.connect(DATABASE_URL)
        cur = conn.cursor()

        cur.execute(
            """
            SELECT username, full_name
            FROM users
            ORDER BY id ASC;
            """
        )
        rows = cur.fetchall()

        users = []
        for row in rows:
            users.append({
                "Телеграм": row[0],
                "ФИО": row[1]
            })

        cur.close()
        conn.close()
        return users

    except (Exception, psycopg2.Error) as error:
        print("Ошибка при работе с PostgreSQL:", error)
        return None


def get_users_from_excel(filename, sheet_name):
    try:
        wb = xw.books[os.path.basename(filename)]
        sheet = wb.sheets[sheet_name]

        # Находим последнюю заполненную строку
        last_row = sheet.range("A" + str(sheet.cells.last_cell.row)).end('up').row
        if sheet.range(f"A{last_row}").value is None:
            last_row -= 1

        data = sheet.range("A2:B" + str(last_row)).value

        if data is None:
            return []

        # Преобразование в список словарей, если data - это список списков, иначе считаем что это список кортежей
        if isinstance(data, list) and isinstance(data[0], list):
            users = [{"Телеграм": row[0], "ФИО": row[1]} for row in data if row[0] is not None]
        else:
            users = [{"Телеграм": row[0], "ФИО": row[1]} for row in data if row[0] is not None]

        return users

    except Exception as error:
        print(f"Ошибка при чтении Excel файла: {error}")
        return []


def write_to_file(users, filename):
    try:
        with open(filename, "w", encoding="utf-8") as f:
            for user in users:
                f.write(f"Телеграм: {user['Телеграм']}, ФИО: {user['ФИО']}\n")
        print(f"Данные успешно записаны в файл {filename}")
    except Exception as error:
        print(f"Ошибка при записи в файл: {error}")


def append_to_excel(users, filename, sheet_name):
    try:
        # Подключаемся к открытой книге
        wb = xw.books[os.path.basename(filename)]
        sheet = wb.sheets[sheet_name]

        # Проверяем наличие заголовков
        if sheet.range("A1").value != "Телеграм":
            sheet.range("A1").value = ["Телеграм", "ФИО"]

        # Находим последнюю заполненную строку
        last_row = sheet.range("A" + str(sheet.cells.last_cell.row)).end('up').row
        if sheet.range(f"A{last_row}").value is None:
            last_row -= 1

        # Добавляем данные пользователей
        for i, user in enumerate(users):
            sheet.range(f"A{last_row + i + 1}").value = [user["Телеграм"], user["ФИО"]]

    except Exception as error:
        print("Ошибка при работе с Excel файлом:", error)
        print(f"Тип ошибки: {type(error)}, Аргументы: {error.args}")


def main():
    db_users = get_all_users_from_db()

    if db_users is None:
        print("Не удалось получить данные из базы данных.")
        return

    write_to_file(db_users, OUTPUT_FILE)

    excel_users = get_users_from_excel(EXCEL_FILE, EXCEL_SHEET_NAME)

    # Сравниваем списки пользователей
    new_users = [user for user in db_users if user not in excel_users]

    if new_users:
        print(f"Найдено новых пользователей: {len(new_users)}")
        append_to_excel(new_users, EXCEL_FILE, EXCEL_SHEET_NAME)
    else:
        print("Новых пользователей не найдено.")


if __name__ == "__main__":
    main()