# main.py

import os
import logging
from telegram.ext import (
    Application,
    CommandHandler,
    ConversationHandler,
    MessageHandler,
    filters,
    ContextTypes,
    CallbackQueryHandler,
)
from handlers.start import start, full_name, cancel, FULL_NAME
from handlers.tasks import register_handlers, confirm_task
from handlers.notify import register_notify_handlers
from models import Base
from database import engine
from dotenv import load_dotenv

# Получение абсолютного пути к каталогу скрипта
script_dir = os.path.dirname(os.path.abspath(__file__))

# Путь к папке logs
logs_dir = os.path.join(script_dir, 'logs')

# Создание папки logs, если она не существует
os.makedirs(logs_dir, exist_ok=True)

# Удаление существующих обработчиков логов
for handler in logging.root.handlers[:]:
    logging.root.removeHandler(handler)

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO,
    filename=os.path.join(logs_dir, 'bot.log'),
    filemode='a',
    encoding='utf-8'
)
logger = logging.getLogger(__name__)

# Загрузка переменных окружения
load_dotenv()

# Создание всех таблиц в базе данных (включая новую модель ExecutorResponse)
Base.metadata.create_all(engine)

# Функция для запуска бота
def main():
    # Получение токена из переменных окружения
    TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')
    if not TOKEN:
        logger.error("Переменная окружения TELEGRAM_BOT_TOKEN не установлена.")
        return

    # Создание объекта приложения бота
    application = Application.builder().token(TOKEN).build()

    # Настройка ConversationHandler для регистрации
    conv_handler = ConversationHandler(
        entry_points=[CommandHandler('start', start)],
        states={
            FULL_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, full_name)],
        },
        fallbacks=[CommandHandler('cancel', cancel)],
    )

    # Добавление ConversationHandler в приложение
    application.add_handler(conv_handler)

    # Регистрация обработчиков из tasks.py
    register_handlers(application)

    # Регистрация обработчиков из notify.py
    register_notify_handlers(application)
    
    # Регистрация обработчика подтверждения задачи
    application.add_handler(CallbackQueryHandler(confirm_task, pattern=r'^confirm_task_\d+$'))
    
    # Обработчик ошибок
    async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
        logger.error(msg="Exception while handling an update:", exc_info=context.error)

    application.add_error_handler(error_handler)

    logger.info("Бот запущен и готов к работе.")

    # Запуск бота
    application.run_polling()

if __name__ == '__main__':
    main()