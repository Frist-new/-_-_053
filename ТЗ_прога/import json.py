import json
import os
import sys
import time
import re
import threading
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from enum import Enum
from dataclasses import dataclass, asdict, field


# ─────────────────────────────────────────────
#  КОНФИГУРАЦИЯ И КОНСТАНТЫ
# ─────────────────────────────────────────────

class Units(Enum):
    """Единицы измерения."""
    CELSIUS = "°C"
    FAHRENHEIT = "°F"
    GRAMS = "г"
    OUNCES = "oz"


class Language(Enum):
    """Языки интерфейса."""
    RUSSIAN = "ru"
    ENGLISH = "en"


# Аппаратные ограничения устройства
HARDWARE_LIMITS = {
    "min_temp": 40,
    "max_temp": 230,
    "critical_temp": 250,
    "min_time": 1,
    "max_time": 180,
    "fan_levels": [1, 2, 3, 4, 5],
    "max_weight": 2000,
    "min_weight": 50
}

# Файлы для сохранения данных
SETTINGS_FILE = "airfryer_settings.json"
RECIPES_FILE = "user_recipes.json"
HISTORY_FILE = "cooking_history.json"
LOG_FILE = "airfryer_log.txt"


# ─────────────────────────────────────────────
#  СИСТЕМА БЕЗОПАСНОСТИ
# ─────────────────────────────────────────────

class SafetySystem:
    """Система безопасности аэрогриля."""
    
    def __init__(self):
        self.overheat_detected = False
        self.lid_open = False
        self.dry_run_detected = False
        self.sensor_fault = False
        self.emergency_stop = False
        self.safety_log: List[str] = []
    
    def check_temperature(self, current_temp: float, target_temp: float) -> Tuple[bool, str]:
        """Проверка температуры на перегрев."""
        if current_temp >= HARDWARE_LIMITS["critical_temp"]:
            self.overheat_detected = True
            self.emergency_stop = True
            msg = f"🚨 КРИТИЧЕСКИЙ ПЕРЕГРЕВ! {current_temp}°C > {HARDWARE_LIMITS['critical_temp']}°C. АВАРИЙНОЕ ОТКЛЮЧЕНИЕ!"
            self.safety_log.append(f"{datetime.now().isoformat()} - {msg}")
            return False, msg
        
        if current_temp > target_temp + 10:
            msg = f"⚠️  Превышение на {current_temp - target_temp:.1f}°C. Снижение нагрева."
            self.safety_log.append(f"{datetime.now().isoformat()} - {msg}")
            return True, msg
        
        return True, "OK"
    
    def check_lid(self, lid_open: bool, is_heating: bool) -> Tuple[bool, str]:
        """Проверка состояния крышки."""
        if lid_open and is_heating:
            self.lid_open = True
            msg = "🚨 КРЫШКА ОТКРЫТА! Нагрев остановлен!"
            self.safety_log.append(f"{datetime.now().isoformat()} - {msg}")
            return False, msg
        return True, "OK"
    
    def check_dry_run(self, weight: Optional[float], is_heating: bool) -> Tuple[bool, str]:
        """Защита от сухого хода."""
        if is_heating and (weight is None or weight < HARDWARE_LIMITS["min_weight"]):
            self.dry_run_detected = True
            msg = "🚨 СУХОЙ ХОД! Продукт не обнаружен. Нагрев остановлен!"
            self.safety_log.append(f"{datetime.now().isoformat()} - {msg}")
            return False, msg
        return True, "OK"
    
    def get_safety_status(self) -> str:
        """Получить статус системы безопасности."""
        issues = []
        if self.overheat_detected:
            issues.append("ПЕРЕГРЕВ")
        if self.lid_open:
            issues.append("КРЫШКА ОТКРЫТА")
        if self.dry_run_detected:
            issues.append("СУХОЙ ХОД")
        if self.sensor_fault:
            issues.append("СБОЙ ДАТЧИКОВ")
        if self.emergency_stop:
            issues.append("АВАРИЙНЫЙ СТОП")
        
        if issues:
            return "⚠️  " + ", ".join(issues)
        return "✅  Все системы в норме"
    
    def reset_safety(self):
        """Сброс флагов безопасности."""
        self.overheat_detected = False
        self.lid_open = False
        self.dry_run_detected = False
        self.sensor_fault = False
        self.emergency_stop = False


# ─────────────────────────────────────────────
#  КЛАССЫ ДАННЫХ
# ─────────────────────────────────────────────

@dataclass
class CookingMode:
    """Режим готовки."""
    name: str
    temp: float
    time: int
    fan_level: int
    description: str = ""


@dataclass
class CookingSession:
    """Запись в истории готовки."""
    date: str
    mode: str
    temp: float
    time: int
    weight: Optional[float]
    completed: bool
    end_time: Optional[str] = None


# ─────────────────────────────────────────────
#  КЛАСС УСТРОЙСТВА
# ─────────────────────────────────────────────

