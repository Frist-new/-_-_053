import time
import os
import sys
from datetime import datetime
from typing import Dict, List, Tuple, Optional


# ────────────────────────────────────────────
#  ЦВЕТА ДЛЯ ТЕРМИНАЛА
# ─────────────────────────────────────────────

class Colors:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN = "\033[96m"
    WHITE = "\033[97m"
    GRAY = "\033[90m"


# ─────────────────────────────────────────────
#  КЛАСС АЭРОГРИЛЯ
# ────────────────────────────────────────────

class AirFryer:
    """Класс аэрогриля с физикой."""
    
    def __init__(self):
        self.current_temp = 20.0
        self.target_temp = 0.0
        self.time_left = 0
        self.total_time = 0
        self.fan_level = 3
        self.product_weight = None
        self.is_running = False
        self.is_paused = False
        self.lid_is_open = True
        self.current_mode = None
    
    def heat_up(self, seconds: float):
        """Симуляция нагрева."""
        if self.is_running and not self.is_paused and not self.lid_is_open:
            if self.current_temp < self.target_temp:
                self.current_temp += 2.5 * (self.fan_level / 3) * (seconds / 10)
                if self.current_temp > self.target_temp:
                    self.current_temp = self.target_temp
            
            if abs(self.current_temp - self.target_temp) <= 2 and self.time_left > 0:
                self.time_left -= seconds / 60
                if self.time_left <= 0:
                    self.time_left = 0
                    self.is_running = False
                    return True  # Готово
        return False
    
    def get_status(self) -> str:
        """Получить статус."""
        if self.lid_is_open:
            return "КРЫШКА ОТКРЫТА"
        elif not self.is_running:
            return "ВЫКЛЮЧЕН"
        elif self.is_paused:
            return "ПАУЗА"
        elif self.current_temp < self.target_temp * 0.9:
            return "НАГРЕВ"
        else:
            return "ГОТОВКА"


# ─────────────────────────────────────────────
#  СЦЕНАРИИ
# ─────────────────────────────────────────────

class Scenario:
    """Базовый класс сценария."""
    
    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description
        self.steps: List[Dict] = []
    
    def add_step(self, user_action: str, program_action: str, 
                 wait_for_input: bool = True, auto_action: str = None):
        """Добавить шаг сценария."""
        self.steps.append({
            "user_action": user_action,
            "program_action": program_action,
            "wait_for_input": wait_for_input,
            "auto_action": auto_action
        })
    
    def run(self, device: AirFryer):
        """Запуск сценария."""
        print(f"\n{Colors.BOLD}{Colors.CYAN}{'═' * 60}{Colors.RESET}")
        print(f"{Colors.BOLD}{Colors.CYAN}  СЦЕНАРИЙ: {self.name}{Colors.RESET}")
        print(f"{Colors.BOLD}{Colors.CYAN}{'═' * 60}{Colors.RESET}\n")
        print(f"{Colors.GRAY}{self.description}{Colors.RESET}\n")
        
        for i, step in enumerate(self.steps, 1):
            print(f"{Colors.BOLD}━━━ ШАГ {i} из {len(self.steps)} ━━━{Colors.RESET}\n")
            
            # Действие пользователя
            print(f"{Colors.YELLOW}👤 ПОЛЬЗОВАТЕЛЬ:{Colors.RESET}")
            print(f"   {step['user_action']}\n")
            
            # Действие программы
            print(f"{Colors.GREEN}🤖 ПРОГРАММА:{Colors.RESET}")
            print(f"   {step['program_action']}\n")
            
            # Автоматическое действие
            if step.get('auto_action'):
                print(f"{Colors.BLUE}⚙️  АВТОМАТИЧЕСКИ:{Colors.RESET}")
                print(f"   {step['auto_action']}\n")
            
            # Ожидание ввода
            if step.get('wait_for_input', True):
                try:
                    choice = input(f"{Colors.BOLD}[Enter] продолжить | [0] отменить сценарий: {Colors.RESET}").strip()
                    if choice == "0":
                        print(f"\n{Colors.YELLOW}⚠️  Сценарий отменен пользователем.{Colors.RESET}")
                        return False
                except KeyboardInterrupt:
                    print(f"\n{Colors.RED} Прервано пользователем.{Colors.RESET}")
                    return False
            
            print(f"{Colors.GRAY}{'─' * 60}{Colors.RESET}\n")
        
        print(f"{Colors.BOLD}{Colors.GREEN}✅ СЦЕНАРИЙ ЗАВЕРШЕН!{Colors.RESET}\n")
        return True


