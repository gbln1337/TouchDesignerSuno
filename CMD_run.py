
import subprocess
import os
import time
last_call = 0

def onOffToOn(panelValue):
    global last_call
    now = time.time()
    if now - last_call < 0.3:  # защита от повторных вызовов в течение 0.3 сек
        return
    last_call = now
    run_suno_pipeline()
    return
def run_suno_pipeline():
    print("run_suno_pipeline вызвана!")
    try:
        project_path = "D:\\studying\\ВКР TD"
        
        # Проверяем существование папки
        if not os.path.exists(project_path):
            print(f"Папка не найдена: {project_path}")
            return
        cmd = f'cd /d "{project_path}" && python run_suno_pipeline.py'
        print(f"   Команда: {cmd}")
        
        subprocess.Popen(
            ['cmd', '/c', 'start', 'cmd', '/k', cmd],
            shell=True
        )
        print("Команда выполнена")
        
    except Exception as e:
        print(f"Ошибка: {e}")
    
def whileOn(panelValue):
    # Вызывается, пока значение = 1 (удержание)
    # Можно оставить пустым
    return

def onOnToOff(panelValue):
    # Вызывается при переходе из 1 в 0 (отпускание)
    # print("onOnToOff: отпускание")
    return

def whileOff(panelValue):
    # Вызывается, пока значение = 0
    return

def onValueChange(panelValue, prev):
    # Вызывается при любом изменении значения (отладочно)
    # print(f"onValueChange: {prev} -> {panelValue}")
    return