class AirFryerDevice:
    """Основной класс умного аэрогриля."""
    
    def __init__(self):
        # Текущее состояние устройства
        self.current_temp: float = 20.0
        self.target_temp: float = 0.0
        self.time_left: int = 0
        self.total_time: int = 0
        self.fan_level: int = 3
        self.is_running: bool = False
        self.is_paused: bool = False
        self.lid_is_open: bool = True
        self.product_weight: Optional[float] = None
        self.current_mode: Optional[CookingMode] = None
        self.connection_status: bool = True
        self.start_time: Optional[datetime] = None
        self.scheduled_start: Optional[datetime] = None
        
        # Настройки пользователя
        self.language: Language = Language.RUSSIAN
        self.temperature_unit: Units = Units.CELSIUS
        self.weight_unit: Units = Units.GRAMS
        
        # Предустановленные режимы (8 режимов из ТЗ)
        self.preset_modes: Dict[str, CookingMode] = {
            "1": CookingMode("Картофель фри", 180, 15, 4, "Хрустящая корочка"),
            "2": CookingMode("Курица гриль", 190, 25, 5, "Сочное мясо"),
            "3": CookingMode("Рыба", 170, 12, 3, "Нежное филе"),
            "4": CookingMode("Овощи", 160, 10, 3, "Аль денте"),
            "5": CookingMode("Выпечка", 150, 20, 2, "Равномерный прогрев"),
            "6": CookingMode("Разморозка", 50, 10, 1, "Медленное размораживание"),
            "7": CookingMode("Сушка фруктов", 60, 120, 2, "Дегидратация"),
            "8": CookingMode("Нагрев", 120, 5, 3, "Быстрый разогрев"),
        }
        
        # Пользовательские режимы
        self.user_modes: Dict[str, CookingMode] = {}
        
        # Система безопасности
        self.safety = SafetySystem()
        
        # История готовки
        self.cooking_history: List[CookingSession] = []
        
        # Загрузка сохраненных данных
        self.load_settings()
        self.load_user_recipes()
        self.load_history()
    
    def convert_temperature(self, temp: float, to_unit: Units) -> float:
        """Конвертация температуры."""
        if self.temperature_unit == Units.CELSIUS and to_unit == Units.FAHRENHEIT:
            return temp * 9/5 + 32
        elif self.temperature_unit == Units.FAHRENHEIT and to_unit == Units.CELSIUS:
            return (temp - 32) * 5/9
        return temp
    
    def convert_weight(self, weight: float, to_unit: Units) -> float:
        """Конвертация веса."""
        if self.weight_unit == Units.GRAMS and to_unit == Units.OUNCES:
            return weight / 28.3495
        elif self.weight_unit == Units.OUNCES and to_unit == Units.GRAMS:
            return weight * 28.3495
        return weight
    
    def get_display_temp(self, temp: float) -> float:
        """Получить температуру в выбранных единицах."""
        return self.convert_temperature(temp, self.temperature_unit)
    
    def get_display_weight(self, weight: float) -> float:
        """Получить вес в выбранных единицах."""
        return self.convert_weight(weight, self.weight_unit)
    
    def set_target_temp(self, temp: float) -> Tuple[bool, str]:
        """Установка целевой температуры."""
        if self.is_running and not self.is_paused:
            return False, "⚠️  Нельзя менять температуру во время работы! Поставьте на паузу."
        
        temp_celsius = self.convert_temperature(temp, Units.CELSIUS)
        
        if not (HARDWARE_LIMITS["min_temp"] <= temp_celsius <= HARDWARE_LIMITS["max_temp"]):
            return False, f"⚠️  Температура должна быть от {HARDWARE_LIMITS['min_temp']} до {HARDWARE_LIMITS['max_temp']}°C"
        
        self.target_temp = temp_celsius
        return True, f"✅  Температура установлена: {self.get_display_temp(temp_celsius):.0f}{self.temperature_unit.value}"
    
    def set_time(self, minutes: int) -> Tuple[bool, str]:
        """Установка времени готовки."""
        if self.is_running and not self.is_paused:
            return False, "⚠️  Нельзя менять время во время работы! Поставьте на паузу."
        
        if not (HARDWARE_LIMITS["min_time"] <= minutes <= HARDWARE_LIMITS["max_time"]):
            return False, f"⚠️  Время должно быть от {HARDWARE_LIMITS['min_time']} до {HARDWARE_LIMITS['max_time']} минут"
        
        self.time_left = minutes
        self.total_time = minutes
        return True, f"✅  Время установлено: {minutes} мин"
    
    def set_fan_level(self, level: int) -> Tuple[bool, str]:
        """Установка уровня конвекции."""
        if self.is_running and not self.is_paused:
            return False, "⚠️  Нельзя менять скорость вентилятора во время работы!"
        
        if level not in HARDWARE_LIMITS["fan_levels"]:
            return False, f"⚠️  Уровень вентилятора должен быть от {min(HARDWARE_LIMITS['fan_levels'])} до {max(HARDWARE_LIMITS['fan_levels'])}"
        
        self.fan_level = level
        return True, f"✅  Скорость вентилятора: {level}/5"
    
    def set_product_weight(self, weight: float) -> Tuple[bool, str]:
        """Установка веса продукта."""
        weight_grams = self.convert_weight(weight, Units.GRAMS)
        
        if not (HARDWARE_LIMITS["min_weight"] <= weight_grams <= HARDWARE_LIMITS["max_weight"]):
            return False, f"⚠️  Вес должен быть от {self.get_display_weight(HARDWARE_LIMITS['min_weight']):.0f} до {self.get_display_weight(HARDWARE_LIMITS['max_weight']):.0f} {self.weight_unit.value}"
        
        self.product_weight = weight_grams
        return True, f"✅  Вес продукта: {self.get_display_weight(weight_grams):.0f} {self.weight_unit.value}"
    
    def select_preset(self, mode_id: str) -> Tuple[bool, str]:
        """Выбор предустановленного режима."""
        if mode_id not in self.preset_modes:
            return False, "⚠️  Режим не найден!"
        
        if self.is_running and not self.is_paused:
            return False, "⚠️  Нельзя менять режим во время работы!"
        
        mode = self.preset_modes[mode_id]
        self.current_mode = mode
        self.target_temp = mode.temp
        self.time_left = mode.time
        self.total_time = mode.time
        self.fan_level = mode.fan_level
        
        return True, f"✅  Режим '{mode.name}' активирован"
    
    def create_user_mode(self, name: str, temp: float, time: int, fan: int, description: str = "") -> Tuple[bool, str]:
        """Создание пользовательского режима."""
        if len(self.user_modes) >= 10:
            return False, "⚠️  Максимум 10 пользовательских режимов!"
        
        if not name or len(name) > 50:
            return False, "⚠️  Название должно быть от 1 до 50 символов!"
        
        temp_celsius = self.convert_temperature(temp, Units.CELSIUS)
        if not (HARDWARE_LIMITS["min_temp"] <= temp_celsius <= HARDWARE_LIMITS["max_temp"]):
            return False, "⚠️  Температура вне диапазона!"
        
        if not (HARDWARE_LIMITS["min_time"] <= time <= HARDWARE_LIMITS["max_time"]):
            return False, "⚠️  Время вне диапазона!"
        
        if fan not in HARDWARE_LIMITS["fan_levels"]:
            return False, "⚠️  Уровень вентилятора вне диапазона!"
        
        mode_id = str(len(self.user_modes) + 10)
        self.user_modes[mode_id] = CookingMode(name, temp_celsius, time, fan, description)
        self.save_user_recipes()
        
        return True, f"✅  Режим '{name}' сохранен"
    
    def toggle_lid(self) -> Tuple[bool, str]:
        """Открыть/закрыть крышку."""
        self.lid_is_open = not self.lid_is_open
        
        if self.lid_is_open and self.is_running:
            self.is_paused = True
            return True, "🚨 Крышка открыта! Нагрев остановлен!"
        elif not self.lid_is_open:
            return True, "✅  Крышка закрыта"
        else:
            return True, "✅  Крышка открыта"
    
    def start(self) -> Tuple[bool, str]:
        """Запуск устройства."""
        if self.lid_is_open:
            return False, "⚠️  Закройте крышку перед запуском!"
        
        if self.target_temp == 0:
            return False, "⚠️  Не установлена температура!"
        
        if self.time_left <= 0:
            return False, "️  Не установлено время!"
        
        if self.product_weight is None:
            return False, "️  Не указан вес продукта (защита от сухого хода)!"
        
        if self.is_running:
            return False, "⚠️  Устройство уже работает!"
        
        ok, msg = self.safety.check_temperature(self.current_temp, self.target_temp)
        if not ok:
            return False, msg
        
        self.is_running = True
        self.is_paused = False
        self.start_time = datetime.now()
        return True, "🔥  Аэрогриль запущен!"
    
    def pause(self) -> Tuple[bool, str]:
        """Пауза."""
        if not self.is_running:
            return False, "️  Устройство не работает!"
        
        self.is_paused = not self.is_paused
        status = "на ПАУЗЕ" if self.is_paused else "возобновил работу"
        return True, f"✅  Устройство {status}"
    
    def emergency_stop(self) -> Tuple[bool, str]:
        """Аварийная остановка."""
        self.is_running = False
        self.is_paused = False
        self.target_temp = 0
        self.time_left = 0
        self.start_time = None
        self.scheduled_start = None
        self.safety.reset_safety()
        return True, "🛑  Аварийная остановка выполнена"
    
    def simulate_physics_tick(self) -> Tuple[bool, str]:
        """Симуляция одного тика физики устройства."""
        if not self.is_running or self.is_paused or self.lid_is_open:
            return True, "OK"
        
        heating_rate = 2 + (self.fan_level * 0.5)
        if self.current_temp < self.target_temp:
            self.current_temp += heating_rate
            if self.current_temp > self.target_temp:
                self.current_temp = self.target_temp
        elif self.current_temp > self.target_temp:
            self.current_temp -= 1
        
        ok, msg = self.safety.check_temperature(self.current_temp, self.target_temp)
        if not ok:
            self.is_running = False
            return False, msg
        
        ok, msg = self.safety.check_dry_run(self.product_weight, self.is_running)
        if not ok:
            self.is_running = False
            return False, msg
        
        if self.current_temp >= self.target_temp - 2:
            self.time_left -= 1
            if self.time_left <= 0:
                self.time_left = 0
                self.is_running = False
                self.current_temp = 20
                self.log_cooking_session(completed=True)
                return True, "🔔  ГОТОВКА ЗАВЕРШЕНА!"
        
        return True, "OK"
    
    def log_cooking_session(self, completed: bool):
        """Запись в историю готовки."""
        session = CookingSession(
            date=self.start_time.isoformat() if self.start_time else datetime.now().isoformat(),
            mode=self.current_mode.name if self.current_mode else "Ручной",
            temp=self.target_temp,
            time=self.total_time,
            weight=self.product_weight,
            completed=completed,
            end_time=datetime.now().isoformat()
        )
        self.cooking_history.append(session)
        if len(self.cooking_history) > 100:
            self.cooking_history = self.cooking_history[-100:]
        self.save_history()
    
    def get_status(self) -> str:
        """Получить полный статус устройства."""
        unit = self.temperature_unit.value
        weight_unit = self.weight_unit.value
        
        status = "ВЫКЛЮЧЕН"
        if self.is_running:
            if self.current_temp < self.target_temp:
                status = "НАГРЕВ"
            else:
                status = "ГОТОВКА"
        if self.is_paused:
            status = "ПАУЗА"
        if self.lid_is_open:
            status = "КРЫШКА ОТКРЫТА"
        
        weight_str = f"{self.get_display_weight(self.product_weight):.0f} {weight_unit}" if self.product_weight else "не указан"
        mode_str = self.current_mode.name if self.current_mode else "Ручной"
        connection = "📡" if self.connection_status else "📡❌"
        
        elapsed = ""
        if self.start_time and self.is_running:
            elapsed_time = datetime.now() - self.start_time
            elapsed = f"\n  Прошло: {int(elapsed_time.total_seconds() // 60)} мин"
        
        return (f"[{status}] {connection}\n"
                f"  Температура: {self.get_display_temp(self.current_temp):.0f}/{self.get_display_temp(self.target_temp):.0f}{unit}\n"
                f"  Таймер: {self.time_left}/{self.total_time} мин{elapsed}\n"
                f"  Вентилятор: {self.fan_level}/5\n"
                f"  Режим: {mode_str}\n"
                f"  Вес продукта: {weight_str}\n"
                f"  Безопасность: {self.safety.get_safety_status()}")
    
    def save_settings(self):
        """Сохранение настроек."""
        settings = {
            "language": self.language.value,
            "temperature_unit": self.temperature_unit.value,
            "weight_unit": self.weight_unit.value,
            "fan_level": self.fan_level
        }
        try:
            with open(SETTINGS_FILE, 'w', encoding='utf-8') as f:
                json.dump(settings, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"⚠️  Ошибка сохранения настроек: {e}")
    
    def load_settings(self):
        """Загрузка настроек."""
        if not os.path.exists(SETTINGS_FILE):
            return
        
        try:
            with open(SETTINGS_FILE, 'r', encoding='utf-8') as f:
                settings = json.load(f)
            
            self.language = Language(settings.get("language", "ru"))
            self.temperature_unit = Units(settings.get("temperature_unit", "°C"))
            self.weight_unit = Units(settings.get("weight_unit", "г"))
            self.fan_level = settings.get("fan_level", 3)
        except Exception as e:
            print(f"⚠️  Ошибка загрузки настроек: {e}")
    
    def save_user_recipes(self):
        """Сохранение пользовательских рецептов."""
        recipes = {k: asdict(v) for k, v in self.user_modes.items()}
        try:
            with open(RECIPES_FILE, 'w', encoding='utf-8') as f:
                json.dump(recipes, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"⚠️  Ошибка сохранения рецептов: {e}")
    
    def load_user_recipes(self):
        """Загрузка пользовательских рецептов."""
        if not os.path.exists(RECIPES_FILE):
            return
        
        try:
            with open(RECIPES_FILE, 'r', encoding='utf-8') as f:
                recipes = json.load(f)
            
            for k, v in recipes.items():
                self.user_modes[k] = CookingMode(**v)
        except Exception as e:
            print(f"⚠️  Ошибка загрузки рецептов: {e}")
    
    def save_history(self):
        """Сохранение истории готовки."""
        history = [asdict(h) for h in self.cooking_history]
        try:
            with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
                json.dump(history, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"️  Ошибка сохранения истории: {e}")
    
    def load_history(self):
        """Загрузка истории готовки."""
        if not os.path.exists(HISTORY_FILE):
            return
        
        try:
            with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
                history = json.load(f)
            
            self.cooking_history = [CookingSession(**h) for h in history]
        except Exception as e:
            print(f"⚠️  Ошибка загрузки истории: {e}")