# ─────────────────────────────────────────────
#  ОПРЕДЕЛЕНИЕ СЦЕНАРИЕВ
# ─────────────────────────────────────────────

def create_scenarios() -> List[Scenario]:
    """Создание всех сценариев."""
    
    scenarios = []
    
    # СЦЕНАРИЙ 1: Картофель фри (быстрый старт)
    scenario1 = Scenario(
        "Картофель фри (Быстрый старт)",
        "Приготовление хрустящего картофеля фри за 15 минут. "
        "Идеально для быстрого перекуса."
    )
    
    scenario1.add_step(
        user_action="Включает аэрогриль кнопкой питания",
        program_action="Инициализация системы, проверка датчиков, отображение приветствия",
        auto_action="Текущая температура: 20°C, Крышка: открыта"
    )
    
    scenario1.add_step(
        user_action="Открывает меню режимов и выбирает 'Картофель фри'",
        program_action="Загрузка параметров режима: 180°C, 15 минут, вентилятор 4/5",
        auto_action="Установлено: Температура 180°C, Время 15 мин"
    )
    
    scenario1.add_step(
        user_action="Закладывает нарезанный картофель (500г) в корзину",
        program_action="Ожидание закрытия крышки",
        wait_for_input=True
    )
    
    scenario1.add_step(
        user_action="Закрывает крышку аэрогриля",
        program_action="Датчик крышки активирован. Проверка готовности к запуску...",
        auto_action="Все параметры установлены. Готов к запуску."
    )
    
    scenario1.add_step(
        user_action="Нажимает кнопку СТАРТ",
        program_action="Запуск нагревательного элемента и вентилятора",
        auto_action="🔥 НАГРЕВ: 20°C → 180°C (примерно 2 минуты)"
    )
    
    scenario1.add_step(
        user_action="Наблюдает за процессом приготовления",
        program_action="Поддержание температуры 180°C, обратный отсчет таймера",
        auto_action="⏱️  Осталось: 15 мин → 0 мин"
    )
    
    scenario1.add_step(
        user_action="Слышит звуковой сигнал окончания",
        program_action="Автоматическое отключение нагрева, звуковой сигнал",
        auto_action="🔔 ГОТОВКА ЗАВЕРШЕНА! Приятного аппетита!"
    )
    
    scenario1.add_step(
        user_action="Открывает крышку и достает готовый картофель",
        program_action="Сброс таймера, переход в режим ожидания",
        auto_action="Температура снижается: 180°C → 20°C"
    )
    
    scenarios.append(scenario1)
    
    # СЦЕНАРИЙ 2: Разогрев готового блюда
    scenario2 = Scenario(
        "Разогрев готового блюда",
        "Быстрый разогрев вчерашнего ужина за 5 минут. "
        "Сохраняет вкус и текстуру блюда."
    )
    
    scenario2.add_step(
        user_action="Включает аэрогриль",
        program_action="Система готова. Текущая температура: 20°C",
        auto_action="Крышка открыта"
    )
    
    scenario2.add_step(
        user_action="Выбирает ручной режим и устанавливает температуру 120°C",
        program_action="Применение настройки температуры",
        auto_action="Целевая температура: 120°C"
    )
    
    scenario2.add_step(
        user_action="Устанавливает время 5 минут",
        program_action="Таймер установлен: 5 минут",
        auto_action="Вентилятор: 3/5 (по умолчанию)"
    )
    
    scenario2.add_step(
        user_action="Помещает тарелку с едой в аэрогриль",
        program_action="Ожидание закрытия крышки",
        wait_for_input=True
    )
    
    scenario2.add_step(
        user_action="Закрывает крышку",
        program_action="Проверка параметров: температура ✓, время ✓, крышка ✓",
        auto_action="Готов к запуску"
    )
    
    scenario2.add_step(
        user_action="Нажимает СТАРТ",
        program_action="Запуск нагрева",
        auto_action="🔥 НАГРЕВ: 20°C → 120°C (примерно 1 минута)"
    )
    
    scenario2.add_step(
        user_action="Ждет окончания",
        program_action="Поддержание температуры, отсчет времени",
        auto_action="⏱️  5 мин → 0 мин"
    )
    
    scenario2.add_step(
        user_action="Слышит сигнал, открывает крышку",
        program_action="Автоматическая остановка, звуковой сигнал",
        auto_action="🔔 Блюдо разогрето!"
    )
    
    scenarios.append(scenario2)
    
    # СЦЕНАРИЙ 3: Сушка фруктов (длительный процесс)
    scenario3 = Scenario(
        "Сушка фруктов (Длительный процесс)",
        "Приготовление сушеных яблок или других фруктов. "
        "Процесс занимает 2 часа. Можно отойти и заняться делами."
    )
    
    scenario3.add_step(
        user_action="Включает аэрогриль",
        program_action="Система инициализирована",
        auto_action="Готов к работе"
    )
    
    scenario3.add_step(
        user_action="Выбирает режим 'Сушка фруктов'",
        program_action="Загрузка параметров: 60°C, 120 минут, вентилятор 2/5",
        auto_action="Низкая температура для бережной сушки"
    )
    
    scenario3.add_step(
        user_action="Раскладывает нарезанные яблоки на решетке",
        program_action="Ожидание загрузки продукта",
        wait_for_input=True
    )
    
    scenario3.add_step(
        user_action="Закрывает крышку и нажимает СТАРТ",
        program_action="Запуск длительного цикла сушки",
        auto_action="🔥 НАГРЕВ: 20°C → 60°C (примерно 3 минуты)"
    )
    
    scenario3.add_step(
        user_action="Уходит заниматься своими делами",
        program_action="Автоматическое поддержание температуры 60°C",
        auto_action="⏱️  Обратный отсчет: 120 мин → 0 мин (2 часа)"
    )
    
    scenario3.add_step(
        user_action="Возвращается через 2 часа",
        program_action="Звуковой сигнал окончания процесса",
        auto_action=" СУШКА ЗАВЕРШЕНА! Фрукты готовы."
    )
    
    scenario3.add_step(
        user_action="Открывает крышку, проверяет готовность",
        program_action="Автоматическое отключение, остывание",
        auto_action="Температура снижается до комнатной"
    )
    
    scenarios.append(scenario3)
    
    # СЦЕНАРИЙ 4: Разморозка продуктов
    scenario4 = Scenario(
        "Разморозка продуктов",
        "Бережная разморозка мяса или рыбы без потери качества. "
        "10 минут при низкой температуре."
    )
    
    scenario4.add_step(
        user_action="Включает аэрогриль",
        program_action="Система готова",
        auto_action="Температура: 20°C"
    )
    
    scenario4.add_step(
        user_action="Выбирает режим 'Разморозка'",
        program_action="Загрузка параметров: 50°C, 10 минут, вентилятор 1/5",
        auto_action="Минимальная скорость для равномерной разморозки"
    )
    
    scenario4.add_step(
        user_action="Достает замороженное мясо из морозилки",
        program_action="Ожидание загрузки продукта",
        wait_for_input=True
    )
    
    scenario4.add_step(
        user_action="Кладет мясо в корзину, закрывает крышку",
        program_action="Проверка готовности",
        auto_action="Все параметры установлены"
    )
    
    scenario4.add_step(
        user_action="Нажимает СТАРТ",
        program_action="Запуск мягкого нагрева",
        auto_action="🔥 НАГРЕВ: 20°C → 50°C (примерно 1 минута)"
    )
    
    scenario4.add_step(
        user_action="Ждет 10 минут",
        program_action="Поддержание 50°C, разморозка продукта",
        auto_action="️  10 мин → 0 мин"
    )
    
    scenario4.add_step(
        user_action="Слышит сигнал, открывает крышку",
        program_action="Автоматическая остановка",
        auto_action="🔔 РАЗМОРОЗКА ЗАВЕРШЕНА! Продукт готов к готовке."
    )
    
    scenario4.add_step(
        user_action="Достает размороженное мясо",
        program_action="Переход в режим ожидания",
        auto_action="Система готова к следующему использованию"
    )
    
    scenarios.append(scenario4)
    
    # СЦЕНАРИЙ 5: Ручной режим (полная настройка)
    scenario5 = Scenario(
        "Ручной режим (Полная настройка)",
        "Полный контроль над всеми параметрами. "
        "Для опытных пользователей и экспериментов."
    )
    
    scenario5.add_step(
        user_action="Включает аэрогриль",
        program_action="Система инициализирована",
        auto_action="Режим: ручной, все параметры сброс"
    )
    
    scenario5.add_step(
        user_action="Устанавливает температуру 190°C",
        program_action="Применение настройки температуры",
        auto_action="Целевая температура: 190°C"
    )
    
    scenario5.add_step(
        user_action="Устанавливает время 25 минут",
        program_action="Таймер установлен",
        auto_action="Время: 25 минут"
    )
    
    scenario5.add_step(
        user_action="Настраивает вентилятор на максимум (5/5)",
        program_action="Установка скорости конвекции",
        auto_action="Вентилятор: 5/5 (максимальная циркуляция)"
    )
    
    scenario5.add_step(
        user_action="Указывает вес продукта 800г",
        program_action="Сохранение веса для расчета времени",
        auto_action="Вес: 800г"
    )
    
    scenario5.add_step(
        user_action="Закладывает продукт, закрывает крышку",
        program_action="Финальная проверка всех параметров",
        auto_action="✓ Температура ✓ Время ✓ Вентилятор ✓ Вес ✓ Крышка"
    )
    
    scenario5.add_step(
        user_action="Нажимает СТАРТ",
        program_action="Запуск процесса с максимальными параметрами",
        auto_action="🔥 ИНТЕНСИВНЫЙ НАГРЕВ: 20°C → 190°C"
    )
    
    scenario5.add_step(
        user_action="Наблюдает за процессом",
        program_action="Поддержание температуры, отсчет времени",
        auto_action="️  25 мин → 0 мин"
    )
    
    scenario5.add_step(
        user_action="Слышит сигнал окончания",
        program_action="Автоматическая остановка",
        auto_action="🔔 ГОТОВКА ЗАВЕРШЕНА!"
    )
    
    scenario5.add_step(
        user_action="Открывает крышку, достает готовое блюдо",
        program_action="Сброс параметров, переход в режим ожидания",
        auto_action="Система готова к новому циклу"
    )
    
    scenarios.append(scenario5)
    
    return scenarios


