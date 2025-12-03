import logging
import json
import os
from datetime import datetime, timedelta
import re
from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters
from dotenv import load_dotenv

# Загружаем переменные окружения из .env файла
load_dotenv()

# Безопасная загрузка токена
BOT_TOKEN = os.getenv('BOT_TOKEN')
if not BOT_TOKEN:
    raise ValueError("❌ BOT_TOKEN не найден в переменных окружения. Создайте файл .env с BOT_TOKEN=your_token")

# Импортируем остальные настройки из config.py
from config import (
    TASK_TYPES, ANALYTICS_CATEGORIES, MAIN_KEYBOARD, MULTIPLE_KEYBOARD, 
    SKIP_KEYBOARD, DATA_FILE, MESSAGES, COMMAND_HANDLERS, 
    SIMPLE_TASKS, MULTIPLE_TASKS, REPORT_PERIOD_KEYBOARD,
    REPORTS_KEYBOARD, STATS_PERIOD_KEYBOARD
)

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logging.getLogger("httpx").setLevel(logging.WARNING)

class ReportGenerator:
    def __init__(self):
        self.data_file = DATA_FILE
    
    def load_data(self):
        """Загружает данные из JSON файла"""
        try:
            with open(self.data_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError, ValueError):
            return {"tasks": [], "analytics": []}
    
    def get_period_data(self, start_date, end_date):
        """Возвращает данные за указанный период"""
        data = self.load_data()
        start_ts = start_date.timestamp()
        end_ts = end_date.timestamp()
        
        period_tasks = [
            task for task in data.get('tasks', [])
            if start_ts <= task.get('timestamp', 0) <= end_ts
        ]
        
        period_analytics = [
            analytic for analytic in data.get('analytics', [])
            if start_ts <= analytic.get('timestamp', 0) <= end_ts
        ]
        
        return period_tasks, period_analytics
    
    def generate_report_content(self, tasks, analytics, period_name):
        """Генерирует содержимое отчета"""
        
        # Статистика по задачам
        stats = {
            'dogovory': len([t for t in tasks if t.get('type') == 'договор']),
            'sm': sum(t.get('count', 1) for t in tasks if t.get('type') == 'сервис-менеджер'),
            'terminals': sum(t.get('count', 1) for t in tasks if t.get('type') == 'терминалы'),
            'emails': sum(t.get('count', 1) for t in tasks if t.get('type') == 'письмо'),
            'custom': len([t for t in tasks if t.get('type') == 'нестандартная']),
            'successes': len([a for a in analytics if a.get('category') == 'успех']),
            'problems': len([a for a in analytics if a.get('category') == 'проблема']),
            'suggestions': len([a for a in analytics if a.get('category') == 'предложение']),
        }
        
        # Нестандартные задачи
        custom_tasks = [t for t in tasks if t.get('type') == 'нестандартная']
        
        # Аналитические записи
        successes = [a for a in analytics if a.get('category') == 'успех']
        problems = [a for a in analytics if a.get('category') == 'проблема'] 
        suggestions = [a for a in analytics if a.get('category') == 'предложение']
        
        # Формируем отчет
        report = f"📊 ОТЧЕТ ЗА ПЕРИОД: {period_name}\n\n"
        
        # Основная статистика
        report += "🎯 ОСНОВНЫЕ ПОКАЗАТЕЛИ:\n"
        report += f"• 📝 Договоров: {stats['dogovory']}\n"
        report += f"• 🔧 Задач СМ: {stats['sm']}\n"
        report += f"• 💻 Терминалов: {stats['terminals']}\n"
        report += f"• 📧 Ответов на письма: {stats['emails']}\n"
        report += f"• 💫 Нестандартных задач: {stats['custom']}\n\n"
        
        # Аналитика
        report += "📈 АНАЛИТИКА:\n"
        report += f"• ⭐ Успехов: {stats['successes']}\n"
        report += f"• ⚠️ Проблем: {stats['problems']}\n"
        report += f"• 💡 Предложений: {stats['suggestions']}\n\n"
        
        # Детали по нестандартным задачам
        if custom_tasks:
            report += "💫 НЕСТАНДАРТНЫЕ ЗАДАЧИ:\n"
            for i, task in enumerate(custom_tasks, 1):
                report += f"{i}. {task.get('description', 'Без описания')}\n"
                if task.get('legal_entity'):
                    report += f"   🏢 Организация: {task['legal_entity']}\n"
                if task.get('amount'):
                    report += f"   💰 Сумма: {task['amount']:,} руб.\n".replace(',', ' ')
                report += "\n"
        
        # Успехи
        if successes:
            report += "⭐ УСПЕХИ:\n"
            for i, success in enumerate(successes, 1):
                report += f"{i}. {success.get('text', '')}\n"
            report += "\n"
        
        # Проблемы
        if problems:
            report += "⚠️ ПРОБЛЕМЫ:\n"
            for i, problem in enumerate(problems, 1):
                report += f"{i}. {problem.get('text', '')}\n"
            report += "\n"
        
        # Предложения
        if suggestions:
            report += "💡 ПРЕДЛОЖЕНИЯ:\n"
            for i, suggestion in enumerate(suggestions, 1):
                report += f"{i}. {suggestion.get('text', '')}\n"
        
        return report
    
    def get_today_period(self):
        """Возвращает период за сегодня"""
        now = datetime.now()
        start = datetime(now.year, now.month, now.day)
        end = start + timedelta(days=1)
        period_name = f"Сегодня ({start.strftime('%d.%m.%Y')})"
        return start, end, period_name
    
    def get_week_period(self):
        """Возвращает период за последние 7 дней"""
        end = datetime.now()
        start = end - timedelta(days=7)
        period_name = f"Неделя ({start.strftime('%d.%m.%Y')} - {end.strftime('%d.%m.%Y')})"
        return start, end, period_name
    
    def get_month_period(self):
        """Возвращает период за текущий месяц"""
        now = datetime.now()
        start = datetime(now.year, now.month, 1)
        if now.month == 12:
            end = datetime(now.year + 1, 1, 1)
        else:
            end = datetime(now.year, now.month + 1, 1)
        period_name = f"Месяц ({start.strftime('%B %Y')})"
        return start, end, period_name
    
    def get_quarter_period(self):
        """Возвращает период за текущий квартал"""
        now = datetime.now()
        quarter = (now.month - 1) // 3 + 1
        start_month = (quarter - 1) * 3 + 1
        end_month = start_month + 3
        
        start = datetime(now.year, start_month, 1)
        if end_month > 12:
            end = datetime(now.year + 1, 1, 1)
        else:
            end = datetime(now.year, end_month, 1)
        
        quarters = {1: "I", 2: "II", 3: "III", 4: "IV"}
        period_name = f"{quarters[quarter]} квартал {now.year}"
        return start, end, period_name
    
    def get_all_time_period(self):
        """Возвращает период за все время"""
        data = self.load_data()
        all_tasks = data.get('tasks', [])
        all_analytics = data.get('analytics', [])
        
        if all_tasks or all_analytics:
            # Находим самую раннюю дату
            all_timestamps = [t.get('timestamp', 0) for t in all_tasks] + [a.get('timestamp', 0) for a in all_analytics]
            earliest = min(all_timestamps) if all_timestamps else datetime.now().timestamp()
            start = datetime.fromtimestamp(earliest)
            period_name = f"Все время ({start.strftime('%d.%m.%Y')} - {datetime.now().strftime('%d.%m.%Y')})"
        else:
            start = datetime.now()
            period_name = "Все время (данных нет)"
        
        end = datetime.now()
        return start, end, period_name

    def generate_report(self, period_type="week"):
        """Генерирует отчет для указанного периода"""
        
        if period_type == "today":
            start, end, period_name = self.get_today_period()
        elif period_type == "week":
            start, end, period_name = self.get_week_period()
        elif period_type == "month":
            start, end, period_name = self.get_month_period()
        elif period_type == "quarter":
            start, end, period_name = self.get_quarter_period()
        elif period_type == "all_time":
            start, end, period_name = self.get_all_time_period()
        else:
            return "❌ Неизвестный тип периода"
        
        tasks, analytics = self.get_period_data(start, end)
        
        if len(tasks) == 0 and len(analytics) == 0:
            return f"📊 За период '{period_name}' данных не найдено"
        
        report_content = self.generate_report_content(tasks, analytics, period_name)
        return report_content

