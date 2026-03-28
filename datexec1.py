# datexec1 - проверка пути
def onMomentaryOn():
    # Проверяем, находится ли кнопка по указанному пути
    try:
        button = op('../../buttonMomentary')
        print(f"✅ Кнопка найдена! Путь: {button.path}")
        print(f"   Имя: {button.name}")
        print(f"   Тип: {button.type}")
        
        # Пробуем изменить цвет
        button.par.bgcolor = (1, 0, 0, 1)
        print("   Цвет изменён на красный")
        
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        print("   Кнопка не найдена по пути '../../buttonMomentary'")
    return