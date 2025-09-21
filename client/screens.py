import sys
import os
import time
import threading
import urwid
import socket
from cfg import URL_CREATOR, CREATOR, version, account_limit
from datetime import datetime
from client.state import app_state
from client.views import header, footer, palette
from client.chat import connect_to_chat
from phrases import phrases_join, phrases_left
from database.db import (
    register_user, authenticate_user, get_all_users, get_nickname,
    store_private_message, get_undelivered_messages,
    get_private_messages_history, delete_chat_history,
    store_global_message, get_global_messages, get_all_usernames,
    get_online_users, get_all_users_with_status
)

# === Login Screen ===
def login_screen():
    # Виджеты ввода
    username_edit = urwid.AttrMap(urwid.Edit("Логин: "), 'login_label')
    password_edit = urwid.AttrMap(urwid.Edit("Пароль: ", mask='*'), 'login_label')
    nickname_edit = urwid.AttrMap(urwid.Edit("Никнейм: "), 'login_label')

    # Сообщение об ошибке/успехе
    msg = urwid.Text("")

    # Заметка для пользователя (как в первом коде)
    info_text = urwid.Text([
        ('system_message', "Примечание: "),
        ('chat_msg', "Никнейм отображается в чате. Для входа используйте логин и пароль.")
    ])

    # === Обработчики кнопок ===
    def handle_login(button):
        user = username_edit.base_widget.edit_text.strip()
        pw = password_edit.base_widget.edit_text.strip()
        ok, result = authenticate_user(user, pw)

        if ok:
            app_state.username = user
            app_state.nickname = result
            app_state.sock = connect_to_chat(result)
            if app_state.sock:
                app_state.mode = 'global'

                if not app_state.chat_listener_started:
                    threading.Thread(target=receive_msgs, daemon=True).start()
                    app_state.chat_listener_started = True

                if not app_state.message_checker_started:
                    threading.Thread(target=check_messages_periodically, daemon=True).start()
                    app_state.message_checker_started = True

                app_state.loop.widget = global_chat_screen()
            else:
                msg.set_text(('error', "Ошибка подключения к серверу"))
        else:
            msg.set_text(('error', result))

    # Функция для получения IPv4 адреса SSH клиента
    def get_ssh_client_ip():
        try:
            # Получаем IP из переменной окружения SSH_CLIENT (если подключены по SSH)
            ssh_client = os.environ.get('SSH_CLIENT')
            if ssh_client:
                # SSH_CLIENT формат: "client_ip client_port server_port"
                client_ip = ssh_client.split()[0]
                return client_ip
            
            # Если не SSH, пробуем определить локальный IP
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except Exception as e:
            print(f"Ошибка получения IP: {e}")
            return "127.0.0.1"  # fallback на localhost

    # Функция проверки количества учетных записей с данного IPv4
    def check_ip_account_limit(ip):
        try:
            users = get_all_users()
            count = 0
            for user in users:
                if user.get('ip_address') == ip:
                    count += 1
                    if count >= account_limit:
                        return False, f"С вашего IP ({ip}) уже создано максимальное количество аккаунтов ({account_limit})"
            return True, ""
        except Exception as e:
            print(f"Ошибка проверки лимита аккаунтов: {e}")
            return False, f"Ошибка проверки лимита аккаунтов: {e}"
    
    def handle_register(button):
        user = username_edit.base_widget.edit_text.strip()
        pw = password_edit.base_widget.edit_text.strip()
        nick = nickname_edit.base_widget.edit_text.strip()
        if not user or not pw or not nick:
                msg.set_text(('error', "Заполните все поля"))
                return
                
        if len(user) < 4:
            msg.set_text(('error', "Логин должен быть не менее 4 символов"))
            return
                
        if len(nick) < 5:
            msg.set_text(('error', "Никнейм должен быть не менее 5 символов"))
            return
    
        # Получаем IPv4 автоматически
        ipv4 = get_ssh_client_ip()
            
        # Проверяем лимит аккаунтов с этого IP
        ip_allowed, ip_error = check_ip_account_limit(ipv4)
        if not ip_allowed:
            msg.set_text(('error', ip_error))
            return

        ok, result = register_user(user, pw, nick, ipv4)
        msg.set_text(('success' if ok else 'error', result))

    # === Кнопки ===
    login_btn = urwid.Button("Войти", on_press=handle_login)
    register_btn = urwid.Button("Регистрация", on_press=handle_register)

    buttons = urwid.Columns([
        urwid.AttrMap(login_btn, 'login_button', 'login_button_focus'),
        urwid.AttrMap(register_btn, 'login_button', 'login_button_focus')
    ])

    # === Основной контейнер ===
    pile = urwid.Pile([
        username_edit,
        password_edit,
        nickname_edit,
        urwid.Divider(),
        info_text,     # Заметка
        urwid.Divider(),
        buttons,
        urwid.Divider(),
        msg
    ])

    # Рамка с заголовком
    login_box = urwid.LineBox(
        urwid.Filler(pile, valign='top'),
        title="Авторизация",
        title_attr='login_label'
    )

    # Фрейм с header/footer
    return urwid.Frame(
        header=header(),
        body=login_box,
        footer=footer("Вход или регистрация")
    )


