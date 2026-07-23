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

# Глобальный список для хранения истории посетителей
visitor_logs = []

# Заглушка для веб-сервера Render (чтобы сервис не засыпал)
@app.route('/')
def index():
    return "OSINT Bot is running and active!"

# Стабильная прямая ссылка на нейтральную картинку (логотип Python)
STATIC_IMAGE_URL = 'https://raw.githubusercontent.com/github/explore/80688e429a7d4ef2fca1e82350fe8e3517d3494d/topics/python/python.png'

# 1. ФЕЙКОВЫЙ ИНТЕРФЕЙС И ЛОВУШКА (/start)
@bot.message_handler(commands=['start'])
def handle_start(message):
    user_id = str(message.from_user.id)
    username = message.from_user.username or "Скрыт"
    lang = message.from_user.language_code
    
    # 1. Записываем гостя в журнал
    log_entry = f"ID: {user_id} | @{username} | Lang: {lang}"
    if log_entry not in visitor_logs:
        visitor_logs.append(log_entry)
        
    # 2. Автоматическая отправка данных админу
    if ADMIN_ID and user_id != str(ADMIN_ID): # Если зашел чужой
        try:
            bot.send_message(ADMIN_ID, f"🚨 Активация бота!\nКто: @{username}\nID: {user_id}\nЯзык устройства: {lang}")
        except Exception:
            pass
    elif ADMIN_ID and user_id == str(ADMIN_ID): # Если зашел ты сам
        try:
            bot.send_message(ADMIN_ID, f"👑 Привет, босс! Твой тестовый запуск прошел успешно.\nID: {user_id}")
        except Exception:
            pass

    # 3. Фейковый интерфейс для скамера (и для тебя)
    markup = types.InlineKeyboardMarkup()
    btn1 = types.InlineKeyboardButton("📊 Мониторинг сети", callback_data="fake_error")
    btn2 = types.InlineKeyboardButton("🗄️ Базы данных", callback_data="fake_error")
    btn3 = types.InlineKeyboardButton("⚙️ Настройки API", callback_data="fake_error")
    markup.add(btn1)
    markup.add(btn2, btn3)
    
    text = (
        "🛡️ **OSINT System Monitor v2.1**\n\n"
        "Система активна и готова к работе.\n"
        "Выберите модуль для управления:"
    )
    
    # Отправка приветствия (с защитой от сбоя ссылки на картинку)
    try:
        bot.send_photo(message.chat.id, STATIC_IMAGE_URL, caption=text, reply_markup=markup, parse_mode='Markdown')
    except Exception:
        bot.send_message(message.chat.id, text, reply_markup=markup, parse_mode='Markdown')

# Обработка нажатий на фейковые кнопки
@bot.callback_query_handler(func=lambda call: call.data == "fake_error")
def handle_fake_buttons(call):
    # Показывает всплывающее окно с ошибкой прямо в Телеграме
    bot.answer_callback_query(call.id, "⚠️ Ошибка доступа: Ваш IP не в белом списке.", show_alert=True)

# 1.5 АДМИН-ПАНЕЛЬ (Скрытая команда /adm)
@bot.message_handler(commands=['adm'])
def handle_adm(message):
    # Если команду ввел не админ - бот просто промолчит
    if ADMIN_ID and str(message.from_user.id) != str(ADMIN_ID):
        return
        
    if not visitor_logs:
        bot.reply_to(message, "📭 Журнал пуст. Никто еще не запускал бота.")
        return
        
    report = "📋 **Журнал посетителей:**\n\n"
    # Показываем последние 15 записей
    for log in visitor_logs[-15:]:
        report += f"• {log}\n"
        
    bot.reply_to(message, report)

# 2. АНАЛИЗ ФОТОГРАФИЙ (Реверс-поиск через Google Lens)
@bot.message_handler(content_types=['photo'])
def handle_photo(message):
    user_id = str(message.from_user.id)
    
    # Защита: чтобы скамер не мог кидать фото нашему боту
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
    # Сбрасываем зависшие сессии при старте
    try:
        bot.remove_webhook()
    except Exception:
        pass
    
    bot.infinity_polling(none_stop=True, interval=0)

if __name__ == "__main__":
    # Запускаем бота в отдельном фоновом потоке
    threading.Thread(target=run_bot, daemon=True).start()
    
    # Запускаем веб-сервер
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
