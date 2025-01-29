# tasks.py

import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
import telegram
from telegram.ext import (
    CallbackQueryHandler,
    MessageHandler,
    filters,
    Application,
    ContextTypes
)
from models import Task, User
from models.status import Status
from sqlalchemy.orm import sessionmaker
from database import engine

# Настройка логирования
logging.basicConfig(
    filename='bot.log',
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(name)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Создание сессии
Session = sessionmaker(bind=engine)

def chunk_list(lst, n):
    """Разделяет список lst на подсписки длиной не более n."""
    for i in range(0, len(lst), n):
        yield lst[i[i + n]]

async def main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отправляет главное меню пользователю."""
    try:
        keyboard = [
            [
                InlineKeyboardButton("📋 Активные задачи", callback_data="active_tasks_menu"),
                InlineKeyboardButton("🔔 Уведомить о выполнении задачи", callback_data="notify_task_completion")
            ],
            [
                #InlineKeyboardButton("🔄 Перенести задачу", callback_data="transfer_task")
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        if update.message:
            await update.message.reply_text("Выберите опцию ниже:", reply_markup=reply_markup)
        elif update.callback_query:
            await update.callback_query.edit_message_text("Выберите опцию ниже:", reply_markup=reply_markup)
        
        logger.info("Главное меню отправлено пользователю.")
    except Exception as e:
        logger.error("Ошибка при отправке главного меню: %s", e)
        if update.message:
            await update.message.reply_text("Произошла ошибка. Попробуйте позже.")
        elif update.callback_query:
            await update.callback_query.edit_message_text("Произошла ошибка. Попробуйте позже.")

async def active_tasks_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        query = update.callback_query
        await query.answer()
        
        username = query.from_user.username
        logger.info("active_tasks_menu вызван пользователем: %s", username)
        
        session = Session()
        try:
            tasks = (
                session.query(Task)
                .filter(Task.status_id.in_([1, 2]))
                .filter(Task.telegram_username == f"@{username}")
                .all()
            )
            
            if not tasks:
                keyboard = [[InlineKeyboardButton("🔙 Назад", callback_data="main_menu")]]
                reply_markup = InlineKeyboardMarkup(keyboard)
                await query.edit_message_text("Нет активных задач.", reply_markup=reply_markup)
                return
            
            message = "📋 *Активные Задачи:*\n\n"
            keyboard = []
            
            for task in tasks:
                date_str = task.date.strftime('%d.%m.%Y') if task.date else "Не указана"
                completion_date_str = task.completion_date.strftime('%d.%m.%Y') if task.completion_date else "Не указана"
                initiator_username = task.initiator if task.initiator else "Не указано"
                
                task_message = (
                    f"🆔 *Номер:* {task.number}\n"
                    f"📅 *Дата:* {date_str}\n"
                    f"📌 *Задание:* {task.task}\n"
                    f"🔖 *Статус:* {'Новая' if task.status_id == 1 else 'В работе'}\n"
                    f"👤 *Исполнитель:* {initiator_username}\n"
                    f"🗓 *Дата завершения:* {completion_date_str}\n\n"
                )
                message += task_message
                
                # Добавляем кнопку подтверждения только для новых задач
                if task.status_id == 1:  # Только для статуса "Новая"
                    keyboard.append([
                        InlineKeyboardButton(
                            f"✅ Подтвердить задачу #{task.number}", 
                            callback_data=f"confirm_task_{task.id}"
                        )
                    ])

            # Добавляем кнопку "Назад" в конец
            keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data="main_menu")])
            reply_markup = InlineKeyboardMarkup(keyboard)

            await query.edit_message_text(
                text=message,
                reply_markup=reply_markup,
                parse_mode='Markdown'
            )
        finally:
            session.close()
    except Exception as e:
        logger.error("Ошибка в active_tasks_menu: %s", e)
        try:
            await query.edit_message_text("Произошла ошибка. Попробуйте позже.")
        except telegram.error.Forbidden:
            logger.warning("Не удалось отправить сообщение об ошибке: бот заблокирован.")

async def active_tasks_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        query = update.callback_query
        await query.answer()
        
        logger.info("Функция active_tasks_list вызвана пользователем: %s", query.from_user.username)
        
        session = Session()
        try:
            # Получаем все активные задачи
            tasks = session.query(Task).all()
            
            message = "📋 *Активные Задачи:*\n\n"
            keyboard = []
            
            for task in tasks:
                date_str = task.date.strftime('%d.%m.%Y') if task.date else "Не указана"
                completion_date_str = task.completion_date.strftime('%d.%м.%Y') if task.completion_date else "Не указана"
                initiator_username = task.initiator if task.initiator else "Не указано"
                
                task_message = (
                    f"🆔 *Номер:* {task.number}\n"
                    f"📅 *Дата:* {date_str}\n"
                    f"📌 *Задание:* {task.task}\n"
                    f"🚀 *Инициатор:* {initiator_username}\n"
                    f"⏰ *Дата завершения:* {completion_date_str}\n"
                    f"🔖 *Статус:* {task.status.name}\n\n"
                )
                
                message += task_message
                
                # Логируем статус задачи для отладки
                logger.debug(f"Task {task.number} status: {task.status.name}")
                
                # Добавляем кнопку подтверждения для новых задач
                if task.status.name.lower() == "новая":
                    logger.debug(f"Adding confirmation button for task {task.number}")
                    keyboard.append([
                        InlineKeyboardButton(
                            f"✅ Подтвердить задачу #{task.number}", 
                            callback_data=f"confirm_task_{task.id}"
                        )
                    ])
            
            # Добавляем кнопку "Назад" в конец
            keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data="active_tasks_menu")])
            
            # Логируем количество созданных кнопок
            logger.debug(f"Total buttons created: {len(keyboard)}")
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            if len(message) > 4000:
                message = message[:4000] + "..."
            
            await query.edit_message_text(
                text=message,
                reply_markup=reply_markup,
                parse_mode='Markdown'
            )
                
        finally:
            session.close()
            
    except Exception as e:
        logger.error("Ошибка в active_tasks_list: %s", e)
        await query.edit_message_text("Произошла ошибка. Попробуйте позже.")

async def confirm_task(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        query = update.callback_query
        await query.answer("Задача успешно подтверждена!")
        
        # Get task_id from callback data
        task_id = int(query.data.split("_")[-1])
        
        # Update status in database
        session = Session()
        try:
            task = session.query(Task).get(task_id)
            if task:
                task.status_id = 2  # Меняем статус на "В работе" (id=2)
                session.commit()
                
                # Get current keyboard
                current_keyboard = query.message.reply_markup.inline_keyboard
                
                # Create new keyboard without the clicked button
                new_keyboard = []
                for row in current_keyboard:
                    if not (len(row) > 0 and f"confirm_task_{task_id}" in row[0].callback_data):
                        new_keyboard.append(row)
                
                # Get current message and update status in text
                current_message = query.message.text
                new_status = session.query(Status).get(2).name
                old_status = "Новая"
                current_message = current_message.replace(
                    f"🔖 *Статус:* {old_status}",
                    f"🔖 *Статус:* {new_status}"
                )
                
                # Update message with new text and keyboard
                reply_markup = InlineKeyboardMarkup(new_keyboard)
                await query.edit_message_text(
                    text=current_message,
                    reply_markup=reply_markup,
                    parse_mode='Markdown'
                )
        finally:
            session.close()
            
    except Exception as e:
        logger.error("Ошибка в confirm_task: %s", e)
        await query.answer("Произошла ошибка при подтверждении задачи")

async def active_tasks_by_status_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отправляет меню выбора статуса для фильтрации задач."""
    try:
        query = update.callback_query
        await query.answer()

        logger.info("Функция active_tasks_by_status_menu вызвана пользователем: %s", query.from_user.username)

        session = Session()
        try:
            # Получение всех доступных статусов, кроме   'Выполнена'
            active_statuses = session.query(Status).filter(Status.name.notin_([ 'Выполнена'])).all()

            if not active_statuses:
                await query.edit_message_text("Активные статусы не ��пределены в базе данных.")
                return

            # Формирование клавиатуры с кнопками статусов
            keyboard = []
            for status in active_statuses:
                button = InlineKeyboardButton(status.name, callback_data=f"view_active_tasks_status_{status.id}")
                keyboard.append([button])

            # Добавление кнопки "🔙 Назад"
            keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data="active_tasks_menu")])
            reply_markup = InlineKeyboardMarkup(keyboard)

            await query.edit_message_text("Выберите статус для просмотра задач:", reply_markup=reply_markup)

        except Exception as e:
            logger.error("Ошибка при отображении меню статусов: %s", e)
            await query.edit_message_text("Произошла ошибка. Попробуйте позже.")
        finally:
            session.close()

    except Exception as e:
        logger.error("Ошибка в active_tasks_by_status_menu: %s", e)
        await update.callback_query.edit_message_text("Произошла ошибка. Попробуйте позже.")