# ─────────────────────────────────────────────
#  БЕЗОПАСНЫЙ ВВОД С ОТМЕНОЙ
# ─────────────────────────────────────────────

def safe_input(prompt: str, input_type: str = "str", 
               min_val: Optional[float] = None, 
               max_val: Optional[float] = None,
               max_length: int = 100,
               allow_cancel: bool = True) -> Optional[str]:
    """
    Абсолютно защищенная функция ввода с возможностью отмены.
    """
    cancel_hints = " (Esc/Отмена для отмены)" if allow_cancel else ""
    
    while True:
        try:
            raw = input(f"{prompt}{cancel_hints}: ").strip()
            
            # Обработка отмены
            if raw.lower() in ['esc', 'отмена', 'cancel', 'q', 'exit', '0']:
                if allow_cancel:
                    return None
                else:
                    print("⚠️  Отмена не допускается в этом поле.")
                    continue
            
            # Защита от пустого ввода
            if not raw:
                print("⚠️  Пустой ввод не принимается.")
                continue
            
            # Защита от переполнения буфера
            if len(raw) > max_length:
                print(f"⚠️  Слишком длинный ввод (максимум {max_length} символов).")
                continue
            
            # Защита от управляющих символов и инъекций
            if not re.match(r'^[a-zA-Z0-9а-яА-ЯёЁ .,\-\/]+$', raw):
                print("⚠️  Обнаружены недопустимые символы.")
                continue
            
            # Обработка типов
            if input_type == "int":
                try:
                    val = int(raw)
                    if min_val is not None and val < min_val:
                        print(f"⚠️  Значение ниже минимума ({min_val}).")
                        continue
                    if max_val is not None and val > max_val:
                        print(f"⚠️  Значение выше максимума ({max_val}).")
                        continue
                    return val
                except ValueError:
                    print("⚠️  Требуются только целые числа.")
                    continue
            
            elif input_type == "float":
                try:
                    val = float(raw.replace(',', '.'))
                    if min_val is not None and val < min_val:
                        print(f"⚠️  Значение ниже минимума ({min_val}).")
                        continue
                    if max_val is not None and val > max_val:
                        print(f"️  Значение выше максимума ({max_val}).")
                        continue
                    return val
                except ValueError:
                    print("⚠️  Требуются числа.")
                    continue
            
            elif input_type == "str":
                return raw
        
        except KeyboardInterrupt:
            print("\n\n[!] АВАРИЙНОЕ ПРЕРЫВАНИЕ (Ctrl+C)")
            return None
        except EOFError:
            print("\n\n[!] Поток ввода закрыт.")
            return None
        except Exception as e:
            print(f"⚠️  Критическая ошибка ввода: {e}. Повторите.")
            continue


