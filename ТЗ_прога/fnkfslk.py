import turtle
import sys

# ─────────────────────────────────────────────
#  Функции рисования фигур
# ─────────────────────────────────────────────

def draw_square(t, size):
    """Рисует квадрат."""
    for _ in range(4):
        t.forward(size)
        t.left(90)

def draw_rectangle(t, width, height):
    """Рисует прямоугольник."""
    for _ in range(2):
        t.forward(width)
        t.left(90)
        t.forward(height)
        t.left(90)

def draw_triangle(t, size):
    """Рисует равносторонний треугольник."""
    for _ in range(3):
        t.forward(size)
        t.left(120)

def draw_circle(t, radius):
    """Рисует круг."""
    t.circle(radius)

def draw_pentagon(t, size):
    """Рисует правильный пятиугольник."""
    for _ in range(5):
        t.forward(size)
        t.left(72)

def draw_hexagon(t, size):
    """Рисует правильный шестиугольник."""
    for _ in range(6):
        t.forward(size)
        t.left(60)

def draw_star(t, size):
    """Рисует пятиконечную звезду."""
    for _ in range(5):
        t.forward(size)
        t.right(144)

# ─────────────────────────────────────────────
#  Ввод данных с защитой от ошибок
# ─────────────────────────────────────────────

def get_positive_number(prompt, max_value=1000):
    """
    Запрашивает у пользователя положительное число.
    Защищено от: букв, спецсимволов, отрицательных чисел,
    нуля, слишком больших значений, пустого ввода.
    """
    while True:
        try:
            user_input = input(prompt).strip()

            if not user_input:
                print("️  Ввод пустой! Пожалуйста, введите число.")
                continue

            # Заменяем запятую на точку (для дробных чисел)
            user_input = user_input.replace(',', '.')

            value = float(user_input)

            if value <= 0:
                print("⚠️  Число должно быть больше нуля! Попробуйте снова.")
                continue

            if value > max_value:
                print(f"⚠️  Число слишком большое! Максимум: {max_value}. Попробуйте снова.")
                continue

            return value

        except ValueError:
            print("⚠️  Это не число! Пожалуйста, введите числовое значение.")
        except KeyboardInterrupt:
            print("\n\n👋 Программа прервана пользователем. До свидания!")
            sys.exit(0)
        except Exception as e:
            print(f"⚠️  Произошла неожиданная ошибка: {e}. Попробуйте снова.")


def get_menu_choice(prompt, options):
    """
    Запрашивает выбор из меню.
    Защищено от невалидного ввода.
    """
    while True:
        try:
            user_input = input(prompt).strip()

            if not user_input:
                print("⚠️  Ввод пустой! Пожалуйста, выберите вариант.")
                continue

            # Проверяем, является ли ввод числом
            if user_input.isdigit():
                choice = int(user_input)
                if 1 <= choice <= len(options):
                    return choice
                else:
                    print(f"⚠️  Нет такого варианта! Выберите число от 1 до {len(options)}.")
            else:
                # Пробуем найти по названию (регистронезависимо)
                user_lower = user_input.lower()
                for i, option in enumerate(options, 1):
                    if option.lower() == user_lower or option.lower().startswith(user_lower):
                        return i
                print(f"️  Непонятный ввод '{user_input}'. Выберите число от 1 до {len(options)}.")

        except KeyboardInterrupt:
            print("\n\n👋 Программа прервана пользователем. До свидания!")
            sys.exit(0)
        except Exception as e:
            print(f"⚠️  Произошла ошибка: {e}. Попробуйте снова.")


# ─────────────────────────────────────────────
#  Главное меню
# ─────────────────────────────────────────────

def show_menu():
    """Показывает меню выбора фигуры."""
    print("\n" + "=" * 45)
    print("  🎨  ПРОГРАММА ДЛЯ РИСОВАНИЯ ФИГУР  🎨")
    print("=" * 45)
    print("  1. Квадрат")
    print("  2. Прямоугольник")
    print("  3. Треугольник")
    print("  4. Круг")
    print("  5. Пятиугольник")
    print("  6. Шестиугольник")
    print("  7. Звезда")
    print("  0. Выйти из программы")
    print("=" * 45)


# ─────────────────────────────────────────────
#  Основная программа
# ─────────────────────────────────────────────