async def view_active_tasks_by_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    
    try:
        query = update.callback_query
        await query.answer()

        data = query.data  # Например, "view_active_tasks_status_1"
        try:
            prefix, status_id_str = data.rsplit("_", 1)
            status_id = int(status_id_str)
        except (ValueError, TypeError) as e:
            logger.error("Некорректный формат callback_data: %s", data)
            await query.edit_message_text("Некорректный запрос.")
            return

        logger.info("Функция view_active_tasks_by_status вызвана пользователем: %s с status_id: %s",
                    query.from_user.username, status_id)

        session = Session()
        try:
            status = session.query(Status).filter_by(id=status_id).first()
            if not status:
                await query.edit_message_text("Некорректный статус.")
                return

            user_telegram = query.from_user.username
            if not user_telegram:
                await query.edit_message_text("Ваш Telegram username не найден. Обновите свой профиль.")
                return

            # Поиск пользователя без '@'
            user = session.query(User).filter_by(username=user_telegram).first()
            if not user:
                await query.edit_message_text("Пользователь не найден в базе данных.")
                return

            # Получение задач по выбранному статусу
            tasks = session.query(Task).filter_by(executor=user.id, status_id=status.id).all()

            if not tasks:
                await query.edit_message_text(f"У вас нет задач со статусом *{status.name}*.", parse_mode='Markdown')
                return

            # Формиров��ние сообщения
            message = f"📊 *Ваши задачи со статусом {status.name}:*\n\n"
            for task in tasks:
                date_str = task.date.strftime('%d.%м.%Y') if task.date else "Не указана"
                completion_date_str = task.completion_date.strftime('%d.%м.%Y') if task.completion_date else "Не указана"
                
                # Копирование инициатора напрямую
                initiator_username = task.initiator if task.initiator else "Не указано"

                task_message = (
                    f"🆔 *Номер:* {task.number}\n"
                    f"📅 *Дата:* {date_str}\n"
                    f"📌 *Задание:* {task.task}\n"
                    f"🚀 *Инициатор:* {initiator_username}\n"
                    f"⏰ *Дата завершения:* {completion_date_str}\n"
                    f"🔖 *Статус:* {task.status.name}\n\n"
                )

                # Проверка длины сообщения
                if len(message) + len(task_message) > 4000:
                    # Отправка текущего сообщения и начало нового
                    await query.edit_message_text(message, parse_mode='Markdown')
                    message = ""

                message += task_message

            # Добавление кнопки "🔙 Назад" в конце сообщения
            keyboard = [
                [InlineKeyboardButton("🔙 Назад", callback_data="active_tasks_by_status_menu")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)

            if message:
                await query.edit_message_text(message, parse_mode='Markdown', reply_markup=reply_markup)

        except Exception as e:
            logger.error("Ошибка при получении задач по статусу из активных задач: %s", e)
            await query.edit_message_text("Произошла ошибка при получении задач. Попробуйте позже.")
        finally:
            session.close()

    except Exception as e:
        logger.error("Ошибка в view_active_tasks_by_status: %s", e)
        await update.callback_query.edit_message_text("Произошла ошибка. Попробуйте позже.")

# Функция для уведомления о выполнении задачи (пример)
async def notify_task_completion(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    logger.info("Функция notify_task_completion вызвана пользователем: %s", query.from_user.username)

    # Реализуйте логику уведомления здесь
    await query.edit_message_text("Функция уведомления о выполнении задачи еще не реализована.")

# Функция для переноса задачи (пример)
async def transfer_task(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    logger.info("Функция transfer_task вызвана пользователем: %s", query.from_user.username)

    # Реализуйте логику переноса задачи здесь
    await query.edit_message_text("Функция переноса задачи еще не реализована.")

async def back_to_main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Возвращает пользователя в главное меню, обрабатывая отсутствие message или callback_query."""
    # Если и message, и callback_query = None, нет смысла продолжать
    if not update.message and not update.callback_query:
        logger.error("back_to_main_menu: Нет callback_query и нет message – прерываем выполнение.")
        return
    try:
        query = update.callback_query
        if query:
            await query.answer()
            logger.info("back_to_main_menu вызвана через callback_query пользователем: %s", query.from_user.username)
        else:
            logger.info("back_to_main_menu вызвана через message пользователем: %s", update.message.from_user.username)

        # Пытаемся вызвать стартовое меню
        from handlers.start import start
        await start(update, context)
        logger.info("Пользователь вернулся в главное меню.")

    except ImportError:
        # Если не можем импортировать — сообщаем об ошибке
        logger.error("Ошибка при импорте функции start из handlers.start")
        if update.callback_query:
            await update.callback_query.edit_message_text("Произошла ошибка при возврате в главное меню.")
        else:
            await update.message.reply_text("Произошла ошибка при возврате в главное меню.")

    except AttributeError as e:
        logger.error("Ошибка в back_to_main_menu: %s", e)
        # Если при выполнении что-то пошло не так
        if update.callback_query:
            try:
                await update.callback_query.edit_message_text("Произошла ошибка при возврате в главное меню.")
            except:
                pass
        elif update.message:
            try:
                await update.message.reply_text("Произошла ошибка при возврате в главное меню.")
            except:
                pass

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

async def complete_task_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        query = update.callback_query
        await query.answer("Задача успешно завершена! Удачной работы!")
        
        task_id = int(query.data.split("_")[-1])
        
        session = Session()
        try:
            task = session.query(Task).get(task_id)
            if task and task.status_id == 2:
                task.status_id = 3  # Меняем статус на "Выполнена" (id=3)
                session.commit()
                
                # Получаем текущее сообщение и клавиатуру
                current_message = query.message.text
                current_keyboard = query.message.reply_markup.inline_keyboard
                
                # Обновляем статус в тексте сообщения
                updated_message = current_message.replace(
                    f"🔖 *Статус:* В работе",
                    f"🔖 *Статус:* Завершена"
                )
                
                # Удаляем кнопку завершения для этой задачи
                new_keyboard = []
                for row in current_keyboard:
                    if not any(f"complete_task_{task_id}" in btn.callback_data for btn in row):
                        new_keyboard.append(row)
                
                reply_markup = InlineKeyboardMarkup(new_keyboard)
                
                await query.edit_message_text(
                    text=updated_message,
                    reply_markup=reply_markup,
                    parse_mode='Markdown'
                )
            else:
                await query.answer("Задача не найдена или уже завершена.")
                
        finally:
            session.close()
            
    except telegram.error.Forbidden:
        logger.warning("Не удалось отправить сообщение пользователю: бот заблокирован.")
    except Exception as e:
        logger.error("Ошибка в complete_task_handler: %s", e)
        await query.answer("Произошла ошибка при завершении задачи.")

def register_handlers(application: Application):
    from handlers import (
        main_menu,
        active_tasks_menu,
        active_tasks_list,
        active_tasks_by_status_menu,
        view_active_tasks_by_status,
        notify_task_completion,
        transfer_task,
        back_to_main_menu  # Ensure this is imported
    )
   # Регистрация обработчиков
    application.add_handler(MessageHandler(filters.Regex("^Активные задачи$"), active_tasks_menu))
    application.add_handler(CallbackQueryHandler(active_tasks_menu, pattern="^active_tasks$"))
    application.add_handler(CallbackQueryHandler(active_tasks_list, pattern="^active_tasks_list$"))
    application.add_handler(CallbackQueryHandler(active_tasks_by_status_menu, pattern="^active_tasks_by_status_menu$"))
    application.add_handler(CallbackQueryHandler(view_active_tasks_by_status, pattern="^view_active_tasks_status_\\d+$"))
    application.add_handler(CallbackQueryHandler(notify_task_completion, pattern="^notify_task_completion$"))
    application.add_handler(CallbackQueryHandler(transfer_task, pattern="^transfer_task$"))
    # Регистрация back_to_main_menu напрямую
    application.add_handler(CallbackQueryHandler(back_to_main_menu, pattern="^main_menu$"))
    application.add_handler(CallbackQueryHandler(notify_completion_handler, pattern="^notify_completion$"))

    # Регистрация завершена
    logger.info("Все обработчики из tasks.py зарегистрированы.")