def confirm_action(prompt: str) -> bool:
    """Запрос подтверждения действия с возможностью отмены."""
    while True:
        try:
            choice = input(f"{prompt} (да/нет): ").strip().lower()
            
            if choice in ['да', 'д', 'yes', 'y', '1']:
                return True
            elif choice in ['нет', 'н', 'no', 'n', '0', 'esc', 'отмена', 'cancel']:
                return False
            else:
                print("⚠️  Введите 'да' или 'нет'.")
        except KeyboardInterrupt:
            print("\n[!] Отменено пользователем.")
            return False
        except Exception:
            return False


# ─────────────────────────────────────────────
#  ВИЗУАЛЬНЫЙ ИНТЕРФЕЙС
# ─────────────────────────────────────────────

def clear_screen():
    """Очистка экрана."""
    os.system('cls' if os.name == 'nt' else 'clear')


def print_header(title: str):
    """Печать заголовка."""
    print("\n" + "═" * 60)
    print(f"  {title}")
    print("═" * 60)


def print_box(text: str, width: int = 60):
    """Печать текста в рамке."""
    print("┌" + "─" * (width - 2) + "┐")
    for line in text.split('\n'):
        print(f"│ {line:<{width-4}} │")
    print("└" + "─" * (width - 2) + "┘")


