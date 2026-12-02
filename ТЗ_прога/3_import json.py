import json
import os
import sys
import time
import threading
import re
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from enum import Enum
from dataclasses import dataclass
import platform


# ─────────────────────────────────────────────
#  ЦВЕТА И ФОРМАТИРОВАНИЕ ДЛЯ ТЕРМИНАЛА
# ─────────────────────────────────────────────

class Colors:
    """ANSI цвета для красивого вывода в консоли."""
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
    
    # Фоны
    BG_RED = "\033[41m"
    BG_GREEN = "\033[42m"
    BG_YELLOW = "\033[43m"
    BG_BLUE = "\033[44m"
    BG_GRAY = "\033[100m"
    
    # Курсор
    HIDE_CURSOR = "\033[?25l"
    SHOW_CURSOR = "\033[?25h"
    CLEAR_LINE = "\033[2K"
    MOVE_UP = "\033[1A"


# ─────────────────────────────────────────────
#  КОНСТАНТЫ И НАСТРОЙКИ
# ─────────────────────────────────────────────

HARDWARE_LIMITS = {
    "min_temp": 40,
    "max_temp": 230,
    "critical_temp": 250,
    "min_time": 1,
    "max_time": 180,
    "fan_levels": [1, 2, 3, 4, 5],
    "max_weight": 2000,
    "min_weight": 50,
    "heating_rate": 2.5,  # градусов в секунду
    "cooling_rate": 0.5   # градусов в секунду
}

PRESET_MODES = {
    "1": {"name": "Картофель фри", "temp": 180, "time": 15, "fan": 4},
    "2": {"name": "Курица гриль", "temp": 190, "time": 25, "fan": 5},
    "3": {"name": "Рыба", "temp": 170, "time": 12, "fan": 3},
    "4": {"name": "Овощи", "temp": 160, "time": 10, "fan": 3},
    "5": {"name": "Выпечка", "temp": 150, "time": 20, "fan": 2},
    "6": {"name": "Разморозка", "temp": 50, "time": 10, "fan": 1},
    "7": {"name": "Сушка фруктов", "temp": 60, "time": 120, "fan": 2},
    "8": {"name": "Нагрев", "temp": 120, "time": 5, "fan": 3},
}


# ─────────────────────────────────────────────
#  КЛАСС УСТРОЙСТВА С ПОТОКАМИ
# ─────────────────────────────────────────────

