from flask import Flask, request, jsonify
import requests
import json
import os
import threading
import time
from datetime import datetime

app = Flask(__name__)

# =========================================================
# КОНСТАНТЫ
# =========================================================
OUTPUT_DIR = r"D:\TouchDesigner\Samples\Audio\sunoFiles"
API_TOKEN = "dd9c501ebf0f845d5032df16f0d9052f"

# OpenI proxy configuration
USE_OPENI_PROXY = True  # Включить/выключить прокси
OPENI_API_URL = "https://api.suno.ai"  # Базовый URL OpenI
OPENI_PROXY_URL = "https://openi.proxy/suno"  # Альтернативный прокси-URL

# Счётчик для отслеживания количества полученных треков
track_counter = 0
counter_lock = threading.Lock()

# =========================================================
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# =========================================================
def get_next_track_number():
    global track_counter
    with counter_lock:
        track_counter += 1
        return track_counter

def safe_filename(text):
    invalid_chars = '<>:"/\\|?*'
    for char in invalid_chars:
        text = text.replace(char, '_')
    return text.strip() or None

def make_api_request(method, endpoint, data=None, params=None):
    """
    Универсальная функция для запросов к API через OpenI или напрямую
    """
    headers = {
        "Authorization": f"Bearer {API_TOKEN}",
        "Content-Type": "application/json"
    }
    
    if USE_OPENI_PROXY:
        # Используем OpenI прокси [citation:1]
        base_url = OPENI_API_URL
        # Добавляем заголовки для прокси
        headers["X-Proxy-Provider"] = "openi"
    else:
        base_url = "https://api.sunoapi.org"
    
    url = f"{base_url}{endpoint}"
    
    try:
        if method == "GET":
            response = requests.get(url, headers=headers, params=params, timeout=30)
        elif method == "POST":
            response = requests.post(url, headers=headers, json=data, timeout=30)
        else:
            return None
            
        if response.status_code == 200:
            return response.json()
        else:
            print(f"   API ошибка {response.status_code}: {response.text}")
            return None
    except Exception as e:
        print(f"   Ошибка API запроса: {e}")
        return None

def get_fresh_audio_url(song_id):
    """
    Получает свежую ссылку на аудио по ID песни через OpenI [citation:1]
    """
    print(f"   Запрос свежей ссылки для song_id: {song_id}")
    
    # Добавляем задержку для уверенности
    time.sleep(2)
    
    for attempt in range(5):
        try:
            # Используем OpenI API для получения информации о песне [citation:2]
            result = make_api_request(
                "GET", 
                f"/api/v1/song", 
                params={"ids": song_id}
            )
            
            if result and result.get("code") == 200 and result.get("data"):
                songs = result["data"]
                if songs and len(songs) > 0:
                    new_url = songs[0].get("audio_url") or songs[0].get("download_url")
                    if new_url:
                        print(f"   ✅ Получена свежая ссылка через OpenI")
                        return new_url
            
            print(f"   ⚠️ Попытка {attempt+1}/5: песня ещё не готова")
            
        except Exception as e:
            print(f"   ❌ Ошибка: {e}")
        
        wait_time = 5 * (attempt + 1)
        print(f"   Ожидание {wait_time} сек...")
        time.sleep(wait_time)
    
    return None

def check_song_status(song_id):
    """
    Проверяет статус песни через API [citation:2]
    """
    print(f"   Проверка статуса для song_id: {song_id}")
    
    result = make_api_request(
        "GET",
        f"/api/v1/generate/record-info",
        params={"taskId": song_id}
    )
    
    if result and result.get("code") == 200 and result.get("data"):
        status_data = result["data"]
        if status_data.get("status") == "SUCCESS" and status_data.get("response"):
            songs = status_data["response"].get("data", [])
            if songs and len(songs) > 0:
                new_url = songs[0].get("audio_url")
                if new_url:
                    print(f"   ✅ Получена свежая ссылка через status check")
                    return new_url
    
    return None