def main():
    """Главная функция программы."""

    # Настройка turtle
    screen = turtle.Screen()
    screen.title("Рисование фигур")
    screen.bgcolor("white")
    screen.setup(width=700, height=600)

    t = turtle.Turtle()
    t.speed(3)
    t.pensize(2)
    t.color("blue")

    print("\n👋 Добро пожаловать в программу рисования фигур!")
    print("   Вводите числа или названия фигур.")
    print("   Для выхода выберите '0'.\n")

    while True:
        show_menu()

        try:
            choice = get_menu_choice("\nВыберите фигуру (номер или название): ",
                                     ["квадрат", "прямоугольник", "треугольник",
                                      "круг", "пятиугольник", "шестиугольник", "звезда"])
        except Exception as e:
            print(f"⚠️  Ошибка при выборе: {e}. Попробуйте снова.")
            continue

        # Выход из программы
        if choice == 0:
            print("\n👋 Спасибо за использование программы! До свидания!")
            break

        # Очищаем холст перед новым рисунком
        t.clear()
        t.penup()
        t.home()
        t.pendown()

        try:
            if choice == 1:
                # Квадрат
                size = get_positive_number("Введите размер стороны квадрата (1-500): ", 500)
                t.color("blue")
                draw_square(t, size)
                print(f"✅ Квадрат со стороной {size} нарисован!")

            elif choice == 2:
                # Прямоугольник
                width = get_positive_number("Введите ширину прямоугольника (1-500): ", 500)
                height = get_positive_number("Введите высоту прямоугольника (1-500): ", 500)
                t.color("green")
                draw_rectangle(t, width, height)
                print(f"✅ Прямоугольник {width}x{height} нарисован!")

            elif choice == 3:
                # Треугольник
                size = get_positive_number("Введите размер стороны треугольника (1-500): ", 500)
                t.color("red")
                draw_triangle(t, size)
                print(f"✅ Треугольник со стороной {size} нарисован!")

            elif choice == 4:
                # Круг
                radius = get_positive_number("Введите радиус круга (1-300): ", 300)
                t.color("purple")
                draw_circle(t, radius)
                print(f"✅ Круг с радиусом {radius} нарисован!")

            elif choice == 5:
                # Пятиугольник
                size = get_positive_number("Введите размер стороны пятиугольника (1-300): ", 300)
                t.color("orange")
                draw_pentagon(t, size)
                print(f"✅ Пятиугольник со стороной {size} нарисован!")

            elif choice == 6:
                # Шестиугольник
                size = get_positive_number("Введите размер стороны шестиугольника (1-300): ", 300)
                t.color("brown")
                draw_hexagon(t, size)
                print(f"✅ Шестиугольник со стороной {size} нарисован!")

            elif choice == 7:
                # Звезда
                size = get_positive_number("Введите размер звезды (1-400): ", 400)
                t.color("gold")
                draw_star(t, size)
                print(f"✅ Звезда размером {size} нарисована!")

        except turtle.Terminator:
            print("\n⚠️  Окно рисования было закрыто. Перезапуск...")
            screen = turtle.Screen()
            screen.title("Рисование фигур")
            screen.bgcolor("white")
            screen.setup(width=700, height=600)
            t = turtle.Turtle()
            t.speed(3)
            t.pensize(2)
            t.color("blue")
            continue

        except Exception as e:
            print(f"⚠️  Произошла ошибка при рисовании: {e}")
            continue

        # Спрашиваем, хочет ли пользователь продолжить
        print("\n" + "-" * 45)
        try:
            again = input("Хотите нарисовать ещё одну фигуру? (да/нет): ").strip().lower()
        except KeyboardInterrupt:
            print("\n\n👋 Программа прервана. До свидания!")
            break
        except Exception:
            again = "нет"

        if again not in ("да", "д", "yes", "y", "1"):
            print("\n👋 Спасибо за использование программы! До свидания!")
            break

    # Закрываем окно turtle
    try:
        screen.bye()
    except turtle.Terminator:
        pass


# ─────────────────────────────────────────────
#  Запуск программы
# ─────────────────────────────────────────────

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n👋 Программа прервана пользователем. До свидания!")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Критическая ошибка: {e}")
        print("Программа завершена.")
        sys.exit(1)