# handlers/notify.py

import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
import telegram
from telegram.ext import (
    CallbackQueryHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
    CommandHandler,
    Application,
)
from sqlalchemy.orm import sessionmaker
from database import engine
from models.task import Task
from models.executor_response import ExecutorResponse
import datetime

logger = logging.getLogger(__name__)
Session = sessionmaker(bind=engine)

# Define conversation states
COMMENT = 1

async def complete_task_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        query = update.callback_query
        await query.answer()

        task_id = int(query.data.split("_")[-1])
        context.user_data['task_id'] = task_id  # Сохраняем ID задачи

        await query.message.reply_text("Пожалуйста, введите комментарий к задаче или отправьте /skip:")

        return COMMENT  # Переходим к состоянию ожидания комментария

    except Exception as e:
        logger.error("Ошибка в complete_task_handler: %s", e)
        await query.answer("Произошла ошибка при обработке задачи.")
        return ConversationHandler.END

async def receive_comment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    comment = update.message.text.strip()
    task_id = context.user_data.get('task_id')

    if not task_id:
        await update.message.reply_text("Произошла ошибка. Попробуйте снова.")
        return ConversationHandler.END

    session = Session()
    try:
        task = session.query(Task).get(task_id)
        if task:
            # Создаем запись комментария
            executor_response = ExecutorResponse(
                task_id=task_id,
                full_name=update.effective_user.full_name,
                comment=comment,
                date_created=datetime.datetime.utcnow()
            )
            session.add(executor_response)

            # Обновляем статус задачи
            task.status_id = 4  # Меняем на "Выполнена"
            session.commit()

            # Благодарим за комментарий
            await update.message.reply_text("Спасибо за ваш комментарий! Задача успешно завершена.")

            # Возвращаем в главное меню
            from handlers.start import start
            await start(update, context)

        else:
            await update.message.reply_text("Задача не найдена.")
    except Exception as e:
        logger.error("Ошибка при сохранении комментария: %s", e)
        await update.message.reply_text("Произошла ошибка при сохранении комментария.")
    finally:
        session.close()
        context.user_data.clear()  # Очищаем данные

    return ConversationHandler.END


async def skip_comment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        # Получаем query из update
        query = update.callback_query

        # Проверяем, было ли нажатие на кнопку или отправка команды текстом
        if query:
            await query.answer()
            task_id = context.user_data.get('task_id')
        else:
            # Если команда отправлена текстом, ищем task_id в базе данных
            session = Session()
            try:
                task = session.query(Task).filter(Task.telegram_username == f"@{update.message.from_user.username}",
                                                  Task.status_id == 2).first()
                if task:
                    task_id = task.id
                else:
                    await update.message.reply_text("У вас нет активных задач.")
                    return ConversationHandler.END
            finally:
                session.close()

        if not task_id:
            if query:
                await query.message.reply_text("Произошла ошибка. Попробуйте снова.")
            else:
                await update.message.reply_text("Произошла ошибка. Попробуйте снова.")
            return ConversationHandler.END

        session = Session()
        try:
            task = session.query(Task).get(task_id)
            if task and task.status_id == 2:
                # Обновляем статус задачи
                task.status_id = 4  # "Выполнена" (id=4)
                session.commit()

                # Если нажата кнопка, редактируем сообщение
                if query:
                    # Обновляем сообщение в Telegram
                    current_message = query.message.text
                    updated_message = current_message.replace(
                        f"🔖 *Статус:* В работе",
                        f"🔖 *Статус:* Выполнена"
                    )

                    # Удаляем кнопку завершения для этой задачи
                    current_keyboard = query.message.reply_markup.inline_keyboard
                    new_keyboard = [
                        row for row in current_keyboard
                        if not any(f"complete_task_{task_id}" in btn.callback_data for btn in row)
                    ]

                    reply_markup = InlineKeyboardMarkup(new_keyboard)

                    await query.edit_message_text(
                        text=updated_message,
                        reply_markup=reply_markup,
                        parse_mode='Markdown'
                    )
                    await query.message.reply_text("Задача завершена без комментария. Хорошего дня!")
                else:
                    # Если команда отправлена текстом, просто отправляем сообщение
                    await update.message.reply_text("Задача завершена без комментария. Хорошего дня!")

            else:
                if query:
                    await query.message.reply_text("Задача не найдена или уже завершена.")
                else:
                    await update.message.reply_text("Задача не найдена или уже завершена.")
        except Exception as e:
            logger.error("Ошибка при завершении задачи без комментария: %s", e)
            if query:
                await query.message.reply_text("Произошла ошибка при завершении задачи.")
            else:
                await update.message.reply_text("Произошла ошибка при завершении задачи.")
        finally:
            session.close()

    except Exception as e:
        logger.error("Ошибка в skip_comment: %s", e)
        if query:
            await query.message.reply_text("Произошла ошибка. Попробуйте позже.")
        else:
            await update.message.reply_text("Произошла ошибка. Попробуйте позже.")

    return ConversationHandler.END

async def notify_completion_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        query = update.callback_query
        await query.answer()

        logger.info("notify_completion_handler вызван пользователем: %s", query.from_user.username)

        session = Session()
        try:
            # Статус "В работе" имеет id=2
            tasks = session.query(Task).filter(Task.status_id == 2).all()

            if not tasks:
                keyboard = [[InlineKeyboardButton("🔙 Назад", callback_data="main_menu")]]
                reply_markup = InlineKeyboardMarkup(keyboard)
                await query.edit_message_text("Нет задач для завершения.", reply_markup=reply_markup)
                return

            message = "📋 *Задачи в работе:*\n\n"
            keyboard = []

            for task in tasks:
                task_message = (
                    f"🆔 *Номер:* {task.number}\n"
                    f"📌 *Задание:* {task.task}\n"
                    f"🚀 *Инициатор:* {task.initiator}\n"
                    f"🔖 *Статус:* В работе\n\n"
                )
                message += task_message

                keyboard.append([
                    InlineKeyboardButton(
                        "✅ Завершить",
                        callback_data=f"complete_task_{task.id}"
                    )
                ])

            # Добавляем кнопку "🔙 Назад"
            keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data="main_menu")])
            reply_markup = InlineKeyboardMarkup(keyboard)

            await query.edit_message_text(
                text=message,
                reply_markup=reply_markup,
                parse_mode='Markdown'
            )

        finally:
            session.close()

    except telegram.error.Forbidden:
        logger.warning("Не удалось отправить сообщение пользователю: бот заблокирован.")
    except Exception as e:
        logger.error("Ошибка в notify_completion_handler: %s", e)
        try:
            await query.edit_message_text("Произошла ошибка. Попробуйте позже.")
        except telegram.error.Forbidden:
            logger.warning("Не удалось отправить сообщение об ошибке: бот заблокирован.")

def register_notify_handlers(application: Application):
    # ConversationHandler для комментариев
    conv_handler = ConversationHandler(
        entry_points=[CallbackQueryHandler(complete_task_handler, pattern='^complete_task_\\d+$')],
        states={
            COMMENT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receive_comment),
                MessageHandler(filters.COMMAND & filters.Regex(r"^/skip$"), skip_comment)
            ],
        },
        fallbacks=[],
        allow_reentry=True
    )

    application.add_handler(conv_handler)
    application.add_handler(CallbackQueryHandler(notify_completion_handler, pattern="^notify_completion$"))

    logger.info("Все обработчики из notify.py зарегистрированы.")