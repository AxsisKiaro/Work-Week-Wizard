import matplotlib.pyplot as plt
import json
from datetime import datetime
from collections import defaultdict

def create_simple_chart():
    """Создает простой столбчатый график по типам задач"""
    
    # Загружаем данные (как в вашем боте)
    try:
        with open('data/work_data.json', 'r', encoding='utf-8') as f:
            data = json.load(f)
    except:
        print("Файл данных не найден")
        return
    
    # Считаем задачи по типам
    task_types = defaultdict(int)
    
    for task in data.get('tasks', []):
        task_type = task.get('type')
        count = task.get('count', 1)
        task_types[task_type] += count
    
    # Подготовка данных для графика
    types = list(task_types.keys())
    counts = list(task_types.values())
    
    # Создаем график
    plt.figure(figsize=(10, 6))
    bars = plt.bar(types, counts, color=['#ff9999', '#66b3ff', '#99ff99', '#ffcc99', '#c2c2f0'])
    
    # Добавляем подписи
    plt.title('📊 Распределение задач по типам', fontsize=14, fontweight='bold')
    plt.xlabel('Типы задач')
    plt.ylabel('Количество')
    
    # Добавляем числа на столбцы
    for bar, count in zip(bars, counts):
        plt.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.1, 
                str(count), ha='center', va='bottom')
    
    # Поворачиваем подписи для лучшей читаемости
    plt.xticks(rotation=45, ha='right')
    plt.tight_layout()
    
    # Сохраняем график
    plt.savefig('task_statistics.png', dpi=300, bbox_inches='tight')
    print("✅ График сохранен как 'task_statistics.png'")
    
    # Показываем график
    plt.show()

if __name__ == "__main__":
    create_simple_chart()