# ─────────────────────────────────────────────
#  ГЛАВНОЕ МЕНЮ
# ─────────────────────────────────────────────

def show_main_menu(scenarios: List[Scenario]):
    """Показ главного меню со сценариями."""
    os.system('cls' if os.name == 'nt' else 'clear')
    
    print(f"\n{Colors.BOLD}{Colors.CYAN}╔{'═' * 58}╗{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.CYAN}║{Colors.RESET}  {Colors.BOLD}УМНЫЙ АЭРОГРИЛЬ - ВЫБОР СЦЕНАРИЯ{Colors.RESET}  {Colors.CYAN}║{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.CYAN}╚{'═' * 58}╝{Colors.RESET}\n")
    
    print(f"{Colors.GRAY}Выберите сценарий использования:{Colors.RESET}\n")
    
    for i, scenario in enumerate(scenarios, 1):
        print(f"{Colors.BOLD}[{i}]{Colors.RESET} {Colors.YELLOW}{scenario.name}{Colors.RESET}")
        print(f"    {Colors.GRAY}{scenario.description}{Colors.RESET}\n")
    
    print(f"{Colors.GRAY}{'─' * 60}{Colors.RESET}\n")
    print(f"{Colors.BOLD}[0]{Colors.RESET} Выход из программы\n")


