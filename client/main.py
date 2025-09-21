import urwid
import threading
import time
import atexit
import sys
from client.state import app_state
from client.views import palette
from client.screens import login_screen, global_chat_screen, private_chat_screen, help_screen
from database.db import init_database, update_user_online_status, store_global_message

# Флаг для контроля работы фонового потока
running = True

def handle_input(key):
    """Обработчик клавиш для главного меню"""
    if key in ('f1', 'F1'):
        app_state.loop.widget = global_chat_screen()
    elif key in ('f2', 'F2'):
        app_state.loop.widget = private_chat_screen()
    elif key in ('f3', 'F3'):
        app_state.loop.widget = help_screen()
    elif key in ('f9', 'F9'):
        if app_state.mode == 'private':
            app_state.loop.widget = private_chat_screen()
    elif key in ('q', 'Q'):
        raise urwid.ExitMainLoop()

def refresh_status():
    """Фоновая задача для обновления онлайн-статуса"""
    while running:
        if hasattr(app_state, 'username') and app_state.username:
            try:
                update_user_online_status(app_state.username, True)
            except Exception as e:
                print(f"Ошибка обновления статуса: {e}")
        time.sleep(60)

def cleanup():
    """Функция для очистки при завершении работы"""
    global running
    running = False
    
    if hasattr(app_state, 'username') and app_state.username:
        try:
            update_user_online_status(app_state.username, False)
            print("\nСтатус пользователя обновлен: не в сети")
        except Exception as e:
            print(f"Ошибка при обновлении статуса: {e}")
    
    if hasattr(app_state, 'loop'):
        app_state.loop.stop()
    
    print("Завершение работы клиента...")

def main():
    """Главная функция запуска клиента"""
    # Инициализация базы данных
    init_database()

    # Создаём экран входа
    screen = login_screen()

    # Регистрируем функцию очистки
    atexit.register(cleanup)

    # Запускаем фоновое обновление статуса
    status_thread = threading.Thread(target=refresh_status, daemon=True)
    status_thread.start()

    # Создаем и запускаем главный цикл
    app_state.loop = urwid.MainLoop(
        screen,
        palette,
        unhandled_input=handle_input,
        handle_mouse=False
    )

    try:
        app_state.loop.run()
    except KeyboardInterrupt:
        print("\nПолучен сигнал KeyboardInterrupt")
    except Exception as e:
        print(f"Ошибка в главном цикле: {e}")
    finally:
        cleanup()

if __name__ == "__main__":
    main()