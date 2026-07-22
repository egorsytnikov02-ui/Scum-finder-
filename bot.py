import os
import threading
import io
from flask import Flask
import telebot
from telebot import types
from PIL import Image
from PIL.ExifTags import TAGS

# Получаем переменные окружения из Render
TOKEN = os.getenv('BOT_TOKEN')
ADMIN_ID = os.getenv('ADMIN_ID')

if not TOKEN:
    raise ValueError("❌ Ошибка: Переменная окружения BOT_TOKEN не найдена!")

bot = telebot.TeleBot(TOKEN)
app = Flask(__name__)

# Заглушка для веб-сервера Render (чтобы сервис не засыпал)
@app.route('/')
def index():
    return "OSINT Bot is running and active!"

# Стабильная прямая ссылка на нейтральную картинку
STATIC_IMAGE_URL = 'https://raw.githubusercontent.com/github/explore/80688e429a7d4ef2fca1e82350fe8e3517d3494d/topics/python/python.png'

# Словарь для перевода кодов языка в флаги
FLAGS = {
    'ru': '🇷🇺', 'uk': '🇺🇦', 'en': '🇬🇧', 'zh': '🇨🇳', 'my': '🇲🇲', 
    'vi': '🇻🇳', 'th': '🇹🇭', 'km': '🇰🇭', 'lo': '🇱🇦', 'id': '🇮🇩'
}

# 1. ЛОВУШКА ЛОКАЛИ (Команда /start)
@bot.message_handler(commands=['start'])
def handle_start(message):
    user_id = str(message.from_user.id)
    lang = message.from_user.language_code
    
    # Если зашел не админ, отправляем админу флаг устройства
    if ADMIN_ID and user_id != str(ADMIN_ID):
        base_lang = lang[:2] if lang else ''
        flag = FLAGS.get(base_lang, f'🏳️ (Код: {lang})')
        try:
            bot.send_message(ADMIN_ID, f"🎯 Сработала ловушка!\nЯзыковой код: {flag}\nTelegram ID: {user_id}")
        except Exception:
            pass
    elif ADMIN_ID and user_id == str(ADMIN_ID):
        try:
            bot.send_message(ADMIN_ID, f"👑 Привет, босс! Твой ID ({user_id}) успешно подтвержден.")
        except Exception:
            pass

    # Отправка приветствия (с защитой от сбоя ссылки)
    try:
        bot.send_photo(message.chat.id, STATIC_IMAGE_URL, caption="🛡️ System Monitor Active.")
    except Exception:
        bot.send_message(message.chat.id, "🛡️ System Monitor Active.")

# 2. АНАЛИЗ ФОТОГРАФИЙ (Реверс-поиск через Google Lens)
@bot.message_handler(content_types=['photo'])
def handle_photo(message):
    user_id = str(message.from_user.id)
    
    # Проверка админа с подсказкой твоего реального ID при несовпадении
    if ADMIN_ID and user_id != str(ADMIN_ID):
        bot.reply_to(message, f"⛔ Доступ ограничен.\nТвой текущий ID: `{user_id}`\nВ настройках Render указан: `{ADMIN_ID}`", parse_mode='Markdown')
        return
        
    try:
        file_info = bot.get_file(message.photo[-1].file_id)
        file_url = f"https://api.telegram.org/file/bot{TOKEN}/{file_info.file_path}"
        
        lens_url = f"https://lens.google.com/uploadbyurl?url={file_url}"
        
        markup = types.InlineKeyboardMarkup()
        btn = types.InlineKeyboardButton("🔍 Искать в Google Lens", url=lens_url)
        markup.add(btn)
        
        bot.reply_to(message, "📸 Фото получено! Нажми кнопку для реверс-поиска:", reply_markup=markup)
    except Exception as e:
        bot.reply_to(message, f"⚠️ Ошибка при обработке фото: {e}")

# 3. АНАЛИЗ ДОКУМЕНТОВ (EXIF-данные)
@bot.message_handler(content_types=['document'])
def handle_document(message):
    user_id = str(message.from_user.id)
    
    if ADMIN_ID and user_id != str(ADMIN_ID):
        bot.reply_to(message, f"⛔ Доступ ограничен. Твой ID: {user_id}")
        return
        
    try:
        file_info = bot.get_file(message.document.file_id)
        downloaded_file = bot.download_file(file_info.file_path)
        
        image = Image.open(io.BytesIO(downloaded_file))
        exif_data = image.getexif()
        
        if not exif_data:
            bot.reply_to(message, "📎 EXIF метаданные не найдены (возможно, стерты).")
            return
            
        report = "📎 **EXIF Данные файла:**\n\n"
        for tag_id in exif_data:
            tag = TAGS.get(tag_id, tag_id)
            data = exif_data.get(tag_id)
            if isinstance(data, bytes):
                continue
            report += f"**{tag}**: {data}\n"
            
        bot.reply_to(message, report, parse_mode='Markdown')
    except Exception:
        bot.reply_to(message, "⚠️ Не удалось прочитать EXIF (возможно, файл не является изображением).")

def run_bot():
    # Сбрасываем зависшие вебхуки, чтобы избежать конфликта 409
    try:
        bot.remove_webhook()
    except Exception:
        pass
    
    bot.infinity_polling(none_stop=True, interval=0)

if __name__ == "__main__":
    # Запускаем бота в отдельном потоке
    threading.Thread(target=run_bot, daemon=True).start()
    
    # Запускаем Flask-сервер на порту Render
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
        