def run_scenario(scenario: Scenario, device: AirFryer):
    """Запуск выбранного сценария."""
    success = scenario.run(device)
    
    if success:
        print(f"\n{Colors.GREEN}✅ Сценарий '{scenario.name}' успешно выполнен!{Colors.RESET}")
    else:
        print(f"\n{Colors.YELLOW}⚠️  Сценарий '{scenario.name}' отменен.{Colors.RESET}")
    
    input(f"\n{Colors.BOLD}[Enter] возврат в главное меню...{Colors.RESET}")


def main():
    """Главная функция."""
    device = AirFryer()
    scenarios = create_scenarios()
    
    print(f"{Colors.GREEN}Загрузка системы аэрогриля...{Colors.RESET}")
    time.sleep(1)
    
    while True:
        show_main_menu(scenarios)
        
        try:
            choice = input(f"{Colors.BOLD}Ваш выбор: {Colors.RESET}").strip()
            
            if choice == "0":
                print(f"\n{Colors.GREEN}👋 До свидания!{Colors.RESET}")
                break
            
            try:
                choice_num = int(choice)
                if 1 <= choice_num <= len(scenarios):
                    run_scenario(scenarios[choice_num - 1], device)
                else:
                    print(f"\n{Colors.RED}⚠️  Нет такого сценария!{Colors.RESET}")
                    time.sleep(1)
            except ValueError:
                print(f"\n{Colors.RED}⚠️  Введите число!{Colors.RESET}")
                time.sleep(1)
        
        except KeyboardInterrupt:
            print(f"\n\n{Colors.RED}🛑 Программа прервана.{Colors.RESET}")
            break
        except Exception as e:
            print(f"\n{Colors.RED}❌ Ошибка: {e}{Colors.RESET}")
            time.sleep(2)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"{Colors.RED}Критическая ошибка: {e}{Colors.RESET}")
        sys.exit(1)