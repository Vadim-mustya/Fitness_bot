import asyncio
import os

from aiogram import Bot, Dispatcher
from dotenv import load_dotenv, find_dotenv

from app.handlers.menu import router as menu_router
from app.handlers.test import router as test_router


load_dotenv(find_dotenv())

BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN не найден. Проверь файл .env")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# подключаем “модули” обработчиков
dp.include_router(menu_router)
dp.include_router(test_router)


async def main():
    print("🤖 Bot started and polling Telegram...")
    try:
        await dp.start_polling(bot)
    except KeyboardInterrupt:
        print("🛑 Bot stopped by user (Ctrl+C)")



if __name__ == "__main__":
    asyncio.run(main())