# === Receive Messages === 
def receive_msgs():
    """Функция для получения сообщений от сервера в фоновом режиме"""
    while True:
        try:
            if app_state.sock is None:
                time.sleep(1)
                continue

            data = app_state.sock.recv(1024)
            if not data:
                continue

            text = data.decode().strip()

            def update_ui(current_text):
                """Внутренняя функция для обновления интерфейса"""
                try:
                    # Обработка системных сообщений
                    if current_text.startswith("[SYSTEM]") and app_state.global_log:
                        raw_text = current_text[len("[SYSTEM]"):].strip()

                        # Определение цвета
                        if any(phrase in raw_text for phrase in phrases_join):
                            color = 'system_join'
                            message_type = 'join'
                        elif any(phrase in raw_text for phrase in phrases_left):
                            color = 'system_leave'
                            message_type = 'left'
                        else:
                            color = 'system_message'
                            message_type = 'system_message'

                        formatted_msg = f"[SYSTEM] {raw_text}"

                        # Сохраняем системное сообщение в базу (отправитель - "system")
                        store_global_message('system', raw_text, message_type)
                        
                        app_state.global_log.body.append(
                            urwid.Text((color, formatted_msg)))
                        app_state.global_log.set_focus(len(app_state.global_log.body) - 1)
                        if app_state.mode == 'global':
                            app_state.loop.draw_screen()

                    # Обработка авто-сообщений
                    elif current_text.startswith("[AUTO-MESSAGE]") and app_state.global_log:
                        auto_text = current_text[len("[AUTO-MESSAGE]"):].strip()
                        
                        # Сохраняем авто-сообщение в базу (отправитель - "system")
                        store_global_message('system', auto_text, 'system_message')
                        
                        app_state.global_log.body.append(
                            urwid.Text(('automessage', current_text)))
                        app_state.global_log.set_focus(len(app_state.global_log.body) - 1)
                        if app_state.mode == 'global':
                            app_state.loop.draw_screen()

                    # Обычные сообщения от пользователей
                    elif current_text.startswith("[") and "]: " in current_text:
                        parts = current_text.split("]: ", 1)
                        nickname = parts[0][1:]
                        message = parts[1]

                        # Определяем username отправителя по nickname
                        sender_username = None
                        users = get_all_users()
                        for user in users:
                            if user['nickname'] == nickname:
                                sender_username = user['username']
                                break
                        
                        # Если не нашли username, используем nickname как fallback
                        if not sender_username:
                            sender_username = nickname
                        
                        color = 'self_msg' if nickname == app_state.nickname else 'chat_msg'
                        
                        # Сохраняем сообщение в базу с правильным username отправителя
                        store_global_message(sender_username, message, 'user_message')
                        
                        if app_state.global_log:
                            app_state.global_log.body.append(
                                urwid.Text((color, current_text)))
                            app_state.global_log.set_focus(len(app_state.global_log.body) - 1)
                            if app_state.mode == 'global':
                                app_state.loop.draw_screen()
                                
                    elif current_text.startswith("PRIVATE:"):
                        try:
                            parts = current_text.split(':', 3)
                            if len(parts) < 4:
                                raise ValueError("Неверный формат приватного сообщения")

                            sender_username, sender_nick, msg_content = parts[1], parts[2], parts[3]
                            
                            # Сохраняем приватное сообщение в базу
                            store_private_message(sender_username, app_state.username, msg_content)
                            
                            if sender_username not in app_state.private_buffers:
                                app_state.private_buffers[sender_username] = urwid.SimpleListWalker([])

                            msg_text = f"[{sender_nick} → Вы]: {msg_content}"

                            # Проверяем, нет ли уже такого сообщения (чтобы избежать дублирования)
                            if not any(msg_text in str(msg) for msg in app_state.private_buffers[sender_username]):
                                app_state.private_buffers[sender_username].append(
                                    urwid.Text(('chat_msg', msg_text)))

                            if not hasattr(app_state, 'unread_private'):
                                app_state.unread_private = set()
                            app_state.unread_private.add(sender_username)

                            # Обновляем интерфейс, если открыт чат с этим пользователем
                            if (app_state.mode == 'private' and
                                hasattr(app_state, 'current_private') and
                                app_state.current_private == sender_username):
                                
                                app_state.private_log.body = app_state.private_buffers[sender_username]
                                if app_state.private_log.body:
                                    app_state.private_log.set_focus(len(app_state.private_log.body) - 1)
                                
                                app_state.unread_private.discard(sender_username)
                                app_state.loop.draw_screen()
                                
                                # Обновляем список пользователей (убираем ✉)
                                if hasattr(app_state, 'user_listbox'):
                                    for widget in app_state.user_listbox.body:
                                        if hasattr(widget, 'username') and widget.username == sender_username:
                                            widget.original_widget.set_text(widget.nickname)
                                            break
                            else:
                                # Обновляем список пользователей (добавляем ✉)
                                if hasattr(app_state, 'user_listbox'):
                                    for widget in app_state.user_listbox.body:
                                        if hasattr(widget, 'username') and widget.username == sender_username:
                                            widget.original_widget.set_text(widget.nickname + " (✉)")
                                            break

                        except Exception as e:
                            error_msg = f"Ошибка обработки приватного сообщения: {e}"
                            if app_state.global_log:
                                app_state.global_log.body.append(
                                    urwid.Text(('error', error_msg)))
                                app_state.global_log.set_focus(len(app_state.global_log.body) - 1)

                except Exception as e:
                    print(f"Ошибка в update_ui: {e}")

            if app_state.loop:
                # Передаем текущее значение text в функции update_ui
                app_state.loop.set_alarm_in(0, lambda loop, data, txt=text: update_ui(txt))

        except socket.error as e:
            print(f"Ошибка соединения: {e}")
            time.sleep(5)
        except Exception as e:
            print(f"Ошибка в receive_msgs: {e}")
            time.sleep(3)

