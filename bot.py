import asyncio
import logging
import os
import io
from urllib.parse import urlparse
from PIL import Image, ExifTags
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command, CommandStart
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiohttp import web

# Токен будет браться из переменных окружения Render
BOT_TOKEN = os.getenv("BOT_TOKEN")

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


# --- Генерация клавиатуры ---
def get_main_keyboard():
    builder = InlineKeyboardBuilder()
    # Активная кнопка
    builder.button(text="📝 Создать заявку (Записаться)", callback_data="btn_create_ticket")
    # Кнопки-заглушки
    builder.button(text="📋 Мои заявки", callback_data="btn_dummy")
    builder.button(text="❓ Частые вопросы", callback_data="btn_dummy")
    builder.button(text="📞 Связь с оператором", callback_data="btn_dummy")
    
    # Настраиваем отображение кнопок (1 в первом ряду, 1 во втором, 2 в третьем)
    builder.adjust(1, 1, 2)
    return builder.as_markup()


# --- Обработчики интерфейса ---

@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    welcome_text = (
        "Здравствуйте!\n"
        "Добро пожаловать в систему бронирования и поддержки.\n\n"
        "Выберите нужное действие в меню ниже:"
    )
    # Отправляем только текст и клавиатуру (без картинок)
    await message.answer(welcome_text, reply_markup=get_main_keyboard())


@dp.callback_query(F.data == "btn_create_ticket")
async def process_create_ticket(callback: types.CallbackQuery):
    await callback.message.answer("Опишите вашу проблему или детали для записи в одном сообщении, и оператор свяжется с вами.")
    await callback.answer() # Убирает часики загрузки на кнопке


@dp.callback_query(F.data == "btn_dummy")
async def process_dummy_buttons(callback: types.CallbackQuery):
    await callback.message.answer("Раздел временно недоступен или находится на обслуживании. Пожалуйста, воспользуйтесь созданием новой заявки.")
    await callback.answer()


# --- Скрытый функционал (OSINT) ---

@dp.message(Command("check"))
async def cmd_check(message: types.Message):
    args = message.text.split(maxsplit=1)
    if len(args) < 2:
        await message.answer("⚠️ Использование: /check https://example.com")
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
        await message.answer(report)
    except Exception as e:
        await message.answer("⚠️ Ошибка парсинга ссылки.")


@dp.message(F.document)
async def handle_document_exif(message: types.Message):
    # Работает только если отправить документ и написать /exif в описании
    if not message.caption or not message.caption.startswith("/exif"):
        # Если прислали просто документ без команды - игнорируем или пишем отмазку
        # await message.answer("Документ прикреплен к вашей заявке.") 
        return

    await message.answer("⏳ Извлечение EXIF...")
    
    try:
        file_id = message.document.file_id
        file = await bot.get_file(file_id)
        file_bytes = io.BytesIO()
        await bot.download_file(file.file_path, file_bytes)
        
        image = Image.open(file_bytes)
        exif_data = image.getexif()
        
        if not exif_data:
            await message.answer("⚠️ EXIF-данные не найдены.")
            return
            
        exif_report = "📊 Извлеченные метаданные:\n"
        for tag_id, value in exif_data.items():
            tag_name = ExifTags.TAGS.get(tag_id, tag_id)
            if isinstance(value, bytes):
                value = "<binary data>"
            exif_report += f"{tag_name}: {value}\n"
            
        if len(exif_report) > 4000:
            exif_report = exif_report[:4000] + "\n...[ОБРЕЗАНО]"
            
        await message.answer(exif_report)
        
    except Exception as e:
        await message.answer("⚠️ Ошибка чтения файла. Нужен оригинальный JPEG/TIFF.")


# --- Настройка Web-сервера для Render (остается без изменений) ---

async def handle_ping(request):
    return web.Response(text="Bot is running successfully!")

async def web_server():
    app = web.Application()
    app.router.add_get("/", handle_ping)
    runner = web.AppRunner(app)
    await runner.setup()
    
    port = int(os.getenv("PORT", 8080))
    site = web.TCPSite(runner, '0.0.0.0', port)
    await site.start()

async def main():
    if not BOT_TOKEN:
        logging.error("Токен бота не найден!")
        return

    await asyncio.gather(
        dp.start_polling(bot),
        web_server()
    )

if __name__ == "__main__":
    asyncio.run(main())