class AirFryerRealTime:
    """Аэрогриль с реальным временем и многопоточностью."""
    
    def __init__(self):
        # Физические параметры
        self.current_temp = 20.0  # комнатная температура
        self.target_temp = 0.0
        self.time_left = 0  # в минутах
        self.total_time = 0
        self.fan_level = 3
        self.product_weight = None
        
        # Состояния
        self.is_running = False
        self.is_paused = False
        self.lid_is_open = True
        self.is_connected = True
        
        # Режимы
        self.current_mode = None
        self.user_modes = {}
        
        # История
        self.history = []
        
        # Флаги управления потоками
        self._stop_thread = False
        self._update_event = threading.Event()
        
        # Блокировка для потокобезопасности
        self._lock = threading.Lock()
        
        # Загрузка настроек
        self.load_settings()
    
    def start_simulation_thread(self):
        """Запуск фонового потока симуляции."""
        self._stop_thread = False
        self.simulation_thread = threading.Thread(target=self._simulation_loop, daemon=True)
        self.simulation_thread.start()
    
    def stop_simulation_thread(self):
        """Остановка фонового потока."""
        self._stop_thread = True
        self._update_event.set()
        if hasattr(self, 'simulation_thread'):
            self.simulation_thread.join(timeout=2)
    
    def _simulation_loop(self):
        """Фоновый цикл обновления состояния устройства."""
        last_update = time.time()
        
        while not self._stop_thread:
            current_time = time.time()
            delta = current_time - last_update
            
            if delta >= 1.0:  # Обновление каждую секунду
                with self._lock:
                    self._update_physics(delta)
                last_update = current_time
            
            time.sleep(0.1)  # Не грузим процессор
    
    def _update_physics(self, delta_seconds):
        """Обновление физических параметров (нагрев/остывание, таймер)."""
        if self.is_running and not self.is_paused and not self.lid_is_open:
            # Нагрев
            if self.current_temp < self.target_temp:
                heating = HARDWARE_LIMITS["heating_rate"] * (self.fan_level / 3) * delta_seconds
                self.current_temp += heating
                if self.current_temp > self.target_temp:
                    self.current_temp = self.target_temp
            # Остывание если перегрелся
            elif self.current_temp > self.target_temp:
                self.current_temp -= HARDWARE_LIMITS["cooling_rate"] * delta_seconds
            
            # Отсчет времени (только когда достигнута температура)
            if abs(self.current_temp - self.target_temp) <= 2 and self.time_left > 0:
                self.time_left -= delta_seconds / 60  # переводим в минуты
                
                if self.time_left <= 0:
                    self.time_left = 0
                    self._cooking_finished()
    
    def _cooking_finished(self):
        """Завершение готовки."""
        self.is_running = False
        self.target_temp = 0
        self.log_to_history(completed=True)
        print(f"\n{Colors.BG_GREEN}{Colors.WHITE} 🔔 ГОТОВКА ЗАВЕРШЕНА! Приятного аппетита! {Colors.RESET}\n")
    
    # ────────────────────────────────────────
    #  УПРАВЛЕНИЕ (ПОТОКОБЕЗОПАСНОЕ)
    # ────────────────────────────────────────
    
    def set_temperature(self, temp: float) -> Tuple[bool, str]:
        """Установка температуры."""
        with self._lock:
            if self.is_running and not self.is_paused:
                return False, "⚠️  Нельзя менять температуру во время работы! Сначала ПАУЗА."
            
            if not (HARDWARE_LIMITS["min_temp"] <= temp <= HARDWARE_LIMITS["max_temp"]):
                return False, f"⚠️  Температура должна быть {HARDWARE_LIMITS['min_temp']}-{HARDWARE_LIMITS['max_temp']}°C"
            
            self.target_temp = temp
            return True, f"✅ Температура: {temp}°C"
    
    def set_time(self, minutes: int) -> Tuple[bool, str]:
        """Установка времени."""
        with self._lock:
            if self.is_running and not self.is_paused:
                return False, "⚠️  Нельзя менять время во время работы! Сначала ПАУЗА."
            
            if not (HARDWARE_LIMITS["min_time"] <= minutes <= HARDWARE_LIMITS["max_time"]):
                return False, f"️  Время должно быть {HARDWARE_LIMITS['min_time']}-{HARDWARE_LIMITS['max_time']} мин"
            
            self.time_left = minutes
            self.total_time = minutes
            return True, f"✅ Время: {minutes} мин"
    
    def set_fan(self, level: int) -> Tuple[bool, str]:
        """Установка вентилятора."""
        with self._lock:
            if self.is_running and not self.is_paused:
                return False, "⚠️  Нельзя менять вентилятор во время работы!"
            
            if level not in HARDWARE_LIMITS["fan_levels"]:
                return False, f"⚠️  Уровень: {min(HARDWARE_LIMITS['fan_levels'])}-{max(HARDWARE_LIMITS['fan_levels'])}"
            
            self.fan_level = level
            return True, f"✅ Вентилятор: {level}/5"
    
    def set_weight(self, weight: float) -> Tuple[bool, str]:
        """Установка веса."""
        with self._lock:
            if not (HARDWARE_LIMITS["min_weight"] <= weight <= HARDWARE_LIMITS["max_weight"]):
                return False, f"⚠️  Вес: {HARDWARE_LIMITS['min_weight']}-{HARDWARE_LIMITS['max_weight']} г"
            
            self.product_weight = weight
            return True, f"✅ Вес: {weight} г"
    
    def toggle_lid(self) -> Tuple[bool, str]:
        """Открыть/закрыть крышку (мгновенно!)."""
        with self._lock:
            self.lid_is_open = not self.lid_is_open
            
            if self.lid_is_open and self.is_running:
                self.is_paused = True
                return True, "🚨 КРЫШКА ОТКРЫТА! Нагрев остановлен!"
            elif not self.lid_is_open:
                return True, "✅ Крышка ЗАКРЫТА"
            else:
                return True, "✅ Крышка ОТКРЫТА"
    
    def start_cooking(self) -> Tuple[bool, str]:
        """Запуск."""
        with self._lock:
            if self.lid_is_open:
                return False, "⚠️  Закройте крышку!"
            if self.target_temp == 0:
                return False, "⚠️  Установите температуру!"
            if self.time_left <= 0:
                return False, "⚠️  Установите время!"
            if self.product_weight is None:
                return False, "⚠️  Укажите вес продукта!"
            if self.is_running:
                return False, "⚠️  Уже работает!"
            
            self.is_running = True
            self.is_paused = False
            return True, "🔥 ЗАПУЩЕНО!"
    
    def pause_cooking(self) -> Tuple[bool, str]:
        """Пауза."""
        with self._lock:
            if not self.is_running:
                return False, "⚠️  Не работает!"
            
            self.is_paused = not self.is_paused
            status = "ПАУЗА" if self.is_paused else "ПРОДОЛЖЕНО"
            return True, f"✅ {status}"
    
    def emergency_stop(self) -> Tuple[bool, str]:
        """Аварийная остановка."""
        with self._lock:
            self.is_running = False
            self.is_paused = False
            self.target_temp = 0
            self.time_left = 0
            return True, "🛑 ОСТАНОВЛЕНО"
    
    def select_preset(self, mode_id: str) -> Tuple[bool, str]:
        """Выбор пресета."""
        with self._lock:
            if mode_id not in PRESET_MODES:
                return False, "️  Режим не найден!"
            
            if self.is_running and not self.is_paused:
                return False, "⚠️  Нельзя во время работы!"
            
            mode = PRESET_MODES[mode_id]
            self.current_mode = mode["name"]
            self.target_temp = mode["temp"]
            self.time_left = mode["time"]
            self.total_time = mode["time"]
            self.fan_level = mode["fan"]
            
            return True, f"✅ Режим: {mode['name']}"
    
    def log_to_history(self, completed: bool):
        """Запись в историю."""
        self.history.append({
            "date": datetime.now().strftime("%d.%m.%Y %H:%M"),
            "mode": self.current_mode or "Ручной",
            "temp": self.target_temp,
            "time": self.total_time,
            "completed": completed
        })
    
    def get_status_dict(self) -> Dict:
        """Получить статус для отображения."""
        with self._lock:
            return {
                "current_temp": round(self.current_temp, 1),
                "target_temp": self.target_temp,
                "time_left": round(self.time_left, 1),
                "total_time": self.total_time,
                "fan_level": self.fan_level,
                "is_running": self.is_running,
                "is_paused": self.is_paused,
                "lid_is_open": self.lid_is_open,
                "current_mode": self.current_mode,
                "product_weight": self.product_weight
            }
    
    def load_settings(self):
        """Загрузка настроек."""
        if os.path.exists("airfryer_settings.json"):
            try:
                with open("airfryer_settings.json", 'r') as f:
                    settings = json.load(f)
                    self.fan_level = settings.get("fan_level", 3)
            except:
                pass
    
    def save_settings(self):
        """Сохранение настроек."""
        try:
            with open("airfryer_settings.json", 'w') as f:
                json.dump({"fan_level": self.fan_level}, f)
        except:
            pass


