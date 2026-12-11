import telebot
from telebot import types
import os
import sqlite3
from datetime import datetime
import threading
import time

# 1. ПРОВЕРКА ТОКЕНА
BOT_TOKEN = os.environ.get('BOT_TOKEN')
if not BOT_TOKEN:
    raise ValueError("Ошибка: Не найден токен бота! Установите переменную окружения BOT_TOKEN")

SONGS_CHAT_ID = -1003703009385
CHANNEL_USERNAME = "@voiceinsideglxy"
CHANNEL_ID = -1001524100665

bot = telebot.TeleBot(BOT_TOKEN)
bot.remove_webhook()

# Кешируем ID бота один раз, чтобы не дёргать API на каждое сообщение
BOT_ID = bot.get_me().id

# ==================== БАЗА ДАННЫХ ПРЕДУПРЕЖДЕНИЙ ====================
def init_warnings_db():
    conn = sqlite3.connect("warnings.db")
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS warnings (
            user_id INTEGER PRIMARY KEY,
            message_id INTEGER,
            warned_at TEXT
        )
    """)
    conn.commit()
    conn.close()

init_warnings_db()

# ==================== КОМАНДЫ ====================
@bot.message_handler(commands=['start'])
def start(message):
    try:
        markup = types.InlineKeyboardMarkup()
        
        # Кнопка для открытия мини-приложения (VIG Market)
        markup.add(types.InlineKeyboardButton(
            text="Открыть VIG Market", 
            url="https://t.me/voiceinsidegalaxy_bot/vigmarket"
        ))
        
        bot.send_message(
            message.chat.id,
            "Voice Inside Galaxy\n\nНажмите кнопку ниже, чтобы открыть VIG Market:",
            reply_markup=markup
        )
    except Exception as e:
        print(f"Ошибка при ответе на /start: {e}")

# ==================== ПРОВЕРКА ПОДПИСКИ НА КАНАЛ ====================
@bot.message_handler(
    func=lambda message: message.chat.id == SONGS_CHAT_ID,
    content_types=['text', 'audio', 'voice', 'document', 'video', 'video_note',
                   'photo', 'sticker', 'animation', 'contact', 'location',
                   'venue', 'poll', 'dice']
)
def check_channel_subscription(message):
    if message.text and message.text.startswith('/'):
        return

    if message.sender_chat:
        return

    if message.from_user is None:
        return

    user_id = message.from_user.id

    if user_id == BOT_ID or user_id == 777000:
        return

    username = message.from_user.username or f"user_{user_id}"

    try:
        chat_member = bot.get_chat_member(CHANNEL_USERNAME, user_id)
        status = chat_member.status

        if status in ['member', 'administrator', 'creator']:
            return
        if status == 'restricted' and getattr(chat_member, 'is_member', False):
            return
    except Exception:
        return

    # Не спамим: если уже предупреждали — выходим
    try:
        conn = sqlite3.connect("warnings.db")
        cursor = conn.cursor()
        cursor.execute("SELECT 1 FROM warnings WHERE user_id = ?", (user_id,))
        already = cursor.fetchone()
        conn.close()
        if already:
            return
    except Exception as e:
        print(f"Ошибка проверки БД: {e}")

    try:
        sent = bot.reply_to(
            message,
            f"@{username}, вы не подписаны на {CHANNEL_USERNAME}"
        )

        conn = sqlite3.connect("warnings.db")
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO warnings (user_id, message_id, warned_at)
            VALUES (?, ?, ?)
        """, (user_id, sent.message_id, datetime.now().isoformat()))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Ошибка при отправке предупреждения: {e}")

# ==================== ПРОВЕРКА КТО ПОДПИСАЛСЯ ====================
def check_who_subscribed():
    conn = sqlite3.connect("warnings.db")
    cursor = conn.cursor()
    cursor.execute("SELECT user_id, message_id FROM warnings")
    rows = cursor.fetchall()

    users_to_remove = []

    for user_id, message_id in rows:
        if user_id == 777000:
            users_to_remove.append(user_id)
            continue

        try:
            chat_member = bot.get_chat_member(CHANNEL_USERNAME, user_id)
            status = chat_member.status

            is_subscribed = status in ['member', 'administrator', 'creator']
            if status == 'restricted' and getattr(chat_member, 'is_member', False):
                is_subscribed = True

            if is_subscribed:
                username = f"user_{user_id}"
                try:
                    user = bot.get_chat(user_id)
                    if user.username:
                        username = user.username
                except Exception:
                    pass

                users_to_remove.append(user_id)

                try:
                    bot.send_message(
                        SONGS_CHAT_ID,
                        f"@{username} подписался на канал",
                        reply_to_message_id=message_id
                    )
                except Exception:
                    pass
        except Exception as e:
            print(f"Ошибка проверки подписки {user_id}: {e}")

        time.sleep(0.1)  # антифлуд

    for uid in users_to_remove:
        cursor.execute("DELETE FROM warnings WHERE user_id = ?", (uid,))

    conn.commit()
    conn.close()

def run_periodic_check():
    while True:
        time.sleep(60)
        try:
            check_who_subscribed()
        except Exception as e:
            print(f"Ошибка в фоновой проверке: {e}")

threading.Thread(target=run_periodic_check, daemon=True).start()

if __name__ == "__main__":
    print("Бот успешно запущен!")
    bot.polling(none_stop=True, interval=1, timeout=20)
