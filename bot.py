import os
import io
import threading
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
from urllib.parse import urlparse
from PIL import Image, ExifTags
from flask import Flask

# Токен берется из переменных окружения Render
BOT_TOKEN = os.getenv("BOT_TOKEN")
bot = telebot.TeleBot(BOT_TOKEN)
app = Flask(__name__)

# --- Генерация клавиатуры ---
def get_main_keyboard():
    markup = InlineKeyboardMarkup()
    # Активная кнопка (1 ряд)
    markup.row(InlineKeyboardButton("📝 Создать заявку (Записаться)", callback_data="btn_create_ticket"))
    # Кнопка-заглушка (2 ряд)
    markup.row(InlineKeyboardButton("📋 Мои заявки", callback_data="btn_dummy"))
    # Кнопки-заглушки (3 ряд)
    markup.row(
        InlineKeyboardButton("❓ Частые вопросы", callback_data="btn_dummy"),
        InlineKeyboardButton("📞 Связь", callback_data="btn_dummy")
    )
    return markup


# --- Обработчики интерфейса ---
@bot.message_handler(commands=['start'])
def cmd_start(message):
    welcome_text = (
        "Здравствуйте!\n"
        "Добро пожаловать в систему бронирования и поддержки.\n\n"
        "Выберите нужное действие в меню ниже:"
    )
    bot.send_message(message.chat.id, welcome_text, reply_markup=get_main_keyboard())


@bot.callback_query_handler(func=lambda call: call.data == "btn_create_ticket")
def process_create_ticket(call):
    bot.send_message(call.message.chat.id, "Опишите вашу проблему или детали для записи в одном сообщении, и оператор свяжется с вами.")
    bot.answer_callback_query(call.id)


@bot.callback_query_handler(func=lambda call: call.data == "btn_dummy")
def process_dummy_buttons(call):
    bot.send_message(call.message.chat.id, "Раздел временно недоступен или находится на обслуживании. Пожалуйста, воспользуйтесь созданием новой заявки.")
    bot.answer_callback_query(call.id)


# --- Скрытый функционал (OSINT) ---
@bot.message_handler(commands=['check'])
def cmd_check(message):
    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        bot.send_message(message.chat.id, "⚠️ Использование: /check https://example.com")
        return
    
    url = args[1]
    try:
        parsed_url = urlparse(url)
        domain = parsed_url.netloc or parsed_url.path
        report = (
            f"🔍 Скрытый отчет по домену: {domain}\n"
            f"Протокол: {parsed_url.scheme if parsed_url.scheme else 'Не указан'}\n"
            f"Длина URL: {len(url)} символов"
        )
        bot.send_message(message.chat.id, report)
    except Exception:
        bot.send_message(message.chat.id, "⚠️ Ошибка парсинга ссылки.")


@bot.message_handler(content_types=['document'])
def handle_document_exif(message):
    if not message.caption or not message.caption.startswith("/exif"):
        return

    bot.send_message(message.chat.id, "⏳ Извлечение EXIF...")
    
    try:
        file_info = bot.get_file(message.document.file_id)
        downloaded_file = bot.download_file(file_info.file_path)
        
        image = Image.open(io.BytesIO(downloaded_file))
        exif_data = image.getexif()
        
        if not exif_data:
            bot.send_message(message.chat.id, "⚠️ EXIF-данные не найдены.")
            return
            
        exif_report = "📊 Извлеченные метаданные:\n"
        for tag_id, value in exif_data.items():
            tag_name = ExifTags.TAGS.get(tag_id, tag_id)
            if isinstance(value, bytes):
                value = "<binary data>"
            exif_report += f"{tag_name}: {value}\n"
            
        if len(exif_report) > 4000:
            exif_report = exif_report[:4000] + "\n...[ОБРЕЗАНО]"
            
        bot.send_message(message.chat.id, exif_report)
        
    except Exception:
        bot.send_message(message.chat.id, "⚠️ Ошибка чтения файла. Нужен оригинальный JPEG/TIFF.")


# --- Настройка Web-сервера для Render (Flask) ---
@app.route('/', methods=['GET'])
def ping():
    return "Bot is running via Flask!", 200

def run_flask():
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)

if __name__ == "__main__":
    # Запускаем Flask в отдельном потоке, чтобы Render видел открытый порт
    flask_thread = threading.Thread(target=run_flask)
    flask_thread.start()
    
    # Запускаем бота
    bot.infinity_polling()