def print_progress_bar(current: float, total: float, width: int = 40):
    """Печать прогресс-бара."""
    if total == 0:
        percent = 0
    else:
        percent = (current / total) * 100
    
    filled = int(width * current / total) if total > 0 else 0
    bar = "█" * filled + "░" * (width - filled)
    print(f"\r  [{bar}] {percent:.0f}%", end="", flush=True)


def show_main_menu(device: AirFryerDevice):
    """Главное меню устройства."""
    clear_screen()
    print_header("УМНЫЙ АЭРОГРИЛЬ - ПАНЕЛЬ УПРАВЛЕНИЯ")
    print(device.get_status())
    print("─" * 60)
    print("  [1]  Установить температуру")
    print("  [2]  Установить время")
    print("  [3]  Установить скорость вентилятора")
    print("  [4]  Указать вес продукта")
    print("  [5]  Выбрать режим готовки")
    print("  [6]  Создать свой режим")
    print("  [7]  Открыть/Закрыть крышку")
    print("  [8]  Старт / Пауза")
    print("  [9]  Аварийный стоп")
    print("  [10] Настройки (язык, единицы)")
    print("  [11] История готовки")
    print("  [12] Симуляция потери связи")
    print("  [0]  Выключить устройство")
    print("═" * 60)


def handle_temperature(device: AirFryerDevice):
    """Установка температуры."""
    print_header("УСТАНОВКА ТЕМПЕРАТУРЫ")
    print(f"  Текущая: {device.get_display_temp(device.current_temp):.0f}{device.temperature_unit.value}")
    print(f"  Целевая: {device.get_display_temp(device.target_temp):.0f}{device.temperature_unit.value}")
    print(f"  Диапазон: {HARDWARE_LIMITS['min_temp']}-{HARDWARE_LIMITS['max_temp']}{device.temperature_unit.value}")
    print("─" * 60)
    
    temp = safe_input("Введите температуру", "float", 
                      HARDWARE_LIMITS["min_temp"], 
                      HARDWARE_LIMITS["max_temp"])
    
    if temp is None:
        print("\n️  Установка температуры отменена.")
        input("\nНажмите Enter для возврата в меню...")
        return
    
    ok, msg = device.set_target_temp(temp)
    print(f"\n[{('OK' if ok else 'ERR')}] {msg}")
    input("\nНажмите Enter для возврата в меню...")