class WorkWeekWizard:
    def __init__(self, token: str):
        self.token = token
        self.application = Application.builder().token(token).build()
        self.report_generator = ReportGenerator()
        self.setup_handlers()
        
        # Создаем папку данных если ее нет
        os.makedirs('data', exist_ok=True)
        
        # Инициализируем файл данных
        self.initialize_data_file()
    
    # ==================== СЛУЖЕБНЫЕ МЕТОДЫ ====================
    def get_novosibirsk_time(self):
        """Возвращает текущее время в Новосибирске (UTC+7)"""
        novosibirsk_time = datetime.utcnow().timestamp() + 7 * 3600
        return datetime.fromtimestamp(novosibirsk_time), novosibirsk_time
    
    def extract_number(self, text):
        """Извлекает число из текста, убирая все нечисловые символы"""
        numbers = re.findall(r'\d+', text)
        return int(''.join(numbers)) if numbers else None
    
    def load_data(self):
        """Загружает данные из JSON файла"""
        try:
            with open(DATA_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError, ValueError):
            return {"tasks": [], "analytics": []}
    
    def save_data(self, data):
        """Сохраняет данные в JSON файл"""
        with open(DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    def save_to_json(self, new_data):
        """Сохраняет новые данные в JSON файл"""
        data = self.load_data()
        
        if new_data.get("type") in TASK_TYPES.values():
            data["tasks"].append(new_data)
        else:
            data["analytics"].append(new_data)
            
        self.save_data(data)
    
    def initialize_data_file(self):
        """Инициализирует файл данных если он не существует или пустой"""
        try:
            with open(DATA_FILE, 'r', encoding='utf-8') as f:
                content = f.read().strip()
                if not content:
                    raise ValueError("File is empty")
                json.loads(content)
        except (FileNotFoundError, json.JSONDecodeError, ValueError):
            logging.info("Создаем новый файл данных")
            self.save_data({"tasks": [], "analytics": []})
    
    # ==================== МЕТОДЫ ВРЕМЕННОЙ ОТСЕЧКИ ====================
    def get_last_cutoff(self):
        """Возвращает последнюю отсечку или None если нет"""
        data = self.load_data()
        return data.get("last_cutoff")

    def set_cutoff(self, timestamp=None):
        """Устанавливает новую отсечку (текущее время или указанное)"""
        data = self.load_data()
        
        if timestamp is None:
            current_time, timestamp = self.get_novosibirsk_time()
        else:
            current_time = datetime.fromtimestamp(timestamp)
        
        data["last_cutoff"] = {
            "timestamp": timestamp,
            "date": current_time.isoformat(),
            "date_human": current_time.strftime("%d.%m.%Y %H:%M"),
            "type": "manual"
        }
        
        self.save_data(data)
        return data["last_cutoff"]

    def reset_cutoff(self):
        """Удаляет отсечку"""
        data = self.load_data()
        if "last_cutoff" in data:
            del data["last_cutoff"]
            self.save_data(data)
            return True
        return False

    def get_default_cutoff(self):
        """Возвращает отсечку по умолчанию (начало текущей недели) если нет установленной"""
        last_cutoff = self.get_last_cutoff()
        if last_cutoff:
            return datetime.fromtimestamp(last_cutoff["timestamp"])
        
        # Если отсечки нет, берем начало текущей недели (понедельник)
        now = datetime.now()
        start_of_week = now - timedelta(days=now.weekday())
        start_of_week = datetime(start_of_week.year, start_of_week.month, start_of_week.day)
        return start_of_week

    # ==================== ОБРАБОТЧИКИ ОТЧЕТНОСТИ (новые) ====================
    async def show_reports_menu(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показывает меню отчетности"""
        await update.message.reply_text(
            "📈 ОТЧЕТНОСТЬ И ДАННЫЕ\n\nВыберите тип отчета или действие:",
            reply_markup=self.create_reports_keyboard()
        )

    async def show_stats_period_menu(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показывает меню выбора периода для статистики"""
        await update.message.reply_text(
            "📊 СТАТИСТИКА ПО ПЕРИОДУ\n\nВыберите период для отчета:",
            reply_markup=self.create_stats_period_keyboard()
        )

    async def generate_cutoff_report(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Генерирует отчет с отсечкой и создаёт новую отсечку"""
        try:
            start_date = self.get_default_cutoff()
            end_date = datetime.now()
            period_name = f"Период с {start_date.strftime('%d.%m.%Y')} по {end_date.strftime('%d.%m.%Y')}"
            tasks, analytics = self.report_generator.get_period_data(start_date, end_date)
            
            if not tasks and not analytics:
                await update.message.reply_text("📊 За период с последней отсечки данных нет", reply_markup=self.create_reports_keyboard())
                return

            report = self.report_generator.generate_report_content(tasks, analytics, period_name)
            self.set_cutoff()
            report += f"\n---\n✅ Новая отсечка установлена: {datetime.now().strftime('%d.%m.%Y %H:%M')}"
            await update.message.reply_text(report, reply_markup=self.create_reports_keyboard())
        except Exception as e:
            logging.error(f"Ошибка в generate_cutoff_report: {e}")
            await update.message.reply_text("❌ Ошибка при генерации отчёта с отсечкой", reply_markup=self.create_reports_keyboard())

    async def generate_report_no_cutoff(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Генерирует отчет без создания отсечки"""
        try:
            start_date = self.get_default_cutoff()
            end_date = datetime.now()
            period_name = f"Период с {start_date.strftime('%d.%m.%Y')} по {end_date.strftime('%d.%m.%Y')} (без отсечки)"
            tasks, analytics = self.report_generator.get_period_data(start_date, end_date)
            
            if not tasks and not analytics:
                await update.message.reply_text("📊 За период с последней отсечки данных нет", reply_markup=self.create_reports_keyboard())
                return

            report = self.report_generator.generate_report_content(tasks, analytics, period_name)
            await update.message.reply_text(report, reply_markup=self.create_reports_keyboard())
        except Exception as e:
            logging.error(f"Ошибка в generate_report_no_cutoff: {e}")
            await update.message.reply_text("❌ Ошибка при генерации отчёта", reply_markup=self.create_reports_keyboard())

    async def handle_reset_cutoff(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик сброса отсечки (из кнопки)"""
        if self.reset_cutoff():
            await update.message.reply_text("✅ Отсечка сброшена. Следующий отчёт пойдёт с начала недели.", reply_markup=self.create_reports_keyboard())
        else:
            await update.message.reply_text("ℹ️ Отсечка не была установлена.", reply_markup=self.create_reports_keyboard())

    async def create_backup(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Создает бэкап данных"""
        try:
            import shutil, os
            os.makedirs("backups", exist_ok=True)
            filename = f"backups/work_data_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            shutil.copy2(DATA_FILE, filename)
            await update.message.reply_text(f"✅ Бэкап сохранён: {filename}", reply_markup=self.create_reports_keyboard())
        except Exception as e:
            logging.error(f"Ошибка бэкапа: {e}")
            await update.message.reply_text("❌ Не удалось создать бэкап", reply_markup=self.create_reports_keyboard())

    
    # ==================== ОБРАБОТЧИКИ КОМАНД ====================
    def setup_handlers(self):
        """Регистрация обработчиков команд"""
        self.setup_text_handlers()
        self.setup_command_handlers()
        self.application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_text_input))
    
    def setup_text_handlers(self):
        """Регистрация обработчиков для текстовых кнопок"""
        # Отдельный обработчик для кнопки "Пропустить"
        self.application.add_handler(MessageHandler(filters.Text(["🚫 Пропустить"]), self.handle_skip_button))
        
        # Группируем кнопки по обработчикам
        handlers_map = {}
        for button_text, handler_name in COMMAND_HANDLERS.items():
            if handler_name and hasattr(self, handler_name) and button_text != "🚫 Пропустить":
                if handler_name not in handlers_map:
                    handlers_map[handler_name] = []
                handlers_map[handler_name].append(button_text)
        
        # Регистрируем обработчики
        for handler_name, buttons in handlers_map.items():
            if buttons:
                handler = getattr(self, handler_name)
                self.application.add_handler(MessageHandler(filters.Text(buttons), handler))
    
    def setup_command_handlers(self):
        """Регистрация обработчиков для slash-команд"""
        command_handlers = {
            "start": self.start,
            "export": self.export_data,
            "report": self.generate_report,
        }
        
        for command, handler in command_handlers.items():
            self.application.add_handler(CommandHandler(command, handler))
    
    # ==================== КЛАВИАТУРЫ ====================
    def create_main_keyboard(self):
        return ReplyKeyboardMarkup(MAIN_KEYBOARD, resize_keyboard=True)
    
    def create_multiple_keyboard(self):
        return ReplyKeyboardMarkup(MULTIPLE_KEYBOARD, resize_keyboard=True)
    
    def create_skip_keyboard(self):
        return ReplyKeyboardMarkup(SKIP_KEYBOARD, resize_keyboard=True)
    
    def create_report_period_keyboard(self):
        return ReplyKeyboardMarkup(REPORT_PERIOD_KEYBOARD, resize_keyboard=True)
    
    def create_reports_keyboard(self):
      return ReplyKeyboardMarkup(REPORTS_KEYBOARD, resize_keyboard=True)

    def create_stats_period_keyboard(self):
     return ReplyKeyboardMarkup(STATS_PERIOD_KEYBOARD, resize_keyboard=True)
    
    # ==================== ОСНОВНЫЕ КОМАНДЫ ====================
    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик команды /start"""
        try:
            data = self.load_data()
            tasks_count = len(data.get('tasks', []))
            analytics_count = len(data.get('analytics', []))
            stats_info = f"\n📈 Всего записей: {tasks_count + analytics_count}"
        except:
            stats_info = "\n📈 Данные пока не загружены"
        
        welcome_text = MESSAGES["welcome"].format(stats_info=stats_info)
        await update.message.reply_text(welcome_text, reply_markup=self.create_main_keyboard())
    
    async def export_data(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Показывает статус данных"""
        try:
            data = self.load_data()
            tasks_count = len(data.get('tasks', []))
            analytics_count = len(data.get('analytics', []))
            
            message = f"""
💾 СТАТУС ДАННЫХ:

📊 Всего записей: {tasks_count + analytics_count}
• Задачи: {tasks_count}
• Аналитика: {analytics_count}

✅ Данные сохраняются автоматически
Файл: {DATA_FILE}
            """
            await update.message.reply_text(message)
            
        except Exception as e:
            logging.error(f"Ошибка при чтении данных: {e}")
            await update.message.reply_text("❌ Ошибка при чтении данных")
    
    # ==================== СИСТЕМА ОТЧЕТОВ ====================
    async def generate_report(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Начало формирования отчета"""
        await update.message.reply_text(
            MESSAGES["report_period_selection"],
            reply_markup=self.create_report_period_keyboard()
        )
    
    async def generate_today_report(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Генерация отчета за сегодня"""
        report = self.report_generator.generate_report("today")
        await update.message.reply_text(report, reply_markup=self.create_main_keyboard())
    
    async def generate_week_report(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Генерация отчета за неделю"""
        report = self.report_generator.generate_report("week")
        await update.message.reply_text(report, reply_markup=self.create_main_keyboard())
    
    async def generate_month_report(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Генерация отчета за месяц"""
        report = self.report_generator.generate_report("month")
        await update.message.reply_text(report, reply_markup=self.create_main_keyboard())
    
    async def generate_quarter_report(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Генерация отчета за квартал"""
        report = self.report_generator.generate_report("quarter")
        await update.message.reply_text(report, reply_markup=self.create_main_keyboard())
    
    async def generate_all_time_report(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Генерация отчета за все время"""
        report = self.report_generator.generate_report("all_time")
        await update.message.reply_text(report, reply_markup=self.create_main_keyboard())
    
    async def select_custom_period(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Выбор произвольного периода"""
        await update.message.reply_text(
            "📅 Выбор произвольного периода (функция в разработке)\n\n"
            "Пока используйте предустановленные периоды.",
            reply_markup=self.create_report_period_keyboard()
        )
    
    # ==================== ДОБАВЛЕНИЕ ЗАДАЧ ====================
    async def add_dogovor(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        context.user_data['awaiting_input'] = 'dogovor_terminals'
        await update.message.reply_text("📝 Добавление договора\n\nСколько терминалов к установке? Введите число:")
    
    async def add_simple_task(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        button_text = update.message.text
        task_config = SIMPLE_TASKS.get(button_text)
        
        if not task_config:
            await update.message.reply_text("❌ Ошибка: неизвестный тип задачи")
            return
        
        current_time, timestamp = self.get_novosibirsk_time()
        task_data = {
            "id": f"{task_config['prefix']}_{timestamp}",
            "type": task_config["type"],
            "date": current_time.isoformat(),
            "timestamp": timestamp,
            "count": 1
        }
        
        self.save_to_json(task_data)
        await update.message.reply_text(task_config['success_message'])
    
    async def multiple_add(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        await update.message.reply_text(
            "🔢 Множественное добавление\n\nВыберите тип задачи:",
            reply_markup=self.create_multiple_keyboard()
        )
    
    async def multiple_add_count(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        button_text = update.message.text
        task_config = MULTIPLE_TASKS.get(button_text)
        
        if not task_config:
            await update.message.reply_text("❌ Ошибка: неизвестный тип задачи")
            return
        
        context.user_data['awaiting_input'] = task_config['input_type']
        context.user_data['multiple_task_config'] = task_config
        await update.message.reply_text(task_config['question'])
    
    # ==================== АНАЛИТИКА ====================
    async def add_success(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        context.user_data['awaiting_input'] = 'success'
        await update.message.reply_text("⭐ Добавление успеха\n\nОпишите ваш успех:")
    
    async def add_problem(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        context.user_data['awaiting_input'] = 'problem'
        await update.message.reply_text("⚠️ Добавление проблемы\n\nОпишите проблему:")
    
    async def add_suggestion(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        context.user_data['awaiting_input'] = 'suggestion'
        await update.message.reply_text("💡 Добавление предложения\n\nОпишите ваше предложение:")
    
    # ==================== СТАТИСТИКА ====================
    async def show_stats(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        try:
            data = self.load_data()
            tasks = data.get('tasks', [])
            analytics = data.get('analytics', [])
            
            stats = {
                'dogovory': len([t for t in tasks if t.get('type') == 'договор']),
                'sm': sum(t.get('count', 1) for t in tasks if t.get('type') == 'сервис-менеджер'),
                'terminals': sum(t.get('count', 1) for t in tasks if t.get('type') == 'терминалы'),
                'emails': sum(t.get('count', 1) for t in tasks if t.get('type') == 'письмо'),
                'custom': len([t for t in tasks if t.get('type') == 'нестандартная']),
                'successes': len([a for a in analytics if a.get('category') == 'успех']),
                'problems': len([a for a in analytics if a.get('category') == 'проблема']),
                'suggestions': len([a for a in analytics if a.get('category') == 'предложение']),
            }
            
            stats_text = f"""
📊 Статистика за все время:

📈 Задачи:
• Договоры: {stats['dogovory']}
• Задачи СМ: {stats['sm']}  
• Терминалов: {stats['terminals']}
• Ответов на письма: {stats['emails']}
• Нестандартные: {stats['custom']}

📝 Аналитика:
• Успехи: {stats['successes']}
• Проблемы: {stats['problems']}
• Предложения: {stats['suggestions']}

💾 Всего записей: {len(tasks) + len(analytics)}
            """
            await update.message.reply_text(stats_text)
            
        except Exception as e:
            logging.error(f"Ошибка при чтении статистики: {e}")
            await update.message.reply_text("📊 Данных пока нет. Добавьте первую задачу!")
    
    # ==================== НЕСТАНДАРТНЫЕ ЗАДАЧИ ====================
    async def add_custom(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        context.user_data['awaiting_input'] = 'custom_legal_entity'
        context.user_data['custom_data'] = {}
        await update.message.reply_text(
            "💫 Добавление нестандартной задачи\n\n🏢 Введите юридическое лицо (или нажмите 'Пропустить'):",
            reply_markup=self.create_skip_keyboard()
        )
    
    async def handle_skip_button(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработчик кнопки Пропустить"""
        input_type = context.user_data.get('awaiting_input')
        custom_data = context.user_data.get('custom_data', {})
        
        if not input_type or not input_type.startswith('custom_'):
            await update.message.reply_text("❌ Нечего пропускать")
            return
        
        try:
            if input_type == 'custom_legal_entity':
                custom_data['legal_entity'] = None
                context.user_data['custom_data'] = custom_data
                context.user_data['awaiting_input'] = 'custom_amount'
                await update.message.reply_text(
                    "💰 Введите сумму урегулирования в рублях (или нажмите 'Пропустить'):",
                    reply_markup=self.create_skip_keyboard()
                )
                
            elif input_type == 'custom_amount':
                custom_data['amount'] = None
                context.user_data['custom_data'] = custom_data
                context.user_data['awaiting_input'] = 'custom_description'
                await update.message.reply_text(
                    "📝 Опишите суть задачи (обязательно):",
                    reply_markup=ReplyKeyboardRemove()
                )
                
        except Exception as e:
            logging.error(f"Ошибка при обработке кнопки Пропустить: {e}")
            await update.message.reply_text("❌ Произошла ошибка. Попробуйте снова.")
    
    async def process_custom_task_input(self, update: Update, context: ContextTypes.DEFAULT_TYPE, user_input: str):
        """Обрабатывает текстовый ввод для нестандартной задачи"""
        input_type = context.user_data['awaiting_input']
        custom_data = context.user_data.get('custom_data', {})
        
        try:
            if input_type == 'custom_legal_entity':
                custom_data['legal_entity'] = user_input
                context.user_data['custom_data'] = custom_data
                context.user_data['awaiting_input'] = 'custom_amount'
                await update.message.reply_text(
                    "💰 Введите сумму урегулирования в рублях (или нажмите 'Пропустить'):",
                    reply_markup=self.create_skip_keyboard()
                )
                
            elif input_type == 'custom_amount':
                amount = self.extract_number(user_input)
                if amount is None or amount <= 0:
                    await update.message.reply_text("❌ Пожалуйста, введите корректную сумму (например: 5000):")
                    return
                custom_data['amount'] = amount
                
                context.user_data['custom_data'] = custom_data
                context.user_data['awaiting_input'] = 'custom_description'
                await update.message.reply_text(
                    "📝 Опишите суть задачи (обязательно):",
                    reply_markup=ReplyKeyboardRemove()
                )
                
            elif input_type == 'custom_description':
                if not user_input or len(user_input.strip()) < 3:
                    await update.message.reply_text("❌ Описание слишком короткое. Введите снова:")
                    return
                
                # Сохраняем задачу
                current_time, timestamp = self.get_novosibirsk_time()
                task_data = {
                    "id": f"custom_{timestamp}",
                    "type": "нестандартная",
                    "date": current_time.isoformat(),
                    "timestamp": timestamp,
                    "description": user_input
                }
                
                if custom_data.get('legal_entity'):
                    task_data['legal_entity'] = custom_data['legal_entity']
                if custom_data.get('amount'):
                    task_data['amount'] = custom_data['amount']
                
                self.save_to_json(task_data)
                
                # Формируем сообщение об успехе
                success_message = "✅ Нестандартная задача добавлена!\n"
                if custom_data.get('legal_entity'):
                    success_message += f"🏢 Юр. лицо: {custom_data['legal_entity']}\n"
                if custom_data.get('amount'):
                    success_message += f"💰 Сумма: {custom_data['amount']:,} руб.\n".replace(',', ' ')
                success_message += f"📝 Задача: {user_input}"
                
                # Очищаем контекст
                context.user_data['awaiting_input'] = None
                context.user_data['custom_data'] = {}
                
                await update.message.reply_text(success_message, reply_markup=self.create_main_keyboard())
                
        except Exception as e:
            logging.error(f"Ошибка при обработке нестандартной задачи: {e}")
            await update.message.reply_text("❌ Произошла ошибка. Попробуйте снова.")
            context.user_data['awaiting_input'] = None
            context.user_data['custom_data'] = {}
    
    # ==================== ОБРАБОТКА ТЕКСТОВОГО ВВОДА ====================
    async def handle_text_input(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        user_input = update.message.text.strip()
        input_type = context.user_data.get('awaiting_input')
        
        # Если это команда из клавиатуры - игнорируем
        if user_input in COMMAND_HANDLERS:
            return
        
        if not input_type:
            await update.message.reply_text("Выберите действие на клавиатуре:")
            return
        
        try:
            current_time, timestamp = self.get_novosibirsk_time()
            
            if input_type == 'dogovor_terminals':
                terminals_count = self.extract_number(user_input)
                if terminals_count is None or terminals_count <= 0:
                    await update.message.reply_text("❌ Пожалуйста, введите корректное число (например: 50):")
                    return
                    
                # Сохраняем договор
                dogovor_data = {
                    "id": f"dogovor_{timestamp}",
                    "type": "договор",
                    "date": current_time.isoformat(),
                    "timestamp": timestamp,
                    "terminals_count": terminals_count
                }
                self.save_to_json(dogovor_data)
                
                # Сохраняем терминалы
                terminals_data = {
                    "id": f"terminals_{timestamp}",
                    "type": "терминалы", 
                    "date": current_time.isoformat(),
                    "timestamp": timestamp,
                    "count": terminals_count,
                    "related_to": "договор"
                }
                self.save_to_json(terminals_data)
                
                context.user_data['awaiting_input'] = None
                await update.message.reply_text(MESSAGES["dogovor_added"].format(
                    terminals_count=terminals_count,
                    date=current_time.strftime('%d.%m.%Y %H:%M')
                ))
            
            elif input_type in ['multiple_sm', 'multiple_terminals', 'multiple_emails']:
                count = self.extract_number(user_input)
                if count is None or count <= 0:
                    await update.message.reply_text("❌ Пожалуйста, введите корректное число:")
                    return
                
                task_config = context.user_data.get('multiple_task_config')
                if not task_config:
                    await update.message.reply_text("❌ Ошибка: конфигурация задачи не найдена")
                    return
                
                task_data = {
                    "id": f"{task_config['prefix']}_{timestamp}",
                    "type": task_config["type"],
                    "date": current_time.isoformat(),
                    "timestamp": timestamp,
                    "count": count
                }
                
                self.save_to_json(task_data)
                context.user_data['awaiting_input'] = None
                context.user_data['multiple_task_config'] = None
                
                await update.message.reply_text(MESSAGES["multiple_added"].format(
                    count=count,
                    name=task_config['name'],
                    date=current_time.strftime('%d.%m.%Y %H:%M')
                ))
            
            elif input_type.startswith('custom_'):
                await self.process_custom_task_input(update, context, user_input)
            
            elif input_type in ['success', 'problem', 'suggestion']:
                if not user_input or len(user_input.strip()) < 3:
                    await update.message.reply_text("❌ Текст слишком короткий. Введите снова:")
                    return
                    
                category_map = {'success': 'успех', 'problem': 'проблема', 'suggestion': 'предложение'}
                analytics_data = {
                    "id": f"{input_type}_{timestamp}",
                    "category": category_map[input_type],
                    "date": current_time.isoformat(),
                    "timestamp": timestamp,
                    "text": user_input
                }
                
                self.save_to_json(analytics_data)
                context.user_data['awaiting_input'] = None
                await update.message.reply_text(f"✅ {category_map[input_type].title()} добавлен!")
                
        except Exception as e:
            logging.error(f"Ошибка при обработке ввода: {e}")
            await update.message.reply_text("❌ Произошла ошибка. Попробуйте снова.")
    
    def run(self):
        """Запуск бота"""
        print("🧙‍♂️ Work Week Wizard запускается...")
        print("📊 Система отчетов активирована")
        self.application.run_polling()

# ==================== НОВАЯ НАВИГАЦИЯ И ОТЧЕТНОСТЬ ====================

async def show_reports_menu(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показывает меню отчетности"""
    await update.message.reply_text(
        "📈 ОТЧЕТНОСТЬ И ДАННЫЕ\n\n"
        "Выберите тип отчета или действие:",
        reply_markup=self.create_reports_keyboard()
    )

async def show_stats_period_menu(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показывает меню выбора периода для статистики"""
    await update.message.reply_text(
        "📊 СТАТИСТИКА ПО ПЕРИОДУ\n\n"
        "Выберите период для отчета:",
        reply_markup=self.create_stats_period_keyboard()
    )

# ==================== ОСНОВНЫЕ ФУНКЦИИ ОТЧЕТНОСТИ ====================

async def generate_cutoff_report(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Генерирует отчет с отсечкой до текущего момента и создает новую отсечку"""
    try:
        # Получаем данные от последней отсечки до сейчас
        start_date = self.get_default_cutoff()
        end_date = datetime.now()
        
        # Генерируем периодное имя
        period_name = f"Период с {start_date.strftime('%d.%m.%Y')} по {end_date.strftime('%d.%m.%Y')}"
        
        # Получаем данные за период
        tasks, analytics = self.report_generator.get_period_data(start_date, end_date)
        
        if len(tasks) == 0 and len(analytics) == 0:
            await update.message.reply_text(
                "📊 За период с последней отсечки данных не найдено",
                reply_markup=self.create_reports_keyboard()
            )
            return
        
        # Генерируем отчет
        report_content = self.report_generator.generate_report_content(tasks, analytics, period_name)
        
        # Создаем новую отсечку
        self.set_cutoff()
        current_time, _ = self.get_novosibirsk_time()
        
        # Добавляем информацию об отсечке в отчет
        report_content += f"\n---\n✅ Создана новая отсечка: {current_time.strftime('%d.%m.%Y %H:%M')}"
        
        await update.message.reply_text(
            report_content,
            reply_markup=self.create_reports_keyboard()
        )
        
    except Exception as e:
        logging.error(f"Ошибка при генерации отчета с отсечкой: {e}")
        await update.message.reply_text(
            "❌ Ошибка при генерации отчета",
            reply_markup=self.create_reports_keyboard()
        )

async def generate_report_no_cutoff(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Генерирует отчет без создания отсечки"""
    try:
        # Получаем данные от последней отсечки до сейчас
        start_date = self.get_default_cutoff()
        end_date = datetime.now()
        
        # Генерируем периодное имя
        period_name = f"Период с {start_date.strftime('%d.%m.%Y')} по {end_date.strftime('%d.%m.%Y')} (без отсечки)"
        
        # Получаем данные за период
        tasks, analytics = self.report_generator.get_period_data(start_date, end_date)
        
        if len(tasks) == 0 and len(analytics) == 0:
            await update.message.reply_text(
                "📊 За период с последней отсечки данных не найдено",
                reply_markup=self.create_reports_keyboard()
            )
            return
        
        # Генерируем отчет
        report_content = self.report_generator.generate_report_content(tasks, analytics, period_name)
        
        await update.message.reply_text(
            report_content,
            reply_markup=self.create_reports_keyboard()
        )
        
    except Exception as e:
        logging.error(f"Ошибка при генерации отчета без отсечки: {e}")
        await update.message.reply_text(
            "❌ Ошибка при генерации отчета",
            reply_markup=self.create_reports_keyboard()
        )

async def reset_cutoff(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Сбрасывает последнюю отсечку"""
    try:
        if self.reset_cutoff():
            await update.message.reply_text(
                "✅ Отсечка сброшена. Следующий отчет будет включать данные с начала недели.",
                reply_markup=self.create_reports_keyboard()
            )
        else:
            await update.message.reply_text(
                "ℹ️ Отсечка не была установлена",
                reply_markup=self.create_reports_keyboard()
            )
    except Exception as e:
        logging.error(f"Ошибка при сбросе отсечки: {e}")
        await update.message.reply_text(
            "❌ Ошибка при сбросе отсечки",
            reply_markup=self.create_reports_keyboard()
        )

async def create_backup(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Создает бэкап данных"""
    try:
        # Простая реализация бэкапа - копирование файла
        import shutil
        import os
        
        backup_dir = "backups"
        os.makedirs(backup_dir, exist_ok=True)
        
        current_time = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_file = os.path.join(backup_dir, f"work_data_backup_{current_time}.json")
        
        shutil.copy2(DATA_FILE, backup_file)
        
        await update.message.reply_text(
            f"✅ Бэкап создан: {backup_file}",
            reply_markup=self.create_reports_keyboard()
        )
        
    except Exception as e:
        logging.error(f"Ошибка при создании бэкапа: {e}")
        await update.message.reply_text(
            "❌ Ошибка при создании бэкапа",
            reply_markup=self.create_reports_keyboard()
        )

if __name__ == "__main__":
    wizard = WorkWeekWizard(BOT_TOKEN)
    wizard.run()