import telebot
from telebot import types
import os
import sqlite3
from datetime import datetime
import threading
import time

# 1. ПРОВЕРКА ТОКЕНА (Чтобы бот не запускался с пустым токеном)
BOT_TOKEN = os.environ.get('BOT_TOKEN')
if not BOT_TOKEN:
    raise ValueError("Ошибка: Не найден токен бота! Установите переменную окружения BOT_TOKEN")

SONGS_CHAT_ID = -1003703009385
CHANNEL_USERNAME = "@voiceinsideglxy"
TELEGRAM_CHANNEL = "https://t.me/voiceinsideglxy"

# ВАЖНО: Убедитесь, что этот ID точно совпадает с ID вашего канала. 
# Его можно узнать, переслав любой пост из канала боту @getidsbot или @userinfobot
CHANNEL_ID = -1001524100665  

PRODUCTS = {
    "ableton": {
        "name": "Ableton Live с нуля",
        "url": "https://boosty.to/voiceinsidegalaxy/posts/4e901d3e-d781-4cd2-be1a-b54e15704fb7?share=ios_post_link"
    },
    "mastering": {
        "name": "Мастеринг (мини-курс)",
        "url": "https://boosty.to/voiceinsidegalaxy/posts/ae2d6278-7ecb-4d5d-a1cb-e176c5ce8672?share=ios_post_link"
    },
    "drumkit": {
        "name": "City Pop Drum Kit",
        "url": "https://boosty.to/voiceinsidegalaxy/posts/ae713296-49c3-4a77-8d2e-c1acb50c52c4?share=ios_post_link"
    }
}

bot = telebot.TeleBot(BOT_TOKEN)
bot.remove_webhook()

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

# ==================== КЛАВИАТУРЫ ====================
def get_main_menu():
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(types.InlineKeyboardButton("Telegram канал", url=TELEGRAM_CHANNEL))
    markup.add(types.InlineKeyboardButton("Boosty", url="https://boosty.to/voiceinsidegalaxy?share=ios_blog_link"))
    markup.add(types.InlineKeyboardButton("Все ссылки", url="https://voiceinsidegalaxy.github.io/Link/"))
    markup.add(types.InlineKeyboardButton("Продукты", callback_data="show_products"))
    return markup

def get_products_menu():
    markup = types.InlineKeyboardMarkup(row_width=1)
    for key, product in PRODUCTS.items():
        markup.add(types.InlineKeyboardButton(product["name"], url=product["url"]))
    markup.add(types.InlineKeyboardButton("Назад", callback_data="back_to_main"))
    return markup

# ==================== КОМАНДЫ ====================
@bot.message_handler(commands=['start'])
def start(message):
    try:
        markup = get_main_menu()
        bot.send_message(
            message.chat.id,
            "Voice Inside Galaxy\n\nВыбери раздел:",
            reply_markup=markup
        )
    except Exception as e:
        print(f"Ошибка при ответе на /start: {e}")

# ==================== ПРОВЕРКА ПОДПИСКИ НА КАНАЛ (ГЛАВНОЕ ИСПРАВЛЕНИЕ) ====================
@bot.message_handler(
    func=lambda message: message.chat.id == SONGS_CHAT_ID,
    content_types=['text', 'audio', 'voice', 'document', 'video', 'video_note',
                   'photo', 'sticker', 'animation', 'contact', 'location',
                   'venue', 'poll', 'dice']
)
def check_channel_subscription(message):
    # 1. Игнорируем команды (чтобы не мешать другим ботам или админ-командам)
    if message.text and message.text.startswith('/'):
        return

    # 2. ГЛАВНОЕ: Если сообщение отправлено ОТ ИМЕНИ КАНАЛА
    if message.sender_chat:
        # Если ID канала-отправителя совпадает с вашим каналом — просто выходим
        if message.sender_chat.id == CHANNEL_ID:
            return
        # Если это пересылка из другого канала/группы — тоже игнорируем для безопасности
        return

    # 3. Если сообщение от обычного пользователя
    if message.from_user is None:
        return

    user_id = message.from_user.id
    
    # Игнорируем самого бота и системный аккаунт Telegram (777000)
    if user_id == bot.get_me().id or user_id == 777000:
        return

    username = message.from_user.username or f"user_{user_id}"

    try:
        # Проверяем статус пользователя в канале
        chat_member = bot.get_chat_member(CHANNEL_USERNAME, user_id)
        status = chat_member.status
        
        # Если пользователь подписан, админ или создатель — выходим, ничего не делаем
        if status in ['member', 'administrator', 'creator']:
            return
            
    except Exception as e:
        # Если произошла ошибка (например, пользователь заблокировал бота), 
        # мы просто выходим, чтобы не ломать работу бота
        return

    # 4. Если код дошел сюда — пользователь НЕ подписан. Выдаем предупреждение.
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

    users_to_remove = [] # Собираем ID для безопасного удаления

    for user_id, message_id in rows:
        if user_id == 777000:
            users_to_remove.append(user_id)
            continue

        try:
            chat_member = bot.get_chat_member(CHANNEL_USERNAME, user_id)
            status = chat_member.status
            
            if status in ['member', 'administrator', 'creator']:
                username = f"user_{user_id}"
                try:
                    user = bot.get_chat(user_id)
                    if user.username:
                        username = user.username
                except:
                    pass

                users_to_remove.append(user_id)

                try:
                    bot.send_message(
                        SONGS_CHAT_ID,
                        f"✅ @{username} подписался на канал",
                        reply_to_message_id=message_id
                    )
                except Exception:
                    # Если оригинальное сообщение было удалено, игнорируем ошибку
                    pass
        except Exception:
            pass

    # Удаляем подписавшихся из базы данных
    for uid in users_to_remove:
        cursor.execute("DELETE FROM warnings WHERE user_id = ?", (uid,))
        
    conn.commit()
    conn.close()

def run_periodic_check():
    while True:
        time.sleep(60) # Проверка раз в 60 секунд
        try:
            check_who_subscribed()
        except Exception as e:
            print(f"Ошибка в фоновой проверке: {e}")

# Запускаем фоновый поток проверки
threading.Thread(target=run_periodic_check, daemon=True).start()

# ==================== КОЛБЭКИ ====================
@bot.callback_query_handler(func=lambda call: True)
def callback(call):
    try:
        if call.data == "show_products":
            bot.edit_message_text(
                "Продукты и курсы\n\nВыбери:",
                call.message.chat.id,
                call.message.message_id,
                reply_markup=get_products_menu()
            )
        elif call.data == "back_to_main":
            bot.edit_message_text(
                "Voice Inside Galaxy\n\nВыбери раздел:",
                call.message.chat.id,
                call.message.message_id,
                reply_markup=get_main_menu()
            )
    except Exception as e:
        # Игнорируем ошибку "message is not modified", если пользователь быстро нажимает кнопки
        pass

if __name__ == "__main__":
    print("✅ Бот успешно запущен!")
    # interval=1 и timeout=20 предотвращают "падение" бота при временных проблемах с сетью
    bot.polling(none_stop=True, interval=1, timeout=20)