# === Check Undelivered Messages ===
def check_messages_periodically():
    while True:
        if not app_state.username:
            time.sleep(5)
            continue
        messages = get_undelivered_messages(app_state.username)
        for msg in messages:
            sender_username = msg['sender_username']
            if sender_username == app_state.username: continue
            
            # Создаем буфер для пользователя, если нужно
            if sender_username not in app_state.private_buffers:
                app_state.private_buffers[sender_username] = urwid.SimpleListWalker([])
            
            # Добавляем сообщение
            sender_nick = get_nickname(sender_username) or sender_username
            app_state.private_buffers[sender_username].append(
                urwid.Text(('chat_msg', f"[{sender_nick} → Вы]: {msg['message']}")))
            
            # Отмечаем как непрочитанное
            if not hasattr(app_state, 'unread_private'):
                app_state.unread_private = set()
            if sender_username not in app_state.unread_private:
                app_state.unread_private.add(sender_username)
            
            # Обновляем экран, если открыт чат с этим пользователем
            if app_state.mode == 'private' and app_state.current_private == sender_username:
                if hasattr(app_state, 'unread_private'):
                    app_state.unread_private.discard(sender_username)
                app_state.loop.draw_screen()
        time.sleep(1)


# === Global Chat Screen ===
def global_chat_screen():
    if not app_state.username:
        return login_screen()
    
    app_state.mode = 'global'

    # Инициализация состояния для предотвращения дублирования
    if not hasattr(app_state, 'history_loaded'):
        app_state.history_loaded = False

    if app_state.global_log is None:
        app_state.global_log = urwid.ListBox(urwid.SimpleListWalker([]))
        app_state.global_input = urwid.Edit("> ")

    # Загружаем историю сообщений только один раз
    if not app_state.history_loaded:
        try:
            messages = get_global_messages(limit=100)
            for msg in reversed(messages):
                if msg['message_type'] == 'join':
                    color = 'system_join'
                    formatted_msg = msg['message']
                elif msg['message_type'] == 'left':
                    color = 'system_leave'
                    formatted_msg = msg['message']
                elif msg['message_type'] == 'system_message':
                    if '[AUTO-MESSAGE]' in msg['message']:
                        color = 'automessage'
                        formatted_msg = msg['message']
                    else:
                        color = 'system_message'
                        formatted_msg = f"[SERVER]: {msg['message']}"
                elif msg.get('sender_username') == app_state.username:
                    color = 'self_msg'
                    formatted_msg = f"[Вы]: {msg['message']}"
                else:
                    color = 'username'
                    sender_nick = get_nickname(msg['sender_username']) or msg['sender_username']
                    formatted_msg = f"[{sender_nick}]: {msg['message']}"

                app_state.global_log.body.append(urwid.Text((color, formatted_msg)))
            
            if app_state.global_log.body:
                app_state.global_log.set_focus(len(app_state.global_log.body) - 1)

            app_state.history_loaded = True

        except Exception as e:
            app_state.global_log.body.append(
                urwid.Text(('error', f"Ошибка загрузки истории: {str(e)}"))
            )

    # Функция для обновления списка пользователей
    def update_users_list():
        users = get_all_users_with_status()
        online_count = len([u for u in users if u['status'] == 'online'])
        
        user_widgets = [
            urwid.Text(('user_count', f"Онлайн: {online_count}/{len(users)}")),
            urwid.Divider()
        ]
        
        for user in users:
            status_map = {
                'online': ('online', '●'),
                'recently': ('recently', '○'),
                'offline': ('offline', 'x')
            }
            status, symbol = status_map.get(user['status'], ('offline', ' '))
            user_widgets.append(urwid.Text([
                (status, f" {symbol} "),
                ('user_normal', user['nickname'])
            ]))
        
        return urwid.Pile(user_widgets)

    # Функция отправки сообщений
    def send_global():
        msg = app_state.global_input.edit_text.strip()
        if not msg:
            return
        
        try:
            if app_state.sock:
                app_state.sock.send(msg.encode())
            
            store_global_message(app_state.username, msg)
            
            # Добавляем сообщение локально только один раз
            app_state.global_log.body.append(
                urwid.Text(('self_msg', f"[Вы]: {msg}"))
            )
            app_state.global_input.set_edit_text("")
            app_state.global_log.set_focus(len(app_state.global_log.body) - 1)
            
        except Exception as e:
            app_state.global_log.body.append(
                urwid.Text(('error', f"Ошибка отправки: {str(e)}"))
            )
            app_state.global_log.set_focus(len(app_state.global_log.body) - 1)
        
        app_state.loop.draw_screen()

    # Обработка клавиш
    def handle_keys(key):
        if key == 'up':
            current_pos = app_state.global_log.focus_position
            if current_pos > 0:
                app_state.global_log.set_focus(current_pos - 1)
                return True
        elif key == 'down':
            current_pos = app_state.global_log.focus_position
            if current_pos < len(app_state.global_log.body) - 1:
                app_state.global_log.set_focus(current_pos + 1)
                return True
        elif key == 'page up':
            current_pos = app_state.global_log.focus_position
            new_pos = max(0, current_pos - 10)
            app_state.global_log.set_focus(new_pos)
            return True
        elif key == 'page down':
            current_pos = app_state.global_log.focus_position
            new_pos = min(len(app_state.global_log.body) - 1, current_pos + 10)
            app_state.global_log.set_focus(new_pos)
            return True
        elif key == 'home':
            if app_state.global_log.body:
                app_state.global_log.set_focus(0)
            return True
        elif key == 'end':
            if app_state.global_log.body:
                app_state.global_log.set_focus(len(app_state.global_log.body) - 1)
            return True
        elif key == 'enter':
            send_global()
            return True
        elif key in ('f2', 'F2'):
            app_state.loop.widget = private_chat_screen()
            return True
        elif key in ('f3', 'F3'):
            app_state.loop.widget = rules_screen()
            return True
        elif key in ('f4', 'F4'):
            app_state.loop.widget = help_screen()
            return True
        elif key in ('q', 'Q'):
            raise urwid.ExitMainLoop()
        return False

    # Кастомный ListBox с улучшенной навигацией
    class NavigableListBox(urwid.ListBox):
        def keypress(self, size, key):
            if handle_keys(key):
                return None
            return super().keypress(size, key)

    if not isinstance(app_state.global_log, NavigableListBox):
        app_state.global_log = NavigableListBox(app_state.global_log.body)

    # Интерфейс
    users_column = urwid.Pile([
        urwid.Text(('header', "Пользователи")),
        ('weight', 1, update_users_list())
    ])
    
    columns = urwid.Columns([
        ('weight', 3, urwid.LineBox(
            urwid.Frame(
                body=app_state.global_log,
                footer=urwid.Pile([
                    urwid.AttrMap(app_state.global_input, 'editcp'),
                    footer()
                ]),
                focus_part='footer'
            ),
            title="Глобальный чат"
        )),
        ('weight', 1, urwid.LineBox(
            users_column,
            title="Статус"
        ))
    ])

    frame = urwid.Frame(
        header=header(),
        body=columns
    )
    
    app_state.loop.unhandled_input = handle_keys
    return frame