def handle_time(device: AirFryerDevice):
    """Установка времени."""
    print_header("УСТАНОВКА ВРЕМЕНИ")
    print(f"  Текущее время: {device.time_left} мин")
    print(f"  Диапазон: {HARDWARE_LIMITS['min_time']}-{HARDWARE_LIMITS['max_time']} мин")
    print("─" * 60)
    
    mins = safe_input("Введите время в минутах", "int", 
                      HARDWARE_LIMITS["min_time"], 
                      HARDWARE_LIMITS["max_time"])
    
    if mins is None:
        print("\n⚠️  Установка времени отменена.")
        input("\nНажмите Enter для возврата в меню...")
        return
    
    ok, msg = device.set_time(mins)
    print(f"\n[{('OK' if ok else 'ERR')}] {msg}")
    input("\nНажмите Enter для возврата в меню...")


def handle_fan(device: AirFryerDevice):
    """Установка вентилятора."""
    print_header("УСТАНОВКА СКОРОСТИ ВЕНТИЛЯТОРА")
    print(f"  Текущий уровень: {device.fan_level}/5")
    print(f"  Диапазон: {min(HARDWARE_LIMITS['fan_levels'])}-{max(HARDWARE_LIMITS['fan_levels'])}")
    print("─" * 60)
    
    level = safe_input("Введите уровень вентилятора", "int", 
                       min(HARDWARE_LIMITS["fan_levels"]), 
                       max(HARDWARE_LIMITS["fan_levels"]))
    
    if level is None:
        print("\n⚠️  Установка отменена.")
        input("\nНажмите Enter для возврата в меню...")
        return
    
    ok, msg = device.set_fan_level(level)
    print(f"\n[{('OK' if ok else 'ERR')}] {msg}")
    input("\nНажмите Enter для возврата в меню...")


def handle_weight(device: AirFryerDevice):
    """Установка веса продукта."""
    print_header("УКАЗАНИЕ ВЕСА ПРОДУКТА")
    print(f"  Текущий вес: {device.get_display_weight(device.product_weight) if device.product_weight else 'не указан'}")
    print(f"  Диапазон: {device.get_display_weight(HARDWARE_LIMITS['min_weight']):.0f}-{device.get_display_weight(HARDWARE_LIMITS['max_weight']):.0f} {device.weight_unit.value}")
    print("─" * 60)
    
    weight = safe_input("Введите вес продукта", "float", 
                        device.get_display_weight(HARDWARE_LIMITS["min_weight"]),
                        device.get_display_weight(HARDWARE_LIMITS["max_weight"]))
    
    if weight is None:
        print("\n⚠️  Установка веса отменена.")
        input("\nНажмите Enter для возврата в меню...")
        return
    
    ok, msg = device.set_product_weight(weight)
    print(f"\n[{('OK' if ok else 'ERR')}] {msg}")
    input("\nНажмите Enter для возврата в меню...")


def handle_modes(device: AirFryerDevice):
    """Выбор режима готовки."""
    print_header("ВЫБОР РЕЖИМА ГОТОВКИ")
    
    print("\n  ПРЕДУСТАНОВЛЕННЫЕ РЕЖИМЫ:")
    print("  ─" * 30)
    for pid, mode in device.preset_modes.items():
        print(f"  [{pid}] {mode.name:<20} {mode.temp}°C, {mode.time} мин, вент. {mode.fan_level}/5")
        if mode.description:
            print(f"      {mode.description}")
    
    if device.user_modes:
        print("\n  ПОЛЬЗОВАТЕЛЬСКИЕ РЕЖИМЫ:")
        print("  ─" * 30)
        for pid, mode in device.user_modes.items():
            print(f"  [{pid}] {mode.name:<20} {mode.temp}°C, {mode.time} мин")
    
    print("\n  [0] Отмена")
    print("═" * 60)
    
    mode_id = safe_input("Выберите номер режима", "str", max_length=5)
    
    if mode_id is None or mode_id == "0":
        print("\n️  Выбор режима отменен.")
        input("\nНажмите Enter для возврата в меню...")
        return
    
    if mode_id in device.preset_modes or mode_id in device.user_modes:
        ok, msg = device.select_preset(mode_id)
        print(f"\n[{('OK' if ok else 'ERR')}] {msg}")
    else:
        print("⚠️  Режим не найден!")
    
    input("\nНажмите Enter для возврата в меню...")


