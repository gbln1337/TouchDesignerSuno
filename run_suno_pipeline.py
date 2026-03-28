import subprocess
import time
import re
import os
import sys
import threading
import signal
import ctypes
import json
import psutil
import requests
from datetime import datetime

# Для Windows 11 - улучшенная работа с консолью
kernel32 = ctypes.windll.kernel32
kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)

FLASK_SCRIPT = "callback_server.py"
REQUEST_JSON = "request.json"
CLOUDPUB_EXE = "clo.exe"  # Исполняемый файл CloudPub

class SunoPipeline:
    def __init__(self):
        self.flask_process = None
        self.cloudpub_process = None
        self.cloudpub_window_title = "CloudPub Tunnel"
        self.cloudpub_pid = None
        self.cloudpub_url = None
        self.flask_ready = False
        self.project_dir = os.path.dirname(os.path.abspath(__file__))
        
        # Поля для запроса к Suno
        self.customMode = True
        self.instrumental = True
        self.model = "V4_5ALL"
        self.prompt = ""
        self.style = ""
        self.title = ""
        self.personaId = ""
        self.personaModel = ""
        self.negativeTags = ""
        self.vocalGender = ""
        self.styleWeight = 0.65
        self.weirdnessConstraint = 0.65
        self.audioWeight = 0.65

    # =========================================================
    # ВСПОМОГАТЕЛЬНЫЕ МЕТОДЫ ДЛЯ ВВОДА
    # =========================================================
    def get_float_input(self, prompt_text, default_value, min_val=0.0, max_val=1.0, unit=""):
        """Запрашивает число с плавающей точкой с валидацией"""
        unit_text = f" {unit}" if unit else ""
        while True:
            user_input = input(f"{prompt_text} [{min_val}-{max_val}{unit_text}] (Enter = {default_value}): ").strip()
            if user_input == "":
                print(f"   ✅ Использовано значение по умолчанию: {default_value}")
                return default_value
            try:
                value = float(user_input)
                if min_val <= value <= max_val:
                    print(f"   ✅ Принято: {value}")
                    return value
                else:
                    print(f"   ❌ Значение должно быть от {min_val} до {max_val}")
            except ValueError:
                print("   ❌ Введите корректное число (используйте точку, например 0.65)")

    def get_int_input(self, prompt_text, default_value, min_val=None, max_val=None, unit=""):
        """Запрашивает целое число с валидацией"""
        unit_text = f" {unit}" if unit else ""
        range_text = ""
        if min_val is not None and max_val is not None:
            range_text = f" [{min_val}-{max_val}]"
        elif min_val is not None:
            range_text = f" [≥{min_val}]"
        elif max_val is not None:
            range_text = f" [≤{max_val}]"
            
        while True:
            user_input = input(f"{prompt_text}{range_text}{unit_text} (Enter = {default_value}): ").strip()
            if user_input == "":
                print(f"   ✅ Использовано значение по умолчанию: {default_value}")
                return default_value
            try:
                value = int(user_input)
                if (min_val is None or value >= min_val) and (max_val is None or value <= max_val):
                    print(f"   ✅ Принято: {value}")
                    return value
                else:
                    print(f"   ❌ Значение должно быть {range_text}")
            except ValueError:
                print("   ❌ Введите целое число")

    def get_string_input(self, prompt_text, required=True, example=""):
        """Запрашивает строку с валидацией"""
        example_text = f"\n   Пример: {example}" if example else ""
        while True:
            print(f"{prompt_text}{example_text}")
            user_input = input("--> ").strip()
            
            if not user_input:
                if required:
                    print("   ❌ Это поле обязательно для заполнения!")
                    continue
                else:
                    print("   ⚠️ Поле оставлено пустым")
                    return ""
            
            print(f"   ✅ Принято: {user_input[:50]}{'...' if len(user_input) > 50 else ''}")
            return user_input

    def get_choice_input(self, prompt_text, options_dict, default=None):
        """Запрашивает выбор из списка опций"""
        print(f"\n{prompt_text}")
        print("-" * 50)
        for key, value in options_dict.items():
            print(f"   {key}. {value}")
        
        while True:
            default_text = f" (Enter = {default})" if default else ""
            choice = input(f"\n--> Выберите номер{default_text}: ").strip()
            
            if choice == "" and default:
                selected = default
                print(f"   ✅ Выбрано по умолчанию: {options_dict[default]}")
                return options_dict[default]
            
            if choice in options_dict:
                print(f"   ✅ Выбрано: {options_dict[choice]}")
                return options_dict[choice]
            else:
                print(f"   ❌ Выберите номер от 1 до {len(options_dict)}")

    def get_yes_no_input(self, prompt_text, default=True):
        """Запрашивает ответ Да/Нет"""
        default_text = "Y/n" if default else "y/N"
        while True:
            choice = input(f"{prompt_text} ({default_text}): ").strip().lower()
            if choice == "":
                return default
            if choice in ['y', 'yes', 'да', 'д']:
                return True
            if choice in ['n', 'no', 'нет', 'н']:
                return False
            print("   ❌ Введите Y (да) или N (нет)")

    # =========================================================
    # ЗАПУСК FLASK
    # =========================================================
    def start_flask_in_same_window(self):
        """Запускает Flask в том же окне"""
        print("[1/4] Запуск Flask сервера в этом же окне...")
        
        def run_flask():
            self.flask_process = subprocess.Popen(
                ["python", "-u", FLASK_SCRIPT],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                universal_newlines=True
            )
            
            for line in self.flask_process.stdout:
                if line:
                    print(f"[Flask] {line.rstrip()}")
                    if "Running on all addresses" in line:
                        self.flask_ready = True
        
        flask_thread = threading.Thread(target=run_flask, daemon=True)
        flask_thread.start()
        
        print("   ⏳ Ожидание запуска Flask (5 секунд)...")
        time.sleep(5)
        
        import requests
        for i in range(10):
            try:
                response = requests.get("http://127.0.0.1:3000", timeout=1)
                if response.status_code == 200:
                    print("   ✅ Flask запущен и отвечает")
                    return True
            except:
                print(f"      Попытка {i+1}/10...", end='\r')
                time.sleep(1)
        
        print("\n   ❌ Flask не отвечает")
        return False

    # =========================================================
    # ЗАПУСК CLOUDPUB И АВТОМАТИЧЕСКОЕ ПОЛУЧЕНИЕ URL
    # =========================================================
    def start_cloudpub_and_get_url(self):
        """Запускает CloudPub, захватывает вывод и автоматически извлекает URL"""
        print("\n[2/4] Запуск CloudPub туннеля с авто-захватом URL...")
        
        cloudpub_path = os.path.join(self.project_dir, CLOUDPUB_EXE)
        if not os.path.exists(cloudpub_path):
            print(f"   ❌ Файл {CLOUDPUB_EXE} не найден!")
            return None
        
        # Команда для запуска CloudPub (без start cmd /k, чтобы захватить вывод)
        cmd = f'cd /d "{self.project_dir}" && {CLOUDPUB_EXE} publish http 3000'
        
        try:
            # Запускаем процесс с захватом stdout
            self.cloudpub_process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                shell=True
            )
            
            print("   ⏳ Ожидание URL от CloudPub...")
            
            # Читаем вывод построчно в реальном времени
            url = None
            for line in iter(self.cloudpub_process.stdout.readline, ''):
                if line:
                    print(f"[CloudPub] {line.strip()}")
                    
                    # Ищем URL в строке (формат: https://something.cloudpub.ru)
                    match = re.search(r'(https?://[a-zA-Z0-9.-]+\.cloudpub\.ru(?::\d+)?)', line)
                    if match and not url:
                        url = match.group(1)
                        print(f"\n   ✅ URL автоматически обнаружен: {url}")
                        break  # Прекращаем чтение после нахождения URL
            
            # Даём процессу немного времени на стабилизацию
            time.sleep(2)
            
            if url:
                self.cloudpub_url = url
                full_callback = f"{self.cloudpub_url}/callback"
                print(f"   📞 Полный callback URL: {full_callback}")
                return full_callback
            else:
                print("   ❌ URL не обнаружен в выводе CloudPub")
                return None
                
        except Exception as e:
            print(f"   ❌ Ошибка запуска CloudPub: {e}")
            return None

    # =========================================================
    # ВВОД ПАРАМЕТРОВ ТРЕКА
    # =========================================================
    def get_required_parameters(self):
        """Запрашивает обязательные параметры"""
        print("\n" + "="*70)
        print("📝 ВВОД ОБЯЗАТЕЛЬНЫХ ПАРАМЕТРОВ")
        print("="*70)
        
        # 1. Тип композиции (instrumental)
        self.instrumental = self.get_yes_no_input(
            "🎵 Будет ли композиция инструментальной (без вокала)?",
            default=True
        )
        
        # 2. Стиль музыки
        style_options = {
            "1": "Pop",
            "2": "Rock",
            "3": "Electronic",
            "4": "Classical",
            "5": "Jazz",
            "6": "Hip-Hop",
            "7": "R&B",
            "8": "Ambient",
            "9": "Metal",
            "10": "Другой (ввести вручную)"
        }
        style_choice = self.get_choice_input(
            "🎸 ВЫБЕРИТЕ МУЗЫКАЛЬНЫЙ СТИЛЬ:",
            style_options,
            default="4"
        )
        
        if style_choice == "Другой (ввести вручную)":
            self.style = self.get_string_input(
                "   Введите ваш стиль на английском:",
                required=True,
                example="Synthwave, Lo-Fi, Orchestral"
            )
        else:
            self.style = style_choice
        
        # 3. Промпт (описание)
        print("\n" + "="*50)
        print("📝 ОПИСАНИЕ ТРЕКА (PROMPT)")
        print("="*50)
        print("Введите подробное описание желаемой музыки на АНГЛИЙСКОМ языке.")
        print("\nПримеры:")
        print("  • 'A calm and relaxing piano track with soft melodies'")
        print("  • 'Upbeat electronic dance music with heavy bass and synth leads'")
        
        self.prompt = self.get_string_input(
            "\n--> Введите промпт:",
            required=True
        )
        
        # 4. Название трека
        print("\n" + "="*50)
        print("📌 НАЗВАНИЕ ТРЕКА (TITLE)")
        print("="*50)
        
        self.title = self.get_string_input(
            "--> Введите название:",
            required=True,
            example="Summer Memories, Night Drive, etc."
        )

    def get_optional_parameters(self):
        """Запрашивает необязательные параметры"""
        print("\n" + "="*70)
        print("⚙️  НЕОБЯЗАТЕЛЬНЫЕ ПАРАМЕТРЫ")
        print("="*70)
        print("Эти параметры можно пропустить (нажать Enter), будут использованы значения по умолчанию.")
        
        # Persona ID (опционально)
        use_persona = self.get_yes_no_input(
            "\n👤 Хотите использовать персону (persona) для генерации?",
            default=False
        )
        
        if use_persona:
            self.personaId = self.get_string_input(
                "   Введите Persona ID:",
                required=True,
                example="persona_123"
            )
            self.personaModel = self.get_string_input(
                "   Введите Persona Model:",
                required=True,
                example="style_persona"
            )
        
        # Negative Tags (опционально)
        use_negative = self.get_yes_no_input(
            "\n🚫 Хотите указать нежелательные теги (negative tags)?",
            default=False
        )
        
        if use_negative:
            self.negativeTags = self.get_string_input(
                "   Введите нежелательные теги (через запятую):",
                required=True,
                example="Heavy Metal, Upbeat Drums"
            )
        
        # Vocal Gender (только если не instrumental)
        if not self.instrumental:
            print("\n🎤 ВОКАЛ")
            gender_options = {
                "1": "m (мужской)",
                "2": "f (женский)",
                "3": "Не указывать"
            }
            gender_choice = self.get_choice_input(
                "Выберите пол вокалиста:",
                gender_options,
                default="3"
            )
            if gender_choice != "Не указывать":
                self.vocalGender = gender_choice[0]
        
        # Весовые коэффициенты
        print("\n⚖️  ВЕСОВЫЕ КОЭФФИЦИЕНТЫ")
        print("Значения от 0 до 1, где 0.5 - нейтрально, 1 - максимальное влияние.")
        
        self.styleWeight = self.get_float_input(
            "   Style Weight (влияние стиля на результат)",
            default_value=0.65,
            min_val=0.0,
            max_val=1.0,
            unit="(0-1)"
        )
        
        self.weirdnessConstraint = self.get_float_input(
            "   Weirdness Constraint (уровень экспериментов/необычности)",
            default_value=0.65,
            min_val=0.0,
            max_val=1.0,
            unit="(0-1)"
        )
        
        self.audioWeight = self.get_float_input(
            "   Audio Weight (влияние аудио-характеристик)",
            default_value=0.65,
            min_val=0.0,
            max_val=1.0,
            unit="(0-1)"
        )

    # =========================================================
    # РАБОТА С JSON
    # =========================================================
    def update_request_json(self, new_url):
        """Обновляет все поля в request.json"""
        print(f"\n[3/4] Обновление {REQUEST_JSON}...")
        
        try:
            request_json_path = os.path.join(self.project_dir, REQUEST_JSON)
            
            data = {
                "customMode": self.customMode,
                "instrumental": self.instrumental,
                "model": self.model,
                "callBackUrl": new_url,
                "prompt": self.prompt,
                "style": self.style,
                "title": self.title
            }
            
            # Добавляем опциональные поля
            if self.personaId:
                data["personaId"] = self.personaId
            if self.personaModel:
                data["personaModel"] = self.personaModel
            if self.negativeTags:
                data["negativeTags"] = self.negativeTags
            if self.vocalGender:
                data["vocalGender"] = self.vocalGender
            
            data["styleWeight"] = self.styleWeight
            data["weirdnessConstraint"] = self.weirdnessConstraint
            data["audioWeight"] = self.audioWeight
            
            with open(request_json_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            
            print(f"\n   ✅ Файл {REQUEST_JSON} обновлён")
            return True
            
        except Exception as e:
            print(f"   ❌ Ошибка при обновлении: {e}")
            return False

    def show_summary(self):
        """Показывает сводку всех введённых параметров"""
        print("\n" + "="*70)
        print("📊 ИТОГОВАЯ СВОДКА ПАРАМЕТРОВ")
        print("="*70)
        print(f"🌐 Callback URL: {self.cloudpub_url}/callback")
        print(f"🎵 Instrumental: {self.instrumental}")
        print(f"🎸 Style: {self.style}")
        print(f"📝 Prompt: {self.prompt[:50]}...")
        print(f"📌 Title: {self.title}")
        
        if self.personaId:
            print(f"👤 Persona ID: {self.personaId}")
        if self.negativeTags:
            print(f"🚫 Negative Tags: {self.negativeTags}")
        if self.vocalGender:
            print(f"🎤 Vocal Gender: {self.vocalGender}")
        
        print(f"⚖️  Style Weight: {self.styleWeight}")
        print(f"⚖️  Weirdness Constraint: {self.weirdnessConstraint}")
        print(f"⚖️  Audio Weight: {self.audioWeight}")
        print("="*70)

    # =========================================================
    # ОТПРАВКА ЗАПРОСА К SUNO
    # =========================================================
    def send_to_suno(self):
        """Автоматически отправляет запрос к Suno API"""
        print("\n[4/4] Автоматическая отправка запроса к Suno API...")
        
        api_url = "https://api.sunoapi.org/api/v1/generate"
        headers = {
            "Authorization": "Bearer dd9c501ebf0f845d5032df16f0d9052f",
            "Content-Type": "application/json"
        }
        
        request_json_path = os.path.join(self.project_dir, REQUEST_JSON)
        
        try:
            with open(request_json_path, 'r', encoding='utf-8') as f:
                payload = json.load(f)
            
            print(f"   📤 Отправка запроса...")
            print(f"      Prompt: {payload.get('prompt', 'N/A')[:50]}...")
            
            response = requests.post(api_url, headers=headers, json=payload, timeout=30)
            
            if response.status_code == 200:
                result = response.json()
                print(f"\n   ✅ Запрос успешно отправлен!")
                
                if result.get("code") == 200:
                    task_id = result["data"]["taskId"]
                    print(f"   🆔 Task ID: {task_id}")
                    print(f"   ⏳ Ожидание генерации...")
                else:
                    print(f"   ⚠️ Ошибка: {result.get('msg')}")
            else:
                print(f"\n   ❌ Ошибка HTTP {response.status_code}")
                print(f"   📦 Ответ: {response.text}")
                
        except FileNotFoundError:
            print(f"   ❌ Файл {REQUEST_JSON} не найден!")
        except Exception as e:
            print(f"   ❌ Ошибка: {e}")

    # =========================================================
    # ЗАВЕРШЕНИЕ РАБОТЫ
    # =========================================================
    def close_cloudpub_force(self):
        """Принудительное закрытие CloudPub"""
        print("\n   🔍 Закрытие CloudPub...")
        
        try:
            subprocess.run('taskkill /IM clo.exe /F', shell=True, capture_output=True)
            print("   ✅ Все clo процессы закрыты")
        except:
            pass

    def cleanup(self):
        """Очистка при завершении"""
        print("\n🛑 Завершение работы...")
        
        self.close_cloudpub_force()
        
        if self.flask_process:
            print("   🔍 Остановка Flask...")
            self.flask_process.terminate()
            try:
                self.flask_process.wait(timeout=5)
            except:
                self.flask_process.kill()
            print("   ✅ Flask остановлен")
        
        print("✅ Скрипт завершён")

    # =========================================================
    # ОСНОВНОЙ ЦИКЛ
    # =========================================================
    def run(self):
        """Основная функция"""
        try:
            print("\n" + "="*70)
            print("🚀 SUNO PIPELINE с CLOUDPUB (авто-отправка)")
            print("="*70)
            
            if not self.start_flask_in_same_window():
                return

            # Запускаем CloudPub и автоматически получаем URL
            callback_url = self.start_cloudpub_and_get_url()
            if not callback_url:
                return

            # Ввод параметров трека
            self.get_required_parameters()
            self.get_optional_parameters()
            
            # Показываем сводку и подтверждение
            self.show_summary()
            
            confirm = self.get_yes_no_input(
                "\n✅ Сохранить параметры и запустить?",
                default=True
            )
            
            if not confirm:
                print("\n⚠️ Операция отменена")
                return
            
            # Обновляем файл и отправляем запрос
            self.update_request_json(callback_url)
            self.send_to_suno()

            print("\n⏳ Ожидание колбэков... Нажмите Ctrl+C для выхода")
            while True:
                time.sleep(1)
                
        except KeyboardInterrupt:
            print("\n\n🛑 Получен сигнал остановки...")
        finally:
            self.cleanup()

if __name__ == "__main__":
    if sys.platform == 'win32':
        os.system('chcp 65001 > nul')
    
    pipeline = SunoPipeline()
    pipeline.run()