# === Private Chat Screen ===
def private_chat_screen():
    """Экран приватного чата с исправленной навигацией и отправкой"""
    if not app_state.username:
        return login_screen()
    
    app_state.mode = 'private'
    
    # Инициализация структур данных
    if not hasattr(app_state, 'private_buffers'):
        app_state.private_buffers = {}
    if not hasattr(app_state, 'private_log'):
        app_state.private_log = urwid.ListBox(urwid.SimpleListWalker([]))
    if not hasattr(app_state, 'private_input'):
        app_state.private_input = urwid.Edit("> ")
    if not hasattr(app_state, 'unread_private'):
        app_state.unread_private = set()

    # Получение списка пользователей
    try:
        users = get_all_users()
        user_list = []
        for user in users:
            if user['username'] == app_state.username:
                continue
            has_unread = user['username'] in app_state.unread_private
            text = user['nickname'] + (" (✉)" if has_unread else "")
            widget = urwid.AttrMap(
                urwid.Text(text),
                'user_normal',
                'user_focus'
            )
            widget.username = user['username']
            widget.nickname = user['nickname']
            user_list.append(widget)
    except Exception as e:
        print(f"Ошибка получения пользователей: {e}")
        user_list = []

    # Создание виджетов
    walker = urwid.SimpleFocusListWalker(user_list)
    user_listbox = urwid.ListBox(walker)

    chat_box = urwid.LineBox(
        urwid.Frame(
            body=app_state.private_log,
            footer=urwid.AttrMap(app_state.private_input, 'editcp'),
            focus_part='footer'
        ),
        title="Личный чат"
    )

    def select_user():
        """Выбор пользователя для чата"""
        try:
            focus_widget = user_listbox.get_focus()[0]
            if not focus_widget:
                return None

            username = getattr(focus_widget, 'username', None)
            nickname = getattr(focus_widget, 'nickname', None)
            if not username:
                return None

            app_state.current_private = username

            # Загрузка истории
            if username not in app_state.private_buffers:
                app_state.private_buffers[username] = urwid.SimpleListWalker([])
                try:
                    history = get_private_messages_history(
                        app_state.username,
                        username,
                        limit=50
                    )
                    for msg in reversed(history):
                        sender_nick = get_nickname(msg['sender_username']) or msg['sender_username']
                        prefix = "Вы" if msg['sender_username'] == app_state.username else sender_nick
                        app_state.private_buffers[username].append(
                            urwid.Text(('chat_msg', f"[{prefix}]: {msg['message']}")))
                except Exception as e:
                    print(f"Ошибка загрузки истории: {e}")

            app_state.private_log.body = app_state.private_buffers[username]
            if app_state.private_log.body:
                app_state.private_log.set_focus(len(app_state.private_log.body) - 1)

            # Обновление статуса
            if username in app_state.unread_private:
                app_state.unread_private.remove(username)
                for widget in walker:
                    if getattr(widget, 'username', None) == username:
                        widget.original_widget.set_text(widget.nickname)
                        break

            chat_box.set_title(f"Личный чат с {nickname}")
            return nickname
        except Exception as e:
            print(f"Ошибка выбора пользователя: {e}")
            return None

    def delete_current_chat():
        """Очистить историю текущего выбранного чата"""
        if not app_state.current_private:
            app_state.private_log.body.append(
                urwid.Text(('error', "Нет выбранного чата для очистки")))
            app_state.private_log.set_focus(len(app_state.private_log.body) - 1)
            return False
        
        try:
            username_to_delete = app_state.current_private
            
            # Удаляем из базы данных
            success = delete_chat_history(app_state.username, username_to_delete)
            if not success:
                app_state.private_log.body.append(
                    urwid.Text(('error', "Ошибка удаления истории из базы данных")))
                app_state.private_log.set_focus(len(app_state.private_log.body) - 1)
                return False
            
            # Очищаем локальный буфер сообщений (но не удаляем сам чат)
            if username_to_delete in app_state.private_buffers:
                app_state.private_buffers[username_to_delete] = urwid.SimpleListWalker([])
            
            # Обновляем отображение чата
            app_state.private_log.body = app_state.private_buffers[username_to_delete]
            chat_box.set_title(f"Личный чат с {get_nickname(username_to_delete) or username_to_delete}")
            
            # Добавляем сообщение об очистке
            app_state.private_log.body.append(
                urwid.Text(('success', f"История чата с {username_to_delete} полностью очищена")))
            app_state.private_log.set_focus(len(app_state.private_log.body) - 1)
            
            return True
            
        except Exception as e:
            app_state.private_log.body.append(
                urwid.Text(('error', f"Ошибка очистки чата: {str(e)}")))
            app_state.private_log.set_focus(len(app_state.private_log.body) - 1)
            return False

    # Автовыбор первого пользователя
    if user_list:
        try:
            user_listbox.set_focus(0)
            select_user()
        except Exception as e:
            print(f"Ошибка автовыбора: {e}")

    # Функция отправки сообщения
    def send_private_message():
        try:
            if not app_state.current_private:
                app_state.private_log.body.append(
                    urwid.Text(('error', "Выберите пользователя для отправки сообщения")))
                app_state.private_log.set_focus(len(app_state.private_log.body) - 1)
                return False
                
            msg = app_state.private_input.get_edit_text().strip()
            if not msg:
                return False
                
            if app_state.sock:
                app_state.sock.send(f"PRIVATE:{app_state.current_private}:{msg}".encode())
            
            store_private_message(app_state.username, app_state.current_private, msg)
            
            if app_state.current_private not in app_state.private_buffers:
                app_state.private_buffers[app_state.current_private] = urwid.SimpleListWalker([])
            
            app_state.private_buffers[app_state.current_private].append(
                urwid.Text(('self_msg', f"[Вы]: {msg}")))
            
            app_state.private_input.set_edit_text("")
            app_state.private_log.body = app_state.private_buffers[app_state.current_private]
            app_state.private_log.set_focus(len(app_state.private_log.body) - 1)
            
            return True
        except Exception as e:
            app_state.private_log.body.append(
                urwid.Text(('error', f"Ошибка отправки: {str(e)}")))
            app_state.private_log.set_focus(len(app_state.private_log.body) - 1)
            return False

    # Обработка клавиш
    def handle_keys(key):
        """Обработчик клавиш с исправленной навигацией"""
        try:
            # Навигация
            if key == 'left':
                frame.set_focus('body')
                columns.set_focus(0)
            elif key == 'right':
                frame.set_focus('body')
                columns.set_focus(1)
                frame.set_focus('footer')
            elif key == 'up':
                if columns.focus_position == 0:
                    current_pos = user_listbox.focus_position
                    if current_pos > 0:
                        user_listbox.set_focus(current_pos - 1)
                        select_user()
            elif key == 'down':
                if columns.focus_position == 0:
                    current_pos = user_listbox.focus_position
                    if current_pos < len(walker) - 1:
                        user_listbox.set_focus(current_pos + 1)
                        select_user()
            
            # Функциональные клавиши
            elif key in ('f1', 'F1'):
                app_state.loop.widget = global_chat_screen()
            elif key in ('f2', 'F2'):
                pass  # Уже в приватном чате
            elif key in ('f3', 'F3'):
                app_state.loop.widget = rules_screen()
            elif key in ('f4', 'F4'):
                app_state.loop.widget = help_screen()
            elif key in ('f9', 'F9'):
                delete_current_chat()
            elif key == 'enter':
                if frame.focus_part == 'footer' or (frame.focus_part == 'body' and columns.focus_position == 1):
                    if send_private_message():
                        app_state.loop.draw_screen()
            elif key in ('q', 'Q'):
                raise urwid.ExitMainLoop()
        except Exception as e:
            print(f"Ошибка обработки клавиши: {e}")

    # Сборка интерфейса
    columns = urwid.Columns([
        ('weight', 1, urwid.LineBox(user_listbox, title="Пользователи")),
        ('weight', 3, chat_box)
    ])

    frame = urwid.Frame(
        header=header(),
        body=columns,
        footer=urwid.AttrMap(
            urwid.Text("F1: Общий чат | F3: Правила | F4: Справочник | F9: Удалить чат | ↑↓ Выбор | ←→ Навигация", align='center'),
            'footer'
        )
    )

    # Сохраняем ссылки на виджеты
    app_state.user_listbox = user_listbox
    app_state.current_frame = frame
    
    app_state.loop.unhandled_input = handle_keys
    return frame