def handle_create_mode(device: AirFryerDevice):
    """Создание пользовательского режима."""
    print_header("СОЗДАНИЕ НОВОГО РЕЖИМА")
    
    if len(device.user_modes) >= 10:
        print("⚠️  Максимум 10 пользовательских режимов!")
        input("\nНажмите Enter для возврата в меню...")
        return
    
    print("  Заполните параметры нового режима:")
    print("  (введите '0' или 'esc' на любом шаге для отмены)")
    print("─" * 60)
    
    name = safe_input("Название режима (1-50 символов)", "str", max_length=50)
    if not name:
        print("\n⚠️  Создание режима отменено.")
        input("\nНажмите Enter для возврата в меню...")
        return
    
    temp = safe_input(f"Температура ({HARDWARE_LIMITS['min_temp']}-{HARDWARE_LIMITS['max_temp']}°C)", 
                      "float", HARDWARE_LIMITS["min_temp"], HARDWARE_LIMITS["max_temp"])
    if temp is None:
        print("\n⚠️  Создание режима отменено.")
        input("\nНажмите Enter для возврата в меню...")
        return
    
    time_mins = safe_input(f"Время ({HARDWARE_LIMITS['min_time']}-{HARDWARE_LIMITS['max_time']} мин)", 
                           "int", HARDWARE_LIMITS["min_time"], HARDWARE_LIMITS["max_time"])
    if time_mins is None:
        print("\n⚠️  Создание режима отменено.")
        input("\nНажмите Enter для возврата в меню...")
        return
    
    fan = safe_input(f"Уровень вентилятора ({min(HARDWARE_LIMITS['fan_levels'])}-{max(HARDWARE_LIMITS['fan_levels'])})", 
                     "int", min(HARDWARE_LIMITS["fan_levels"]), max(HARDWARE_LIMITS["fan_levels"]))
    if fan is None:
        print("\n⚠️  Создание режима отменено.")
        input("\nНажмите Enter для возврата в меню...")
        return
    
    desc = safe_input("Описание (необязательно, Enter для пропуска)", "str", max_length=100, allow_cancel=False)
    if desc is None:
        desc = ""
    
    print(f"\n  Создать режим '{name}'?")
    print(f"  Параметры: {temp}°C, {time_mins} мин, вентилятор {fan}/5")
    
    if confirm_action("Подтвердить создание"):
        ok, msg = device.create_user_mode(name, temp, time_mins, fan, desc)
        print(f"\n[{('OK' if ok else 'ERR')}] {msg}")
    else:
        print("\n⚠️  Создание режима отменено.")
    
    input("\nНажмите Enter для возврата в меню...")


def handle_start_pause(device: AirFryerDevice):
    """Управление запуском/паузой."""
    print_header("УПРАВЛЕНИЕ ЗАПУСКОМ")
    
    if not device.is_running:
        print("  Текущие параметры:")
        print(f"  Температура: {device.get_display_temp(device.target_temp):.0f}{device.temperature_unit.value}")
        print(f"  Время: {device.time_left} мин")
        print(f"  Вентилятор: {device.fan_level}/5")
        print(f"  Вес продукта: {device.get_display_weight(device.product_weight) if device.product_weight else 'не указан'}")
        print(f"  Крышка: {'открыта' if device.lid_is_open else 'закрыта'}")
        print("─" * 60)
        
        if not confirm_action("Запустить аэрогриль"):
            print("\n⚠️  Запуск отменен.")
            input("\nНажмите Enter для возврата в меню...")
            return
        
        ok, msg = device.start()
        print(f"\n[{('OK' if ok else 'ERR')}] {msg}")
        
        if ok:
            print("\n  Запуск процесса готовки...")
            print("  Для экстренной остановки нажмите Ctrl+C")
            print("─" * 60)
            
            try:
                while device.is_running and not device.is_paused and device.time_left > 0:
                    ok, msg = device.simulate_physics_tick()
                    
                    if not ok:
                        print(f"\n\n  {msg}")
                        break
                    
                    # Отображение прогресса
                    temp_percent = (device.current_temp / device.target_temp) * 100 if device.target_temp > 0 else 0
                    time_percent = ((device.total_time - device.time_left) / device.total_time) * 100 if device.total_time > 0 else 0
                    
                    print(f"\r  Температура: ", end="")
                    print_progress_bar(device.current_temp, device.target_temp, 20)
                    print(f"  Время: ", end="")
                    print_progress_bar(device.total_time - device.time_left, device.total_time, 20)
                    print(f"  Осталось: {device.time_left} мин", end="", flush=True)
                    
                    time.sleep(0.5)
                    
                    if msg == "🔔  ГОТОВКА ЗАВЕРШЕНА!":
                        print(f"\n\n🔔  {msg}")
                        break
                
            except KeyboardInterrupt:
                print("\n\n[!] ЭКСТРЕННАЯ ОСТАНОВКА ПОЛЬЗОВАТЕЛЕМ!")
                device.emergency_stop()
            
            print("\n" + "─" * 60)
            input("Нажмите Enter для возврата в меню...")
    else:
        if confirm_action("Поставить на паузу"):
            ok, msg = device.pause()
            print(f"\n[{('OK' if ok else 'ERR')}] {msg}")
        else:
            print("\n⚠️  Пауза отменена.")
        
        input("\nНажмите Enter для возврата в меню...")


def handle_settings(device: AirFryerDevice):
    """Настройки устройства."""
    print_header("НАСТРОЙКИ УСТРОЙСТВА")
    
    print(f"  Язык: {'Русский' if device.language == Language.RUSSIAN else 'English'}")
    print(f"  Температура: {device.temperature_unit.value}")
    print(f"  Вес: {device.weight_unit.value}")
    print("─" * 60)
    print("  [1] Изменить язык")
    print("  [2] Изменить единицы температуры")
    print("  [3] Изменить единицы веса")
    print("  [0] Отмена")
    print("═" * 60)
    
    choice = safe_input("Выберите настройку", "str", max_length=2)
    
    if choice is None or choice == "0":
        print("\n⚠️  Настройки отменены.")
        input("\nНажмите Enter для возврата в меню...")
        return
    
    if choice == "1":
        device.language = Language.ENGLISH if device.language == Language.RUSSIAN else Language.RUSSIAN
        print(f"✅  Язык изменен на {'English' if device.language == Language.ENGLISH else 'Русский'}")
    elif choice == "2":
        device.temperature_unit = Units.FAHRENHEIT if device.temperature_unit == Units.CELSIUS else Units.CELSIUS
        print(f"✅  Единицы температуры: {device.temperature_unit.value}")
    elif choice == "3":
        device.weight_unit = Units.OUNCES if device.weight_unit == Units.GRAMS else Units.GRAMS
        print(f"✅  Единицы веса: {device.weight_unit.value}")
    else:
        print("️  Неверный выбор!")
    
    device.save_settings()
    input("\nНажмите Enter для возврата в меню...")


