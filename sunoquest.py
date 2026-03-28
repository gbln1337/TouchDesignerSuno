# suno_request.py - автоматическая загрузка URL из файла
import requests
import json
import os
import sys
from datetime import datetime

# Путь к файлу с URL (относительно папки проекта)
URL_FILE = "current_pinggy_url.txt"
RESULT_TABLE = "result_display"  # Имя таблицы для вывода результата
CALLBACK_TABLE = "callback_data"  # Имя таблицы для данных колбэка

def onCook(dat):
    """Обязательная функция для Script DAT"""
    pass

def debug_print(*args, **kwargs):
    """Улучшенный вывод с принудительным сбросом буфера"""
    print(*args, **kwargs)
    sys.stdout.flush()

def get_current_callback_url():
    """Загружает актуальный URL из файла"""
    try:
        # Пробуем найти файл в папке проекта
        possible_paths = [
            URL_FILE,
            "D:/studying/ВКР TD/" + URL_FILE,
            os.path.join(os.path.dirname(__file__), URL_FILE) if '__file__' in dir() else None
        ]
        
        for path in possible_paths:
            if path and os.path.exists(path):
                with open(path, 'r', encoding='utf-8') as f:
                    url = f.read().strip()
                    debug_print(f"✅ URL загружен из {path}")
                    return url
        
        debug_print(f"❌ Файл {URL_FILE} не найден")
        return None
    except Exception as e:
        debug_print(f"❌ Ошибка загрузки URL: {e}")
        return None

def display_in_table(table_name, data_dict):
    """Отображает данные в таблице"""
    try:
        table = op(table_name)
        if table:
            table.clear()
            for key, value in data_dict.items():
                table.appendRow([key, str(value)])
            debug_print(f"✅ Данные отображены в таблице {table_name}")
    except Exception as e:
        debug_print(f"❌ Ошибка отображения в таблице: {e}")

def append_to_table(table_name, row_data):
    """Добавляет строку в таблицу"""
    try:
        table = op(table_name)
        if table:
            table.appendRow(row_data)
    except Exception as e:
        debug_print(f"❌ Ошибка добавления в таблицу: {e}")

def write_to_table(data_dict):
    """Записывает данные в result_display table"""
    table = op('result_display')
    if table:
        table.clear()
        for key, value in data_dict.items():
            table.appendRow([key, str(value)])
        # ПРИНУДИТЕЛЬНОЕ ОБНОВЛЕНИЕ
        table.dirty = True  # заставляет таблицу перекукиться
        
        op('result_display').cook(force=True)  # альтернативный способ
def send_suno_request():
    """Отправляет запрос к Suno API"""
    if response.status_code == 200:
        result = response.json()
        
        # Записываем в result_display
        write_to_table({
            "Status": "✅ Успех",
            "Task ID": result.get("data", {}).get("taskId", "N/A"),
            "Time": datetime.now().strftime("%H:%M:%S")
        })
        
        # Добавляем в историю callback_data
        append_to_table([
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            result.get("data", {}).get("taskId", "N/A"),
            "отправлен"
        ])
    # Получаем актуальный URL
    callback_url = get_current_callback_url()
    if not callback_url:
        debug_print("❌ Нет callback URL. Запустите run_suno_pipeline.py сначала")
        return
    
    debug_print(f"\n📡 Использую callback URL: {callback_url}")
    
    # Отображаем URL в таблице
    display_in_table(RESULT_TABLE, {
        "Status": "Отправка запроса...",
        "Callback URL": callback_url,
        "Time": datetime.now().strftime("%H:%M:%S")
    })
    
    # Настройки API
    api_url = "https://api.sunoapi.org/api/v1/generate"
    api_token = "dd9c501ebf0f845d5032df16f0d9052f"
    
    headers = {
        "Authorization": f"Bearer {api_token}",
        "Content-Type": "application/json"
    }
    
    data = {
        "customMode": True,
        "instrumental": True,
        "model": "V4_5ALL",
        "callBackUrl": callback_url,
        "prompt": "A calm and relaxing piano track with soft melodies",
        "style": "Classical",
        "title": "Peaceful Piano Meditation"
    }
    
    debug_print("🚀 Отправка запроса к Suno API...")
    
    try:
        response = requests.post(api_url, headers=headers, json=data)
        
        debug_print(f"📊 Статус ответа: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            debug_print(f"📦 Ответ: {json.dumps(result, indent=2, ensure_ascii=False)}")
            
            # Отображаем результат в таблице
            display_in_table(RESULT_TABLE, {
                "Status": "✅ Запрос принят",
                "Callback URL": callback_url,
                "Status Code": str(response.status_code),
                "Task ID": result.get("data", {}).get("taskId", "N/A"),
                "Message": result.get("msg", "N/A"),
                "Time": datetime.now().strftime("%H:%M:%S")
            })
            
            if result.get("code") == 200:
                task_id = result["data"]["taskId"]
                debug_print(f"✅ Запрос принят! Task ID: {task_id}")
                debug_print("⏳ Ожидание генерации... Колбэк придёт на ваш сервер")
                
                # Сохраняем task_id для отслеживания
                append_to_table(CALLBACK_TABLE, [
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    task_id,
                    "ожидание",
                    callback_url
                ])
            else:
                debug_print(f"⚠️ Ошибка в ответе: {result.get('msg')}")
        else:
            debug_print(f"❌ Ошибка HTTP {response.status_code}")
            debug_print(f"📦 Ответ: {response.text}")
            
            # Отображаем ошибку в таблице
            display_in_table(RESULT_TABLE, {
                "Status": "❌ Ошибка",
                "Callback URL": callback_url,
                "Error Code": str(response.status_code),
                "Response": response.text[:100],
                "Time": datetime.now().strftime("%H:%M:%S")
            })
            
    except Exception as e:
        debug_print(f"❌ Ошибка при отправке запроса: {e}")
        display_in_table(RESULT_TABLE, {
            "Status": "❌ Исключение",
            "Error": str(e),
            "Time": datetime.now().strftime("%H:%M:%S")
        })

def onButtonPress():
    """Вызывается при нажатии кнопки"""
    debug_print("=" * 60)
    debug_print("🔘 Кнопка нажата!")
    send_suno_request()
    debug_print("=" * 60 + "\n")
# В вашем script1 добавьте функцию для записи в таблицу

def write_to_table(data_dict):
    """Записывает данные в result_display table"""
    table = op('result_display')
    if table:
        table.clear()
        for key, value in data_dict.items():
            table.appendRow([key, str(value)])

def append_to_table(row_data):
    """Добавляет строку в callback_data table"""
    table = op('callback_data')
    if table:
        table.appendRow(row_data)

# Функция для обновления статуса колбэков (можно вызывать отдельно)
def check_callback_status():
    """Проверяет статус колбэков (можно вызывать по таймеру)"""
    # Здесь можно добавить логику проверки файлов на диске
    pass

# Автоматически вызываем при запуске скрипта (опционально)
if __name__ == "__main__":
    send_suno_request()