# === Rules Screen ===
def rules_screen():
    # Список правил с подсветкой
    rules = [
        [
            ('system_message', "1. "),
            ('chat_msg', "Незнание правил "),
            ('error', "не освобождает от ответственности"),
            ('chat_msg', ";")
        ],
        [
            ('system_message', "2. "),
            ('error', "Оскорбительное поведение "),
            ('system_leave', "запрещено")
        ],
        [
            ('system_message', "3. "),
            ('error', "Спам/Флуд "),
            ('system_leave', "в чате запрещен")
        ],
        [
            ('system_message', "4. "),
            ('error', "Действия маниакального характера "),
            ('system_leave', "запрещены")
        ],
        [
            ('system_message', "5. "),
            ('error', "Действия насильственного характера "),
            ('system_leave', "запрещены"),
            ('chat_msg', ", если: "),
            ('chat_msg', "1. в глобальном чате, 2. человек в ЛС против")
        ],
        [
            ('system_message', "6. "),
            ('success', "Администратор "),
            ('chat_msg', "вправе "),
            ('system_leave', "заблокировать нарушителей")
        ]
    ]

    # Генерация urwid.Text с выравниванием по центру
    text_widgets = [
        urwid.Text(markup, align='center') for markup in rules
    ]

    # Объединяем в вертикальный список
    pile = urwid.Pile(text_widgets)

    bordered = urwid.LineBox(
        urwid.Filler(pile, valign='top'),
        title=" Правила поведения ",
        title_align='center'
    )

    frame = urwid.Frame(
        header=header(),
        body=bordered,
        footer=footer()
    )

    def handle_keys(key):
        if key in ('f1', 'F1'):
            app_state.loop.widget = global_chat_screen()
        elif key in ('f2', 'F2'):
            app_state.loop.widget = private_chat_screen()
        elif key in ('f3', 'F3'):
            pass  # уже здесь
        elif key in ('f4', 'F4'):
            app_state.loop.widget = help_screen()
        elif key in ('q', 'Q'):
            raise urwid.ExitMainLoop()

    app_state.loop.unhandled_input = handle_keys
    return frame


