import telebot
from telebot import types
import threading
from flask import Flask
import os
import requests
from PIL import Image
from PIL.ExifTags import TAGS
import io

# Берем данные из переменных окружения Render
TOKEN = os.getenv('8934264804:AAHCnozKVd_HICb1BiNgn7SpucQDLsn7t_w')
ADMIN_ID = os.getenv('ADMIN_ID') # Твой ID в телеграме

bot = telebot.TeleBot(TOKEN)
app = Flask(__name__)

# Заглушка для Render, чтобы он видел, что сервис жив
@app.route('/')
def index():
    return "OSINT Bot is running"

# Нейтральная статичная картинка, которая будет выводиться всегда
STATIC_IMAGE_URL = 'https://via.placeholder.com/600x400.png?text=System+Monitoring+Tool'

# Словарь для перевода кодов языка в флаги
FLAGS = {
    'ru': '🇷🇺', 'uk': '🇺🇦', 'en': '🇬🇧', 'zh': '🇨🇳', 'my': '🇲🇲', 
    'vi': '🇻🇳', 'th': '🇹🇭', 'km': '🇰🇭', 'lo': '🇱🇦', 'id': '🇮🇩'
}

# 1. ЛОВУШКА ЛОКАЛИ
@bot.message_handler(commands=['start'])
def handle_start(message):
    user_id = str(message.from_user.id)
    lang = message.from_user.language_code
    
    # Если зашел не админ, отправляем админу только флаг
    if user_id != ADMIN_ID:
        base_lang = lang[:2] if lang else ''
        flag = FLAGS.get(base_lang, f'🏳️ (Код: {lang})')
        try:
            bot.send_message(ADMIN_ID, flag)
        except Exception:
            pass
            
    # Отправляем ту самую одну конкретную картинку без текста
    bot.send_photo(message.chat.id, STATIC_IMAGE_URL, caption="System Monitor Active.")

# 2. АНАЛИЗ ФОТОГРАФИЙ (Реверс-поиск)
@bot.message_handler(content_types=['photo'])
def handle_photo(message):
    if str(message.from_user.id) != ADMIN_ID:
        return
        
    # Берем фото в лучшем качестве
    file_info = bot.get_file(message.photo[-1].file_id)
    file_url = f"https://api.telegram.org/file/bot{TOKEN}/{file_info.file_path}"
    
    # Формируем прямую ссылку на Google Lens
    lens_url = f"https://lens.google.com/uploadbyurl?url={file_url}"
    
    markup = types.InlineKeyboardMarkup()
    btn = types.InlineKeyboardButton("🔍 Искать в Google Lens", url=lens_url)
    markup.add(btn)
    
    bot.reply_to(message, "Фото получено. Нажми кнопку для реверс-поиска:", reply_markup=markup)

# 3. АНАЛИЗ ДОКУМЕНТОВ (EXIF-данные)
@bot.message_handler(content_types=['document'])
def handle_document(message):
    if str(message.from_user.id) != ADMIN_ID:
        return
        
    try:
        file_info = bot.get_file(message.document.file_id)
        downloaded_file = bot.download_file(file_info.file_path)
        
        # Пытаемся открыть как картинку для чтения EXIF
        image = Image.open(io.BytesIO(downloaded_file))
        exif_data = image.getexif()
        
        if not exif_data:
            bot.reply_to(message, "EXIF метаданные не найдены (возможно, стерты).")
            return
            
        report = "📎 **EXIF Данные:**\n\n"
        for tag_id in exif_data:
            tag = TAGS.get(tag_id, tag_id)
            data = exif_data.get(tag_id)
            
            # Фильтруем бинарные данные, чтобы не засорять чат
            if isinstance(data, bytes):
                continue
                
            report += f"**{tag}**: {data}\n"
            
        bot.reply_to(message, report, parse_mode='Markdown')
        
    except Exception as e:
        bot.reply_to(message, f"Ошибка при анализе файла (возможно, это не изображение).")

# Запуск бота в отдельном потоке
def run_bot():
    bot.infinity_polling()

if __name__ == "__main__":
    threading.Thread(target=run_bot).start()
    # Запускаем Flask-сервер на порту, который выдаст Render
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
  