# ────────────────────────────────────────────
#  ВИЗУАЛИЗАЦИЯ И UI
# ─────────────────────────────────────────────

class AirFryerUI:
    """Визуальный интерфейс с реальным временем."""
    
    def __init__(self, device: AirFryerRealTime):
        self.device = device
        self.running = True
    
    def clear_screen(self):
        """Очистка экрана."""
        os.system('cls' if platform.system() == 'Windows' else 'clear')
    
    def print_progress_bar(self, value: float, max_value: float, width: int = 30, 
                           fill: str = "█", empty: str = "░", color: str = "") -> str:
        """Создание прогресс-бара."""
        if max_value == 0:
            percent = 0
        else:
            percent = (value / max_value) * 100
        
        filled = int(width * value / max_value) if max_value > 0 else 0
        bar = fill * filled + empty * (width - filled)
        
        if color:
            return f"{color}[{bar}] {percent:.0f}%{Colors.RESET}"
        return f"[{bar}] {percent:.0f}%"
    
    def get_temp_color(self, current: float, target: float) -> str:
        """Цвет для температуры."""
        if target == 0:
            return Colors.GRAY
        ratio = current / target
        if ratio < 0.5:
            return Colors.BLUE
        elif ratio < 0.8:
            return Colors.YELLOW
        else:
            return Colors.GREEN
    
    def get_status_icon(self, status: Dict) -> str:
        """Иконка статуса."""
        if status["lid_is_open"]:
            return f"{Colors.BG_YELLOW}{Colors.BLACK} КРЫШКА ОТКРЫТА {Colors.RESET}"
        elif not status["is_running"]:
            return f"{Colors.GRAY}○ ВЫКЛЮЧЕН{Colors.RESET}"
        elif status["is_paused"]:
            return f"{Colors.BG_YELLOW}{Colors.BLACK} ⏸ ПАУЗА {Colors.RESET}"
        elif status["current_temp"] < status["target_temp"] * 0.9:
            return f"{Colors.BG_BLUE}{Colors.WHITE} 🔥 НАГРЕВ {Colors.RESET}"
        else:
            return f"{Colors.BG_GREEN}{Colors.WHITE} ✓ ГОТОВКА {Colors.RESET}"
    
    def draw_main_screen(self):
        """Отрисовка главного экрана в реальном времени."""
        status = self.device.get_status_dict()
        
        self.clear_screen()
        print(f"{Colors.BOLD}{Colors.CYAN}╔{'═' * 58}╗{Colors.RESET}")
        print(f"{Colors.BOLD}{Colors.CYAN}║{Colors.RESET}  {Colors.BOLD}УМНЫЙ АЭРОГРИЛЬ - ПАНЕЛЬ УПРАВЛЕНИЯ{Colors.RESET}  {Colors.CYAN}║{Colors.RESET}")
        print(f"{Colors.BOLD}{Colors.CYAN}╚{'═' * 58}╝{Colors.RESET}")
        print()
        
        # Статус
        status_icon = self.get_status_icon(status)
        print(f"  {status_icon}")
        print()
        
        # Температура с прогресс-баром
        temp_color = self.get_temp_color(status["current_temp"], status["target_temp"])
        temp_bar = self.print_progress_bar(
            status["current_temp"], 
            status["target_temp"] if status["target_temp"] > 0 else 1,
            width=30,
            color=temp_color
        )
        print(f"  {Colors.BOLD}Температура:{Colors.RESET}")
        print(f"  {temp_bar}  {status['current_temp']:.1f}°C / {status['target_temp']:.0f}°C")
        print()
        
        # Время с прогресс-баром
        time_elapsed = status["total_time"] - status["time_left"]
        time_bar = self.print_progress_bar(
            time_elapsed if status["total_time"] > 0 else 0,
            status["total_time"] if status["total_time"] > 0 else 1,
            width=30,
            color=Colors.MAGENTA
        )
        print(f"  {Colors.BOLD}Время:{Colors.RESET}")
        print(f"  {time_bar}  {status['time_left']:.1f} мин / {status['total_time']} мин")
        print()
        
        # Другие параметры
        fan_icons = ["○", "○", "●", "●", "●"]
        fan_display = "".join(fan_icons[:status["fan_level"]]) + "○" * (5 - status["fan_level"])
        print(f"  {Colors.BOLD}Вентилятор:{Colors.RESET} {Colors.CYAN}{fan_display}{Colors.RESET} {status['fan_level']}/5")
        
        weight = status["product_weight"]
        print(f"  {Colors.BOLD}Вес продукта:{Colors.RESET} {Colors.GREEN}{weight if weight else 'не указан'} г{Colors.RESET}")
        
        mode = status["current_mode"] or "Ручной режим"
        print(f"  {Colors.BOLD}Режим:{Colors.RESET} {Colors.YELLOW}{mode}{Colors.RESET}")
        print()
        
        # Разделитель
        print(f"  {Colors.GRAY}{'─' * 56}{Colors.RESET}")
        print()
        
        # Меню
        print(f"  {Colors.BOLD}[1]{Colors.RESET} Температура    {Colors.BOLD}[2]{Colors.RESET} Время          {Colors.BOLD}[3]{Colors.RESET} Вентилятор")
        print(f"  {Colors.BOLD}[4]{Colors.RESET} Вес продукта   {Colors.BOLD}[5]{Colors.RESET} Режимы         {Colors.BOLD}[6]{Colors.RESET} Крышка")
        print(f"  {Colors.BOLD}[7]{Colors.RESET} СТАРТ          {Colors.BOLD}[8]{Colors.RESET} Пауза          {Colors.BOLD}[9]{Colors.RESET} СТОП")
        print(f"  {Colors.BOLD}[0]{Colors.RESET} Выход")
        print()
        print(f"  {Colors.GRAY}Подсказка: Вводите команды во время работы!{Colors.RESET}")
    
    def draw_lid_control(self):
        """Экран управления крышкой."""
        status = self.device.get_status_dict()
        lid_status = "ОТКРЫТА" if status["lid_is_open"] else "ЗАКРЫТА"
        lid_icon = "🔓" if status["lid_is_open"] else "🔒"
        
        self.clear_screen()
        print(f"{Colors.BOLD}{'═' * 58}╗{Colors.RESET}")
        print(f"{Colors.BOLD}║{Colors.RESET}  {Colors.BOLD}УПРАВЛЕНИЕ КРЫШКОЙ{Colors.RESET}  {Colors.BOLD}║{Colors.RESET}")
        print(f"{Colors.BOLD}╚{'═' * 58}╝{Colors.RESET}")
        print()
        print(f"  Текущее состояние: {Colors.BOLD}{lid_icon} {lid_status}{Colors.RESET}")
        print()
        print(f"  {Colors.YELLOW}⚠️  При открытии крышки во время работы{Colors.RESET}")
        print(f"  {Colors.YELLOW}   нагрев автоматически остановится!{Colors.RESET}")
        print()
        print(f"  {Colors.GRAY}{'─' * 56}{Colors.RESET}")
        print()
        print(f"  {Colors.BOLD}[1]{Colors.RESET} Открыть/Закрыть")
        print(f"  {Colors.BOLD}[0]{Colors.RESET} Назад")
    
    def draw_modes(self):
        """Экран выбора режимов."""
        self.clear_screen()
        print(f"{Colors.BOLD}╔{'═' * 58}╗{Colors.RESET}")
        print(f"{Colors.BOLD}║{Colors.RESET}  {Colors.BOLD}РЕЖИМЫ ГОТОВКИ{Colors.RESET}  {Colors.BOLD}║{Colors.RESET}")
        print(f"{Colors.BOLD}╚{'═' * 58}╝{Colors.RESET}")
        print()
        
        for key, mode in PRESET_MODES.items():
            selected = "▶" if self.device.current_mode == mode["name"] else " "
            print(f"  {Colors.BOLD}[{key}]{Colors.RESET} {selected} {mode['name']:<20} {mode['temp']}°C  {mode['time']} мин")
        
        print()
        print(f"  {Colors.GRAY}{'─' * 56}{Colors.RESET}")
        print()
        print(f"  {Colors.BOLD}[0]{Colors.RESET} Отмена")
    
    def input_with_timeout(self, prompt: str, timeout: float = None) -> Optional[str]:
        """Ввод с возможностью прерывания."""
        try:
            if timeout:
                # Для простоты - обычный input, в реальной версии можно с threading
                return input(prompt).strip()
            else:
                return input(prompt).strip()
        except:
            return None
    
    def handle_temperature(self):
        """Установка температуры."""
        while True:
            try:
                temp = input(f"\n{Colors.CYAN}Температура (40-230°C) или 0 для отмены: {Colors.RESET}")
                
                if temp == "0":
                    return
                
                temp_val = float(temp.replace(',', '.'))
                ok, msg = self.device.set_temperature(temp_val)
                
                if ok:
                    print(f"{Colors.GREEN}  {msg}{Colors.RESET}")
                    return
                else:
                    print(f"{Colors.RED}  {msg}{Colors.RESET}")
            except ValueError:
                print(f"{Colors.RED}  ️  Введите число!{Colors.RESET}")
            except KeyboardInterrupt:
                return
    
    def handle_time(self):
        """Установка времени."""
        while True:
            try:
                mins = input(f"\n{Colors.MAGENTA}Время в минутах (1-180) или 0 для отмены: {Colors.RESET}")
                
                if mins == "0":
                    return
                
                mins_val = int(mins)
                ok, msg = self.device.set_time(mins_val)
                
                if ok:
                    print(f"{Colors.GREEN}  {msg}{Colors.RESET}")
                    return
                else:
                    print(f"{Colors.RED}  {msg}{Colors.RESET}")
            except ValueError:
                print(f"{Colors.RED}  ️  Введите целое число!{Colors.RESET}")
            except KeyboardInterrupt:
                return
    
    def handle_fan(self):
        """Установка вентилятора."""
        while True:
            try:
                level = input(f"\n{Colors.CYAN}Уровень вентилятора (1-5) или 0 для отмены: {Colors.RESET}")
                
                if level == "0":
                    return
                
                level_val = int(level)
                ok, msg = self.device.set_fan(level_val)
                
                if ok:
                    print(f"{Colors.GREEN}  {msg}{Colors.RESET}")
                    return
                else:
                    print(f"{Colors.RED}  {msg}{Colors.RESET}")
            except ValueError:
                print(f"{Colors.RED}  ⚠️  Введите число 1-5!{Colors.RESET}")
            except KeyboardInterrupt:
                return
    
    def handle_weight(self):
        """Установка веса."""
        while True:
            try:
                weight = input(f"\n{Colors.GREEN}Вес продукта в граммах (50-2000) или 0 для отмены: {Colors.RESET}")
                
                if weight == "0":
                    return
                
                weight_val = float(weight.replace(',', '.'))
                ok, msg = self.device.set_weight(weight_val)
                
                if ok:
                    print(f"{Colors.GREEN}  {msg}{Colors.RESET}")
                    return
                else:
                    print(f"{Colors.RED}  {msg}{Colors.RESET}")
            except ValueError:
                print(f"{Colors.RED}  ⚠️  Введите число!{Colors.RESET}")
            except KeyboardInterrupt:
                return
    
    def handle_lid(self):
        """Управление крышкой."""
        while True:
            self.draw_lid_control()
            try:
                choice = input(f"\n{Colors.BOLD}Выбор: {Colors.RESET}").strip()
                
                if choice == "0":
                    return
                elif choice == "1":
                    ok, msg = self.device.toggle_lid()
                    print(f"\n  {Colors.GREEN if ok else Colors.RED}{msg}{Colors.RESET}")
                    time.sleep(1)
            except KeyboardInterrupt:
                return
    
    def handle_modes(self):
        """Выбор режима."""
        while True:
            self.draw_modes()
            try:
                choice = input(f"\n{Colors.BOLD}Выберите режим: {Colors.RESET}").strip()
                
                if choice == "0":
                    return
                
                ok, msg = self.device.select_preset(choice)
                if ok:
                    print(f"\n{Colors.GREEN}  {msg}{Colors.RESET}")
                    time.sleep(1)
                    return
                else:
                    print(f"\n{Colors.RED}  {msg}{Colors.RESET}")
                    time.sleep(1)
            except KeyboardInterrupt:
                return
    
    def run(self):
        """Главный цикл интерфейса."""
        print(f"{Colors.GREEN}Запуск аэрогриля...{Colors.RESET}")
        self.device.start_simulation_thread()
        time.sleep(1)
        
        try:
            while self.running:
                self.draw_main_screen()
                
                try:
                    choice = input(f"\n{Colors.BOLD}└─ Команда: {Colors.RESET}").strip().lower()
                    
                    if choice == "0":
                        if self.device.is_running:
                            confirm = input(f"{Colors.YELLOW}  Устройство работает! Выключить? (да/нет): {Colors.RESET}").lower()
                            if confirm not in ["да", "д", "yes", "y"]:
                                continue
                        self.running = False
                    
                    elif choice == "1":
                        self.handle_temperature()
                    elif choice == "2":
                        self.handle_time()
                    elif choice == "3":
                        self.handle_fan()
                    elif choice == "4":
                        self.handle_weight()
                    elif choice == "5":
                        self.handle_modes()
                    elif choice == "6":
                        self.handle_lid()
                    elif choice == "7":
                        ok, msg = self.device.start_cooking()
                        print(f"\n  {Colors.GREEN if ok else Colors.RED}{msg}{Colors.RESET}")
                        time.sleep(1)
                    elif choice == "8":
                        ok, msg = self.device.pause_cooking()
                        print(f"\n  {Colors.GREEN if ok else Colors.RED}{msg}{Colors.RESET}")
                        time.sleep(1)
                    elif choice == "9":
                        ok, msg = self.device.emergency_stop()
                        print(f"\n  {Colors.GREEN if ok else Colors.RED}{msg}{Colors.RESET}")
                        time.sleep(1)
                    else:
                        if choice:  # не пустая строка
                            print(f"{Colors.RED}  ⚠️  Неверная команда!{Colors.RESET}")
                            time.sleep(0.5)
                
                except KeyboardInterrupt:
                    print(f"\n{Colors.YELLOW}  Прервано. Используйте [9] для остановки.{Colors.RESET}")
                    time.sleep(1)
                except Exception as e:
                    print(f"{Colors.RED}  Ошибка: {e}{Colors.RESET}")
                    time.sleep(1)
        
        finally:
            print(f"\n{Colors.GREEN}Остановка устройства...{Colors.RESET}")
            self.device.emergency_stop()
            self.device.stop_simulation_thread()
            self.device.save_settings()
            print(f"{Colors.GREEN}✓ До свидания!{Colors.RESET}")
            print(Colors.SHOW_CURSOR)


# ─────────────────────────────────────────────
#  ЗАПУСК
# ─────────────────────────────────────────────

def main():
    """Точка входа."""
    print(Colors.HIDE_CURSOR)  # Скрываем курсор
    
    try:
        device = AirFryerRealTime()
        ui = AirFryerUI(device)
        ui.run()
    except KeyboardInterrupt:
        print(f"\n\n{Colors.RED}Аварийное завершение!{Colors.RESET}")
    except Exception as e:
        print(f"\n{Colors.RED}Критическая ошибка: {e}{Colors.RESET}")
    finally:
        print(Colors.SHOW_CURSOR)  # Показываем курсор
        sys.exit(0)


if __name__ == "__main__":
    main()