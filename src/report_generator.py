# src/report_generator.py

import json
from datetime import datetime, timedelta
from config import DATA_FILE, TASK_TYPES, ANALYTICS_CATEGORIES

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
        return start, end, "Сегодня"
    
    def get_week_period(self):
        """Возвращает период за последние 7 дней"""
        end = datetime.now()
        start = end - timedelta(days=7)
        return start, end, "Неделя"
    
    def get_month_period(self):
        """Возвращает период за текущий месяц"""
        now = datetime.now()
        start = datetime(now.year, now.month, 1)
        if now.month == 12:
            end = datetime(now.year + 1, 1, 1)
        else:
            end = datetime(now.year, now.month + 1, 1)
        return start, end, "Текущий месяц"
    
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
        
        return start, end, f"{quarter}-й квартал"
    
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
        else:
            start = datetime.now()
        
        end = datetime.now()
        return start, end, "Все время"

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
        total_count = len(tasks) + len(analytics)
        
        if total_count == 0:
            return f"📊 За период '{period_name}' данных не найдено"
        
        report_content = self.generate_report_content(tasks, analytics, period_name)
        
        return report_content