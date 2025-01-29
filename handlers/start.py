# handlers/start.py

import logging
import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ConversationHandler, CallbackQueryHandler, MessageHandler, filters
from database import session
from models import User
import datetime

# Определение состояния
FULL_NAME = 1

logger = logging.getLogger(__name__)

def get_greeting():
    current_hour = datetime.datetime.now().hour

    if 5 <= current_hour < 12:
        return "Доброе утро"
    elif 12 <= current_hour < 18:
        return "Добрый день"
    elif 18 <= current_hour < 22:
        return "Добрый вечер"
    else:
        return "Доброй ночи"

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    logger.info("Received /start command from user ID %s", update.effective_user.id)
    msg = update.message if update.message else update.callback_query.message

    user = session.query(User).filter_by(telegram_id=update.effective_user.id).first()
    if user:
        greeting = get_greeting()
        keyboard = [
            [InlineKeyboardButton("Активные задачи", callback_data="active_tasks")],
            [InlineKeyboardButton("Уведомить о выполнении задачи", callback_data="notify_completion")],
            #[InlineKeyboardButton("Перенести задачу", callback_data="transfer_task")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await msg.reply_text(
            f"{greeting}, {user.full_name}! Добро пожаловать!",
            reply_markup=reply_markup
        )
    else:
        await msg.reply_text('Пожалуйста, введите ваше ФИО:')
        return FULL_NAME

    # Set the bot's command menu to only show /start with an emoji
    await context.bot.set_my_commands([
        ('start', '🚀 Начать диалог'),
    ])

async def full_name(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    full_name = update.message.text.strip()
    telegram_id = update.effective_user.id
    username = update.effective_user.username

    logger.info("Registering user: ID=%s, Username=%s, Full Name=%s", telegram_id, username, full_name)

    # Проверка, что ФИО не пустое
    if not full_name:
        await update.message.reply_text('ФИО не может быть пустым. Пожалуйста, введите ваше ФИО:')
        return FULL_NAME

    user = User(telegram_id=telegram_id, username=username, full_name=full_name)
    try:
        session.add(user)
        session.commit()
        logger.info("User registered successfully: %s", user)
    except Exception as e:
        logger.error("Error registering user: %s", e)
        await update.message.reply_text('Произошла ошибка при регистрации. Попробуйте позже.')
        return ConversationHandler.END

    greeting = get_greeting()
    
    # Отправка приветственного сообщения вместе с клавиатурой
    keyboard = [
        [InlineKeyboardButton("Активные задачи", callback_data="active_tasks")],
        [InlineKeyboardButton("Уведомить о выполнении задачи", callback_data="notify_completion")],
       #[InlineKeyboardButton("Перенести задачу", callback_data="transfer_task")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(
        f"{greeting}, {user.full_name}! Регистрация завершена.",
        reply_markup=reply_markup
    )
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обработчик команды /cancel для выхода из диалога."""
    await update.message.reply_text(
        'Действие отменено.',
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Начать заново", callback_data="start")]
        ])
    )
    return ConversationHandler.END

async def start_again_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик кнопки начать заново."""
    await start(update, context)
    return ConversationHandler.END

def register_start_handlers(application):
    application.add_handler(CallbackQueryHandler(start_again_handler, pattern='^start$'))