def download_with_retry_and_partial(url, max_retries=50, timeout=300):
    """
    УЛУЧШЕННАЯ ВЕРСИЯ: скачивает файл с поддержкой докачки через OpenI
    """
    downloaded_size = 0
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Accept': '*/*',
        'Accept-Encoding': 'gzip, deflate, br',
        'Connection': 'keep-alive',
        'Cache-Control': 'no-cache'
    }
    
    # Если используем OpenI, добавляем специальные заголовки
    if USE_OPENI_PROXY:
        headers["X-Proxy-Provider"] = "openi"
    
    # Создаём сессию с увеличенными таймаутами
    session = requests.Session()
    session.mount('https://', requests.adapters.HTTPAdapter(
        max_retries=0,
        pool_connections=5,
        pool_maxsize=5,
        pool_block=False
    ))
    
    # Получаем информацию о файле
    try:
        head = session.head(url, timeout=30, headers=headers)
        total_size = int(head.headers.get('Content-Length', 0))
        accept_ranges = head.headers.get('Accept-Ranges', 'none')
        print(f"   Общий размер: {total_size/1024/1024:.2f} MB")
        print(f"   Поддержка докачки: {accept_ranges}")
    except Exception as e:
        print(f"   Не удалось получить информацию о файле: {e}")
        total_size = 0
        accept_ranges = 'none'
    
    for attempt in range(max_retries):
        try:
            current_headers = headers.copy()
            if downloaded_size > 0 and accept_ranges == 'bytes':
                current_headers['Range'] = f'bytes={downloaded_size}-'
                print(f"   Попытка {attempt+1}/{max_retries} - докачка с {downloaded_size/1024/1024:.2f} MB")
            else:
                print(f"   Попытка {attempt+1}/{max_retries} - загрузка с начала")
                downloaded_size = 0
            
            resp = session.get(
                url, 
                stream=True, 
                timeout=timeout, 
                headers=current_headers,
                allow_redirects=True
            )
            
            if resp.status_code in (200, 206):
                return resp, downloaded_size, total_size, accept_ranges, session
            elif resp.status_code == 416:
                print(f"   Файл уже полностью скачан (код 416)")
                return None, downloaded_size, total_size, accept_ranges, session
            else:
                print(f"   Сервер вернул код {resp.status_code}")
        except requests.exceptions.Timeout:
            print(f"   Таймаут при попытке {attempt+1}")
        except requests.exceptions.ConnectionError as e:
            print(f"   Ошибка соединения: {e}")
        except Exception as e:
            print(f"   Ошибка: {e}")
        
        if attempt < max_retries - 1:
            wait = min(60, 5 * (2 ** (attempt // 5)))
            print(f"   Ожидание {wait} сек...")
            time.sleep(wait)
    
    return None, 0, 0, 'none', session

# =========================================================
# ОСНОВНАЯ ФУНКЦИЯ ОБРАБОТКИ КОЛБЭКА
# =========================================================
def process_callback_data(data, timestamp):
    """Обрабатывает данные в фоне и скачивает MP3 в OUTPUT_DIR"""
    try:
        print(f"\n[{timestamp}] [PROCESSING] Начинаю обработку...")
        
        # Создаём папку, если её нет
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        
        date_str = datetime.now().strftime("%d_%m_%Y")
        
        if data and data.get("code") == 200:
            tracks = data.get("data", {}).get("data", [])
            if not tracks:
                print(f"[{timestamp}] [PROCESSING] Нет треков в ответе")
                return
            
            for i, track in enumerate(tracks):
                audio_url = track.get("audio_url")
                song_id = track.get("id")
                
                if not audio_url:
                    print(f"[{timestamp}] [PROCESSING] Нет audio_url в треке")
                    continue
                
                # Определяем базовое имя файла
                track_title = track.get('title', '').strip()
                if track_title:
                    safe = safe_filename(track_title)
                    base_filename = safe if safe else f"{date_str}_{i+1}"
                else:
                    base_filename = f"{date_str}_{i+1}"
                    print(f"[{timestamp}] [PROCESSING] Название не найдено, использую {base_filename}")
                
                print(f"[{timestamp}] [PROCESSING] Скачивание: {audio_url}")
                
                # Пробуем скачать с текущей ссылкой
                current_url = audio_url
                download_success = False
                
                for url_attempt in range(3):
                    print(f"[{timestamp}] [PROCESSING] Попытка {url_attempt+1}/3")
                    
                    response, downloaded, total, accept_ranges, session = download_with_retry_and_partial(current_url)
                    
                    if response:
                        # Определяем расширение
                        content_type = response.headers.get('content-type', '')
                        ext = '.mp3'
                        if 'audio/wav' in content_type:
                            ext = '.wav'
                        elif 'audio/ogg' in content_type:
                            ext = '.ogg'
                        
                        # Формируем путь к файлу
                        base_path = os.path.join(OUTPUT_DIR, base_filename)
                        final_path = base_path + ext
                        
                        counter = 1
                        while os.path.exists(final_path):
                            final_path = os.path.join(OUTPUT_DIR, f"{base_filename}_{counter}{ext}")
                            counter += 1
                        
                        temp_path = final_path + '.partial'
                        
                        mode = 'ab' if downloaded > 0 else 'wb'
                        with open(temp_path, mode) as f:
                            chunk_count = 0
                            for chunk in response.iter_content(chunk_size=65536):
                                if chunk:
                                    f.write(chunk)
                                    chunk_count += 1
                                    if chunk_count % 25 == 0:
                                        current_size = os.path.getsize(temp_path)
                                        print(f"      Скачано: {current_size/1024/1024:.2f} MB")
                        
                        final_size = os.path.getsize(temp_path)
                        
                        if total > 0 and final_size >= total:
                            os.rename(temp_path, final_path)
                            print(f"[{timestamp}] [PROCESSING] MP3 полностью скачан: {final_path}")
                            download_success = True
                            
                            info_path = final_path.replace(ext, '_info.txt')
                            with open(info_path, 'w', encoding='utf-8') as f:
                                f.write(f"Title: {track.get('title', 'unknown')}\n")
                                f.write(f"Song ID: {song_id}\n")
                                f.write(f"Downloaded: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}\n")
                                if 'duration' in track:
                                    f.write(f"Duration: {track['duration']} sec\n")
                            break
                        else:
                            print(f"[{timestamp}] [PROCESSING] Частично скачано: {final_size/1024/1024:.2f} MB")
                            
                            if total > 0 and final_size < total * 0.8 and url_attempt == 0:
                                print(f"[{timestamp}] [PROCESSING] Скачано меньше 80%, пробую свежую ссылку...")
                                new_url = get_fresh_audio_url(song_id)
                                if new_url and new_url != current_url:
                                    current_url = new_url
                                    continue
                    
                    if not response and url_attempt == 1 and song_id:
                        print(f"[{timestamp}] [PROCESSING] Пробую получить ссылку через статус...")
                        new_url = check_song_status(song_id)
                        if new_url and new_url != current_url:
                            current_url = new_url
                            continue
                
                if not download_success and song_id:
                    print(f"[{timestamp}] [PROCESSING] Не удалось скачать трек {song_id} полностью")
        
        else:
            print(f"[{timestamp}] [PROCESSING] В данных нет аудио или code != 200")
    
    except Exception as e:
        print(f"[{timestamp}] [PROCESSING] Ошибка: {e}")
        import traceback
        traceback.print_exc()

# =========================================================
# МАРШРУТЫ FLASK
# =========================================================
@app.route("/callback", methods=["POST"])
def callback():
    raw_data = request.get_data(as_text=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    try:
        print(f"\n[{timestamp}] [CALLBACK] ПОЛУЧЕН POST ЗАПРОС!")
    except: pass
    try:
        print(f"[{timestamp}] [CALLBACK] Headers: {dict(request.headers)}")
    except: pass
    try:
        print(f"[{timestamp}] [CALLBACK] Длина данных: {len(raw_data)} байт")
    except: pass
    
    try:
        data = json.loads(raw_data)
        print(f"[{timestamp}] [CALLBACK] JSON успешно распарсен")
    except json.JSONDecodeError as e:
        print(f"[{timestamp}] [CALLBACK] Ошибка парсинга JSON: {e}")
        data = None
    except Exception as e:
        print(f"[{timestamp}] [CALLBACK] Неизвестная ошибка: {e}")
        data = None
    
    if data:
        thread = threading.Thread(target=process_callback_data, args=(data, timestamp))
        thread.daemon = True
        thread.start()
    
    return jsonify({"status": "ok", "received": True, "timestamp": timestamp})

@app.route("/", methods=["GET"])
def home():
    proxy_status = "включён" if USE_OPENI_PROXY else "выключен"
    return f"""
    <html>
        <body>
            <h1>Suno Callback Server работает!</h1>
            <p>Файлы сохраняются в: {OUTPUT_DIR}</p>
            <p>Таймаут скачивания: 300 сек, 50 попыток</p>
            <p>OpenI прокси: {proxy_status}</p>
            <p>Поддержка обновления ссылок по Song ID</p>
        </body>
    </html>
    """

@app.route("/callback", methods=["GET"])
def test_callback():
    return "GET запрос на /callback — используйте POST"

@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "port": 3000,
        "openi_proxy": USE_OPENI_PROXY
    })

# =========================================================
# ТОЧКА ВХОДА
# =========================================================
if __name__ == '__main__':
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    track_counter = 0
    print("\n" + "="*80)
    print("SUNO CALLBACK SERVER (С ПОДДЕРЖКОЙ OPENI)")
    print("="*80)
    print(f"Port: 3000")
    print(f"Callback: http://127.0.0.1:3000/callback")
    print(f"Выходная папка: {OUTPUT_DIR}")
    print(f"OpenI прокси: {'включён' if USE_OPENI_PROXY else 'выключен'}")
    print("Таймаут скачивания: 300 сек, 50 попыток")
    print("Трёхуровневая стратегия скачивания")
    print("Server ready...")
    print("="*80 + "\n")
    
    app.run(host='0.0.0.0', port=3000, debug=True, threaded=True)