def handle_history(device: AirFryerDevice):
    """Просмотр истории готовки."""
    print_header("ИСТОРИЯ ГОТОВКИ")
    
    if not device.cooking_history:
        print("  История пуста.")
    else:
        print(f"  Всего записей: {len(device.cooking_history)}")
        print("─" * 60)
        
        for i, session in enumerate(reversed(device.cooking_history[-10:]), 1):
            date = datetime.fromisoformat(session.date).strftime("%d.%m.%Y %H:%M")
            status = "✅" if session.completed else "❌"
            print(f"  {i}. {status} {date} - {session.mode}")
            print(f"     {session.temp}°C, {session.time} мин, вес: {session.weight}г" if session.weight else f"     {session.temp}°C, {session.time} мин")
    
    print("\n  [0] Отмена")
    print("═" * 60)
    
    input("Нажмите Enter для возврата в меню...")


def handle_connection_sim(device: AirFryerDevice):
    """Симуляция потери связи."""
    print_header("СИМУЛЯЦИЯ ПОТЕРИ СВЯЗИ")
    
    status = "подключено" if device.connection_status else "отключено"
    print(f"  Текущий статус: {status}")
    print("─" * 60)
    
    if confirm_action("Переключить статус связи"):
        device.connection_status = not device.connection_status
        if device.connection_status:
            print("✅  Связь восстановлена")
        else:
            print("️  Связь потеряна. Устройство работает автономно.")
    else:
        print("\n⚠️  Симуляция отменена.")
    
    input("\nНажмите Enter для возврата в меню...")


# ─────────────────────────────────────────────
#  ГЛАВНАЯ ФУНКЦИЯ
# ─────────────────────────────────────────────

def main():
    """Главная точка входа в программу."""
    print("Инициализация умного аэрогриля...")
    print("Загрузка системы безопасности...")
    print("Проверка датчиков...")
    time.sleep(1)
    
    device = AirFryerDevice()
    
    print("\n✅  Устройство готово к работе!")
    print("⚠️  Внимание: Крышка открыта. Закройте перед запуском.")
    time.sleep(2)
    
    while True:
        try:
            show_main_menu(device)
            choice = safe_input("Выберите действие", "str", max_length=3, allow_cancel=False)
            
            if choice is None or choice == "0":
                if device.is_running:
                    if confirm_action("Устройство работает. Выключить?"):
                        device.emergency_stop()
                        print("\n✅  Устройство выключено. До свидания!")
                        break
                    else:
                        print("\n️  Выключение отменено.")
                        continue
                else:
                    print("\n✅  Устройство выключено. До свидания!")
                    break
            
            elif choice == "1":
                handle_temperature(device)
            
            elif choice == "2":
                handle_time(device)
            
            elif choice == "3":
                handle_fan(device)
            
            elif choice == "4":
                handle_weight(device)
            
            elif choice == "5":
                handle_modes(device)
            
            elif choice == "6":
                handle_create_mode(device)
            
            elif choice == "7":
                print_header("УПРАВЛЕНИЕ КРЫШКОЙ")
                print(f"  Текущее состояние: {'открыта' if device.lid_is_open else 'закрыта'}")
                print("─" * 60)
                
                if confirm_action("Переключить состояние крышки"):
                    ok, msg = device.toggle_lid()
                    print(f"\n[{('OK' if ok else 'ERR')}] {msg}")
                else:
                    print("\n⚠️  Действие отменено.")
                
                input("\nНажмите Enter для возврата в меню...")
            
            elif choice == "8":
                handle_start_pause(device)
            
            elif choice == "9":
                print_header("АВАРИЙНЫЙ СТОП")
                print("  ⚠️  ВНИМАНИЕ: Это действие полностью остановит устройство!")
                print("  Все текущие настройки будут сброшены.")
                print("─" * 60)
                
                if confirm_action("Выполнить аварийный стоп"):
                    ok, msg = device.emergency_stop()
                    print(f"\n[{('OK' if ok else 'ERR')}] {msg}")
                else:
                    print("\n⚠️  Аварийный стоп отменен.")
                
                input("\nНажмите Enter для возврата в меню...")
            
            elif choice == "10":
                handle_settings(device)
            
            elif choice == "11":
                handle_history(device)
            
            elif choice == "12":
                handle_connection_sim(device)
            
            else:
                print("⚠️  Неверный выбор! Попробуйте снова.")
                input("\nНажмите Enter для возврата в меню...")
        
        except Exception as e:
            print(f"\n❌  КРИТИЧЕСКАЯ ОШИБКА: {e}")
            print("Перезагрузка системы...")
            time.sleep(2)
            continue


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\n  ФАТАЛЬНАЯ ОШИБКА: {e}")
        print("Система остановлена в целях безопасности.")
        sys.exit(1)