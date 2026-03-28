# Suno API запрос из TouchDesigner
import requests
import json
import os
from datetime import datetime

def onButtonPress():
    """Вызывается при нажатии кнопки (для Execute DAT)"""
    print("=" * 60)
    print("🔘 Кнопка нажата!")
    send_suno_request()
    print("=" * 60 + "\n")

def send_suno_request():
    """Отправляет запрос к Suno API"""
    
    # 1. Получаем callback URL из файла
    callback_url = get_callback_url()
    if not callback_url:
        print("❌ Нет callback URL. Запустите run_suno_pipeline.py сначала")
        update_display("❌ Ошибка", "Нет callback URL")
        return
    
    print(f"📡 Использую callback URL: {callback_url}")
    update_display("📡 Отправка...", callback_url)
    
    # 2. Настройки API (из вашего файла)
    api_url = "https://api.sunoapi.org/api/v1/generate"
    api_token = "dd9c501ebf0f845d5032df16f0d9052f"
    
    headers = {
        "Authorization": f"Bearer {api_token}",
        "Content-Type": "application/json"
    }
    
    # 3. Данные запроса (из вашего файла)
    data = {
        "customMode": True,
        "instrumental": True,
        "model": "V4_5ALL",
        "callBackUrl": callback_url,
        "prompt": "A calm and relaxing piano track with soft melodies",
        "style": "Classical",
        "title": "Peaceful Piano Meditation"
    }
    
    print("🚀 Отправка запроса к Suno API...")
    
    try:
        # 4. Отправляем POST запрос
        response = requests.post(api_url, headers=headers, json=data, timeout=30)
        
        print(f"📊 Статус ответа: {response.status_code}")
        
        # 5. Обрабатываем ответ
        if response.status_code == 200:
            result = response.json()
            print(f"📦 Ответ: {json.dumps(result, indent=2, ensure_ascii=False)}")
            
            # Извлекаем taskId
            task_id = result.get("data", {}).get("taskId", "N/A")
            message = result.get("msg", "N/A")
            
            # Обновляем отображение
            update_display("✅ Успех", callback_url, str(response.status_code), task_id, message)
            
            # Сохраняем в историю
            save_to_history(task_id, callback_url)
            
        else:
            print(f"❌ Ошибка HTTP {response.status_code}")
            print(f"📦 Ответ: {response.text[:200]}")
            update_display("❌ Ошибка", callback_url, str(response.status_code), response.text[:100])
            
    except requests.exceptions.ConnectionError:
        print("❌ Ошибка соединения - проверьте интернет")
        update_display("❌ Нет соединения", callback_url)
    except requests.exceptions.Timeout:
        print("❌ Таймаут - сервер не ответил")
        update_display("❌ Таймаут", callback_url)
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        update_display("❌ Исключение", callback_url, str(e))

def get_callback_url():
    """Загружает URL из файла current_pinggy_url.txt"""
    url_file = "current_pinggy_url.txt"
    
    # Возможные пути к файлу
    possible_paths = [
        url_file,
        "D:/studying/ВКР TD/" + url_file,
        os.path.join(os.path.dirname(os.path.abspath(__file__)), url_file) if '__file__' in locals() else None
    ]
    
    for path in possible_paths:
        if path and os.path.exists(path):
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    url = f.read().strip()
                    print(f"✅ URL загружен из {path}")
                    return url
            except Exception as e:
                print(f"⚠️ Ошибка чтения {path}: {e}")
    
    print(f"❌ Файл {url_file} не найден")
    return None

def update_display(status, callback_url="", code="", task_id="", message=""):
    """Обновляет таблицу result_display"""
    try:
        table = op('result_display')
        if not table:
            # Создаем таблицу, если её нет
            table = parent().create(tableDAT, 'result_display')
        
        table.clear()
        table.appendRow(["Status", status])
        table.appendRow(["Time", datetime.now().strftime("%H:%M:%S")])
        
        if callback_url:
            table.appendRow(["Callback URL", callback_url])
        if code:
            table.appendRow(["Status Code", code])
        if task_id and task_id != "N/A":
            table.appendRow(["Task ID", task_id])
        if message and message != "N/A":
            table.appendRow(["Message", message])
            
        # Принудительно обновляем
        table.dirty = True
        
    except Exception as e:
        print(f"⚠️ Ошибка обновления таблицы: {e}")

def save_to_history(task_id, callback_url):
    """Сохраняет задачу в историю callback_data"""
    try:
        table = op('callback_data')
        if not table:
            table = parent().create(tableDAT, 'callback_data')
            table.appendRow(["Timestamp", "Task ID", "Status", "Callback URL"])
        
        table.appendRow([
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            task_id,
            "ожидание",
            callback_url
        ])
        
        table.dirty = True
        
    except Exception as e:
        print(f"⚠️ Ошибка сохранения истории: {e}")

# Функция для Execute DAT
def onMomentaryOn():
    """Для подключения к кнопке"""
    onButtonPress()

# Для тестирования можно запустить напрямую
if __name__ == "__main__":
    send_suno_request()