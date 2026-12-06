```python
import telebot
from telebot import types
import os
import sqlite3
from datetime import datetime
import threading
import time

BOT_TOKEN = os.environ.get('BOT_TOKEN')

SONGS_CHAT_ID = -1003703009385
CHANNEL_USERNAME = "@voiceinsideglxy"
TELEGRAM_CHANNEL = "https://t.me/voiceinsideglxy"

CHANNEL_ID = -1001524100665  # ID вашего канала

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
    markup = get_main_menu()
    bot.send_message(
        message.chat.id,
        "Voice Inside Galaxy\n\nВыбери раздел:",
        reply_markup=markup
    )

# ==================== ПРОВЕРКА ПОДПИСКИ НА КАНАЛ ====================
@bot.message_handler(
    func=lambda message: message.chat.id == SONGS_CHAT_ID and not (message.text and message.text.startswith('/')),
    content_types=['text', 'audio', 'voice', 'document', 'video', 'video_note',
                   'photo', 'sticker', 'animation', 'contact', 'location',
                   'venue', 'poll', 'dice']
)
def check_channel_subscription(message):
    # Игнорируем посты, отправленные от имени вашего канала
    if message.sender_chat is not None and message.sender_chat.id == CHANNEL_ID:
        return

    # Защита от служебного аккаунта Telegram (777000)
    if message.from_user is None or message.from_user.id == 777000:
        return

    user_id = message.from_user.id
    username = message.from_user.username or f"user_{user_id}"

    try:
        status = bot.get_chat_member(CHANNEL_USERNAME, user_id).status
        if status in ['member', 'administrator', 'creator']:
            return
    except:
        return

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

# ==================== ПРОВЕРКА КТО ПОДПИСАЛСЯ ====================
def check_who_subscribed():
    conn = sqlite3.connect("warnings.db")
    cursor = conn.cursor()
    cursor.execute("SELECT user_id, message_id FROM warnings")
    rows = cursor.fetchall()

    for user_id, message_id in rows:
        # Пропускаем служебный аккаунт Telegram
        if user_id == 777000:
            cursor.execute("DELETE FROM warnings WHERE user_id = ?", (777000,))
            continue

        try:
            status = bot.get_chat_member(CHANNEL_USERNAME, user_id).status
            if status in ['member', 'administrator', 'creator']:
                username = f"user_{user_id}"
                try:
                    user = bot.get_chat(user_id)
                    if user.username:
                        username = user.username
                except:
                    pass

                cursor.execute("DELETE FROM warnings WHERE user_id = ?", (user_id,))

                try:
                    bot.send_message(
                        SONGS_CHAT_ID,
                        f"@{username} подписался на канал",
                        reply_to_message_id=message_id
                    )
                except:
                    pass
        except:
            pass

    conn.commit()
    conn.close()

def run_periodic_check():
    while True:
        time.sleep(60)
        try:
            check_who_subscribed()
        except:
            pass

threading.Thread(target=run_periodic_check, daemon=True).start()

# ==================== КОЛБЭКИ ====================
@bot.callback_query_handler(func=lambda call: True)
def callback(call):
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

if __name__ == "__main__":
    print("Бот запущен!")
    bot.polling(none_stop=True)
```