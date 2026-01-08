#!/usr/bin/env python3
"""
Скрипт для автоматической генерации Telegram-ботов на основе текстового описания.
Использует GPTunnel (gpt-5-codex-mini) через langchain-openai для анализа и генерации кода.
"""

import os
import sys
import json
import ast
import logging
from typing import Dict, Any
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv

# Загружаем переменные окружения из .env файла
load_dotenv()

from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)


class BotGenerator:
    """Класс для генерации Telegram-ботов через цепочку LLM."""
    
    def __init__(self, api_key: str = None):
        """
        Инициализация генератора.
        
        Args:
            api_key: API ключ для GPTunnel
        """
        self.llm = ChatOpenAI(
            api_key=api_key,
            base_url="https://gptunnel.ru/v1/",
            model="gpt-4o",
            temperature=0.3
        )
        self.output_parser = StrOutputParser()
        
    def create_analysis_chain(self):
        """Создает цепочку для анализа задания и создания технической спецификации."""
        prompt = ChatPromptTemplate.from_messages([
            ("system", """You are a technical analyst. Analyze the Telegram bot description and create a technical specification in JSON format.

Response format (strictly JSON):
{{
    "commands": ["list", "of", "bot", "commands"],
    "handlers": ["list", "of", "event", "handlers"],
    "response_format": "response format description",
    "database_needed": true/false,
    "additional_dependencies": ["list", "of", "additional", "libraries"]
}}

Be specific and detailed."""),
            ("human", "Bot description: {description}")
        ])
        
        return prompt | self.llm | self.output_parser
    
    def create_tools_chain(self):
        """Создает цепочку для выбора стэка технологий."""
        prompt = ChatPromptTemplate.from_messages([
            ("system", """You are a software architect. Based on the technical specification, choose the optimal technology stack.

Response format (strictly JSON):
{{
    "database": "database name or null",
    "orm": "ORM name or null",
    "cache": "cache name or null",
    "external_apis": ["list", "of", "external", "APIs"],
    "additional_libraries": ["list", "of", "additional", "libraries"]
}}

Use only standard and popular Python libraries."""),
            ("human", "Technical specification: {specification}")
        ])
        
        return prompt | self.llm | self.output_parser
    
    def create_structure_chain(self):
        """Создает цепочку для формирования структуры проекта."""
        prompt = ChatPromptTemplate.from_messages([
            ("system", """You are a developer. Based on the specification and stack, create the project structure.

IMPORTANT: The bot must be in ONE file. All functions, handlers, and logic must be in one Python file.

Response format (strictly JSON):
{{
    "files": [
        {{"name": "filename.py", "description": "purpose description"}},
        ...
    ],
    "main_file": "main_filename.py",
    "entry_point": "entry_function",
    "structure_description": "text description of structure"
}}

Structure should be logical. All bot components must be in one file."""),
            ("human", "Specification: {specification}\n\nStack: {stack}")
        ])
        
        return prompt | self.llm | self.output_parser
    
    def create_code_chain(self):
        """Создает цепочку для генерации кода бота."""
        prompt = ChatPromptTemplate.from_messages([
            ("system", """You are an experienced Python developer. Generate complete working code for a Telegram bot using aiogram.

CRITICALLY IMPORTANT REQUIREMENTS:
1. Use aiogram 3.x (latest stable version)
2. All handlers must be async def
3. Token is loaded using load_dotenv and read from BOT_TOKEN environment variable: from dotenv import load_dotenv; load_dotenv(); TOKEN = os.getenv("BOT_TOKEN")
4. Initialization: bot = Bot(token=TOKEN), dp = Dispatcher()
5. Use decorators: @dp.message(Command("command")) for commands
6. Imports: from aiogram import Bot, Dispatcher; from aiogram.filters import Command; from aiogram.types import Message
7. Launch: async def main(): await dp.start_polling(bot, skip_updates=True); if __name__ == '__main__': asyncio.run(main())
8. EVERYTHING MUST BE IN ONE FILE. DO NOT create separate files for handlers. All functions, handlers, and logic must be in one file.
9. Code must be fully working, WITHOUT stubs, placeholder links
10. Add all necessary imports (including asyncio, aiohttp/requests if needed for requests)
11. Add error handling (try/except for API requests)
12. MANDATORY add /start command handler that outputs greeting and DETAILED instructions for bot usage (list of available commands). BOT INTERFACE MUST BE IN RUSSIAN LANGUAGE.
13. DO NOT use old aiogram 2.x syntax (executor, Dispatcher(bot), commands=['start'])
14. DO NOT add markdown markup, explanations or comments outside the code - only clean Python code
15. BOT DOCSTRINGS AND COMMENTS IN CODE MUST BE IN RUSSIAN LANGUAGE, but interface messages should be user-friendly.

Format: ONLY clean Python code, ready to run, WITHOUT markdown blocks, WITHOUT explanations before code."""),
            ("human", """Specification: {specification}
Stack: {stack}
Structure: {structure}

Generate complete code for file {filename}. Code must be working and runnable without modifications.""")
        ])
        
        return prompt | self.llm | self.output_parser
    
    def create_review_chain(self):
        """Создает цепочку для проверки кода."""
        prompt = ChatPromptTemplate.from_messages([
            ("system", """You are a code reviewer. Check Python code for:
1. Syntax errors
2. Correct launch structure
3. Correct imports
4. Compliance with requirements (aiogram 3.x, async def, BOT_TOKEN)
5. All code in one file (no imports from other project files like from command_handlers import ...)
6. Absence of stubs (pass, placeholder URLs like example.com, placeholder.com) and presence of /start handler with instructions
7. Use of real APIs or real data instead of fake ones

Response format (strictly JSON):
{{
    "is_valid": true/false,
    "errors": ["list", "of", "errors"],
    "warnings": ["list", "of", "warnings"],
    "fixed_code": "fixed code (if there were errors)"
}}

If code is valid, fixed_code should be empty string."""),
            ("human", "Check the following code:\n\n{code}")
        ])
        
        return prompt | self.llm | self.output_parser
    
    def parse_json_response(self, response: str) -> Dict[str, Any]:
        """Парсит JSON ответ от LLM, извлекая JSON из markdown если нужно."""
        response = response.strip()
        
        # Удаляем markdown код блоки если есть
        if response.startswith("```"):
            lines = response.split("\n")
            lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            response = "\n".join(lines)
        
        # Ищем JSON в тексте
        start_idx = response.find("{")
        end_idx = response.rfind("}") + 1
        
        if start_idx != -1 and end_idx > start_idx:
            json_str = response[start_idx:end_idx]
            try:
                return json.loads(json_str)
            except json.JSONDecodeError:
                pass
        
        return {"raw": response}
    
    def clean_markdown_code(self, code: str) -> str:
        """Очищает код от markdown разметки и лишнего текста."""
        code = code.strip()

        # Если код обернут в markdown блоки
        if "```" in code:
            # Ищем первое вхождение ```python или просто ```
            start_marker = "```python"
            start_idx = code.find(start_marker)
            if start_idx == -1:
                start_marker = "```"
                start_idx = code.find(start_marker)

            if start_idx != -1:
                # Ищем закрывающий ``` после открывающего
                end_idx = code.find("```", start_idx + len(start_marker))
                if end_idx != -1:
                    code = code[start_idx + len(start_marker):end_idx]

        # Дополнительная очистка от пояснений до и после кода, если markdown не было
        lines = code.split('\n')
        cleaned_lines = []

        # Пропускаем пустые строки и текст до первого импорта или комментария
        code_started = False
        for line in lines:
            stripped = line.strip()
            if not code_started:
                if (stripped.startswith('import ') or
                    stripped.startswith('from ') or
                    stripped.startswith('#') or
                    stripped.startswith('def ') or
                    stripped.startswith('class ')):
                    code_started = True
                    cleaned_lines.append(line)
            else:
                cleaned_lines.append(line)

        # Обрезаем мусор в конце (после if __name__)
        # Ищем последнюю строку, похожую на код
        final_code = []
        for line in reversed(cleaned_lines):
            stripped = line.strip()
            # Если строка пустая - пропускаем пока не найдем код
            if not final_code and not stripped:
                continue
            final_code.insert(0, line)

        return '\n'.join(final_code).strip()
    
    def check_syntax(self, code: str) -> tuple[bool, list]:
        """Проверяет синтаксис Python кода."""
        errors = []
        try:
            ast.parse(code)
            return True, errors
        except SyntaxError as e:
            errors.append(f"Строка {e.lineno}: {e.msg}")
            return False, errors
        except Exception as e:
            errors.append(str(e))
            return False, errors
    
    def generate_bot(self, description: str, output_file: str = "generated_bot.py") -> str:
        """
        Генерирует код Telegram-бота на основе описания.
        
        Args:
            description: Текстовое описание бота
            output_file: Имя выходного файла
            
        Returns:
            Путь к созданному файлу
        """
        logger.info(f"Генерация бота: {description[:50]}...")
        
        # Шаг 1: Анализ задания
        logger.info("[1/5] Анализ задания...")
        analysis_chain = self.create_analysis_chain()
        spec_response = analysis_chain.invoke({"description": description})
        specification = self.parse_json_response(spec_response)
        commands_count = len(specification.get('commands', []))
        logger.info(f"[1/5] ✓ Спецификация: {commands_count} команд")
        
        # Шаг 2: Выбор стэка
        logger.info("[2/5] Выбор стэка технологий...")
        tools_chain = self.create_tools_chain()
        stack_response = tools_chain.invoke({"specification": json.dumps(specification, ensure_ascii=False)})
        stack = self.parse_json_response(stack_response)
        logger.info("[2/5] ✓ Стэк выбран")
        
        # Шаг 3: Формирование структуры
        logger.info("[3/5] Формирование структуры проекта...")
        structure_chain = self.create_structure_chain()
        structure_response = structure_chain.invoke({
            "specification": json.dumps(specification, ensure_ascii=False),
            "stack": json.dumps(stack, ensure_ascii=False)
        })
        structure = self.parse_json_response(structure_response)
        files_count = len(structure.get('files', []))
        logger.info(f"[3/5] ✓ Структура: {files_count} файлов")
        
        # Шаг 4: Генерация кода
        logger.info("[4/5] Генерация кода...")
        code_chain = self.create_code_chain()
        code = code_chain.invoke({
            "specification": json.dumps(specification, ensure_ascii=False),
            "stack": json.dumps(stack, ensure_ascii=False),
            "structure": json.dumps(structure, ensure_ascii=False),
            "filename": output_file
        })
        
        # Очистка кода от markdown разметки
        code = self.clean_markdown_code(code)
        code_lines = len(code.split('\n'))
        logger.info(f"[4/5] ✓ Код: {code_lines} строк")
        
        # Шаг 5: Проверка кода
        logger.info("[5/5] Проверка кода...")
        is_valid, syntax_errors = self.check_syntax(code)
        
        if not is_valid:
            logger.warning(f"[5/5] Найдены ошибки, исправление...")
            review_chain = self.create_review_chain()
            review_response = review_chain.invoke({"code": code})
            review = self.parse_json_response(review_response)
            
            if review.get("fixed_code") and review["fixed_code"].strip():
                code = self.clean_markdown_code(review["fixed_code"])
                
                is_valid, syntax_errors = self.check_syntax(code)
                if is_valid:
                    logger.info("[5/5] ✓ Код исправлен")
                else:
                    logger.error(f"[5/5] ✗ Ошибки остались: {syntax_errors}")
            else:
                logger.warning("[5/5] ✗ Не удалось исправить")
        else:
            logger.info("[5/5] ✓ Код проверен")
        
        # Сохранение файла
        output_path = Path(output_file)
        output_path.write_text(code, encoding="utf-8")
        logger.info(f"✓ Бот сохранен: {output_path.name} ({code_lines} строк)")
        
        return str(output_path.absolute())


def main():
    """Главная функция для запуска скрипта."""
    if len(sys.argv) < 2:
        logger.error("Не указано описание бота")
        print("Использование: python script.py \"Описание бота\" [output_file.py]")
        sys.exit(1)
    
    description = sys.argv[1]
    output_file = sys.argv[2] if len(sys.argv) > 2 else "generated_bot.py"
    
    # Проверка наличия API ключа
    api_key = os.getenv("GPTUNNEL_API_KEY")
    
    if not api_key:
        logger.error("GPTUNNEL_API_KEY не найден в .env файле или переменных окружения")
        sys.exit(1)
    
    try:
        generator = BotGenerator(api_key=api_key)
        result = generator.generate_bot(description, output_file)
        logger.info(f"✓ Готово! Файл: {output_file}")
    except Exception as e:
        logger.error(f"✗ Ошибка: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()