# === Help Screen ===
def help_screen():
    help_lines = [
        ('system_message', "Горячие Клавиши:\n"),
        ('online', "F1"), ('chat_msg', "   – "), ('chat_msg', "Переключиться в общий чат\n"),
        ('online', "F2"), ('chat_msg', "   – "), ('chat_msg', "Переключиться в личный чат\n"),
        ('online', "F3"), ('chat_msg', "   – "), ('chat_msg', "Просмотреть правила чата\n"),
        ('online', "F4"), ('chat_msg', "   – "), ('chat_msg', "Открыть справку (этот экран)\n"),
        ('online', "Enter"), ('chat_msg', "  – "), ('chat_msg', "Отправить сообщение\n"),
        ('online', "Q"), ('chat_msg', "    – "), ('chat_msg', "Выйти из приложения\n\n"),

        ('system_message', "В личном чате:\n"),
        ('online', "F9"), ('chat_msg', "   – "), ('chat_msg', "Удалить историю переписки (в личном чате)\n"),
        ('online', "← / →"), ('chat_msg', "  – "), ('chat_msg', "Переключение между списком пользователей и чатом\n"),
        ('online', "↑ / ↓"), ('chat_msg', "  - "), ('chat_msg', "Листание пользователя или листание чатом\n\n"),

        ("online", "TerminalChat"), ("chat_msg", f" {version} версия\n\n"),

        ("chat_msg", "Создатель: "), ("user_count", CREATOR),
        ("chat_msg", "\nСсылка: "), ("user_count", URL_CREATOR)
    ]

    # Отображение всех строк как отдельных элементов с выравниванием
    lines = []
    current_line = []
    for item in help_lines:
        if isinstance(item, tuple):
            current_line.append(item)
        elif item.endswith('\n'):
            lines.append(urwid.Text(current_line, align='left'))
            current_line = []
    if current_line:
        lines.append(urwid.Text(current_line, align='left'))

    listbox = urwid.ListBox(urwid.SimpleListWalker(lines))

    bordered = urwid.LineBox(
        urwid.Padding(listbox, left=2, right=2),
        title=" Справочник ",
        title_align='center'
    )

    frame = urwid.Frame(
        header=header(),
        body=bordered,
        footer=footer()
    )

    def handle_keys(key):
        if key in ('f1', 'F1'):
            app_state.loop.widget = global_chat_screen()
        elif key in ('f2', 'F2'):
            app_state.loop.widget = private_chat_screen()
        elif key in ('f3', 'F3'):
            app_state.loop.widget = rules_screen()
        elif key in ('f4', 'F4'):
            pass  # уже в справке
        elif key in ('q', 'Q'):
            raise urwid.ExitMainLoop()
        elif key == 'f9':
            app_state.loop.widget = private_chat_screen()

    app_state.loop.unhandled_input = handle_keys
    return frame
