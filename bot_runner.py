#!/usr/bin/env python3
"""
Telegram-бот для запуска script.py из Telegram.
Позволяет генерировать ботов через команды в Telegram.
"""

import os
import sys
import asyncio
import subprocess
from pathlib import Path
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message

# Загружаем переменные окружения
load_dotenv()

# Токен бота из переменной окружения
BOT_TOKEN = os.getenv('BOT_RUNNER_TOKEN')

if not BOT_TOKEN:
    print("Ошибка: не найден BOT_RUNNER_TOKEN в переменных окружения")
    sys.exit(1)

# Инициализация бота и диспетчера
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# Путь к script.py
SCRIPT_PATH = Path(__file__).parent / "script.py"


async def run_script(description: str, output_file: str = "generated_bot.py") -> tuple[bool, str]:
    """
    Запускает script.py с указанным описанием.
    
    Args:
        description: Описание бота для генерации
        output_file: Имя выходного файла
        
    Returns:
        Кортеж (успех, сообщение)
    """
    try:
        # Формируем команду
        cmd = [sys.executable, str(SCRIPT_PATH), description, output_file]
        
        # Запускаем процесс
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=Path(__file__).parent
        )
        
        # Ждем завершения и получаем вывод
        stdout, stderr = await process.communicate()
        
        output = stdout.decode('utf-8', errors='ignore')
        error_output = stderr.decode('utf-8', errors='ignore')
        
        if process.returncode == 0:
            # Успешное выполнение
            return True, f"✅ Бот успешно сгенерирован!\n\n📁 Файл: {output_file}\n\n{output[-500:]}"  # Последние 500 символов
        else:
            # Ошибка выполнения
            error_msg = error_output if error_output else output
            return False, f"❌ Ошибка при генерации бота:\n\n{error_msg[-1000:]}"  # Последние 1000 символов
            
    except Exception as e:
        return False, f"❌ Исключение при запуске скрипта: {str(e)}"


@dp.message(Command("start"))
async def cmd_start(message: Message):
    """Обработчик команды /start"""
    await message.answer(
        "🤖 Привет! Я бот для генерации Telegram-ботов.\n\n"
        "📝 Использование:\n"
        "/generate <описание бота> - сгенерировать бота\n"
        "/generate_custom <описание> <имя_файла.py> - сгенерировать бота с указанным именем файла\n\n"
        "Пример:\n"
        "/generate Бот для отправки случайных мемов"
    )


@dp.message(Command("generate"))
async def cmd_generate(message: Message):
    """Обработчик команды /generate"""
    # Получаем описание из команды
    command_text = message.text or ""
    parts = command_text.split(maxsplit=1)
    
    if len(parts) < 2:
        await message.answer(
            "❌ Укажите описание бота!\n\n"
            "Пример: /generate Бот для отправки случайных мемов"
        )
        return
    
    description = parts[1]
    
    # Отправляем сообщение о начале генерации
    status_msg = await message.answer("⏳ Генерация бота... Это может занять некоторое время.")
    
    # Запускаем генерацию
    success, result_msg = await run_script(description)
    
    # Обновляем сообщение с результатом
    try:
        await status_msg.edit_text(result_msg)
    except Exception as e:
        # Если не удалось отредактировать (например, сообщение слишком длинное), отправляем новое
        await message.answer(result_msg[:4096])  # Ограничение Telegram


@dp.message(Command("generate_custom"))
async def cmd_generate_custom(message: Message):
    """Обработчик команды /generate_custom"""
    # Получаем описание и имя файла из команды
    command_text = message.text or ""
    parts = command_text.split(maxsplit=2)
    
    if len(parts) < 3:
        await message.answer(
            "❌ Укажите описание бота и имя файла!\n\n"
            "Пример: /generate_custom Бот для мемов my_meme_bot.py"
        )
        return
    
    description = parts[1]
    output_file = parts[2]
    
    # Проверяем расширение файла
    if not output_file.endswith('.py'):
        output_file += '.py'
    
    # Отправляем сообщение о начале генерации
    status_msg = await message.answer(f"⏳ Генерация бота в файл {output_file}... Это может занять некоторое время.")
    
    # Запускаем генерацию
    success, result_msg = await run_script(description, output_file)
    
    # Обновляем сообщение с результатом
    try:
        await status_msg.edit_text(result_msg)
    except Exception as e:
        # Если не удалось отредактировать, отправляем новое
        await message.answer(result_msg[:4096])


@dp.message(Command("help"))
async def cmd_help(message: Message):
    """Обработчик команды /help"""
    await message.answer(
        "📚 Справка по командам:\n\n"
        "/start - Начать работу с ботом\n"
        "/generate <описание> - Сгенерировать бота (файл: generated_bot.py)\n"
        "/generate_custom <описание> <файл.py> - Сгенерировать бота с указанным именем файла\n"
        "/help - Показать эту справку\n\n"
        "💡 Примеры:\n"
        "/generate Бот для отправки случайных мемов\n"
        "/generate_custom Бот-калькулятор calculator_bot.py"
    )


@dp.message(F.text)
async def handle_text(message: Message):
    """Обработчик текстовых сообщений"""
    await message.answer(
        "❓ Не понимаю эту команду.\n\n"
        "Используйте /help для просмотра доступных команд."
    )


async def main():
    """Главная функция для запуска бота"""
    print("🤖 Запуск бота для генерации ботов...")
    print(f"📁 Скрипт: {SCRIPT_PATH}")
    
    # Проверяем наличие script.py
    if not SCRIPT_PATH.exists():
        print(f"❌ Ошибка: файл {SCRIPT_PATH} не найден!")
        sys.exit(1)
    
    # Запускаем бота
    await dp.start_polling(bot, skip_updates=True)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Бот остановлен")
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()

