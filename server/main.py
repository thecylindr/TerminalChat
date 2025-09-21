import socket
import threading
import urwid
import sys
import os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from cfg import SERVER_HOST, SERVER_PORT, version
from phrases import phrases_join, phrases_left
from database.db import store_global_message, get_nickname
from client.views import palette

import random
from threading import Timer

clients = []
client_info = {}
username_to_socket = {}
nickname_to_username = {}
username_to_nickname = {}
messages = []
banned_names = set()

edit = None
footer_text = None
list_box = None
loop = None


def broadcast(msg, sender_sock=None):
    for client in clients:
        if client != sender_sock:
            try:
                client.send(msg.encode())
            except:
                pass

def send_private(target_username, msg):
    if target_username in username_to_socket:
        try:
            username_to_socket[target_username].send(msg.encode())
        except:
            pass

def kick_user(nickname):
    if nickname in nickname_to_username:
        username = nickname_to_username[nickname]
        client_sock = username_to_socket.get(username)
        if client_sock:
            try:
                client_sock.send("Вы были отключены администратором.".encode())
                client_sock.close()
            except:
                pass
            if client_sock in clients:
                clients.remove(client_sock)
            client_info.pop(client_sock, None)
            username_to_socket.pop(username, None)
            nickname_to_username.pop(nickname, None)
            username_to_nickname.pop(username, None)
            
            # Сохраняем сообщение о кике в БД
            leave_msg = f"[{nickname}] был кикнут"
            store_global_message('SERVER', leave_msg, 'left')
            
            messages.append(leave_msg)
            list_box.body.append(urwid.Text(('server_msg', leave_msg)))
            loop.draw_screen()
            broadcast(leave_msg)
            return True
    return False

def send_auto_message():
    if messages:  # Если есть активность в чате
        if random.randint(0, 9) == 0:  # 1/10 chance
            auto_messages = [
                "Не забывайте соблюдать правила чата!",
                "Здесь не должен быть беспорядок.",
                "Администраторы следят за порядком. Нет, честное слово.",
                "Пишите сообщения в соответствующие чаты.",
                "Здесь есть личные чаты, представьте себе!",
                "Ваши сообщения здесь - шифруются в приватных чатах.",
                "Неугомонные пользователи - могут получить блокировку.",
                "TerminalChat - ваши новые возможности. На этот раз, правда :)",
                "Данная программа - создана для малых групп.",
            ]
            msg = f"[AUTO-MESSAGE] {random.choice(auto_messages)}"
            store_global_message('SERVER', msg, 'system_message')
            broadcast(msg)
    Timer(60, send_auto_message).start()  # Проверяем каждую минуту

# В функции main() после запуска сервера:
send_auto_message()

def handle_client(client_sock, addr):
    username = None
    nickname = None
    try:
        first_msg = client_sock.recv(1024).decode().strip()
        if first_msg.startswith("SERVER:"):
            parts = first_msg[len("SERVER:"):].split(":", 1)
            if len(parts) == 2:
                username, nickname = parts[0].strip(), parts[1].strip()
            else:
                username = f"user_{addr[0]}_{addr[1]}"
                nickname = first_msg[len("SERVER:"):].strip()
        else:
            username = f"user_{addr[0]}_{addr[1]}"
            nickname = first_msg

        if nickname in banned_names:
            client_sock.send("Вы забанены на сервере.".encode())
            client_sock.close()
            return

        # Получаем точный username из базы данных по nickname
        db_username = get_nickname(nickname)
        if db_username:
            username = db_username  # Используем username из базы данных

        # Сохраняем информацию о клиенте
        client_info[client_sock] = {"username": username, "nickname": nickname}
        username_to_socket[username] = client_sock
        nickname_to_username[nickname] = username
        username_to_nickname[username] = nickname

        # Сохраняем сообщение о входе
        join_msg = f"[SYSTEM] {nickname} {random.choice(phrases_join)}."
        store_global_message(None, join_msg, 'join')

        messages.append(join_msg)
        list_box.body.append(urwid.Text(('system_join', join_msg)))
        loop.draw_screen()
        broadcast(join_msg)

        while True:
            msg = client_sock.recv(1024).decode()
            if not msg:
                break

            if msg.startswith("PRIVATE:"):
                try:
                    parts = msg.split(':', 4)
                    if len(parts) < 5:
                        error_msg = f"Неверный формат приватного сообщения: {msg}"
                        list_box.body.append(urwid.Text(('server_msg', error_msg)))
                        loop.draw_screen()
                        continue
                    
                    _, target_username, sender_username, sender_nick, msg_content = parts
                    
                    if target_username in username_to_socket:
                        private_msg = f"PRIVATE:{sender_username}:{sender_nick}:{msg_content}"
                        username_to_socket[target_username].send(private_msg.encode())
                        
                        target_nick = username_to_nickname.get(target_username, target_username)
                        private_log = f"[{sender_nick} -> {target_nick}]: {msg_content}"
                        messages.append(private_log)
                        list_box.body.append(urwid.Text(('private_msg', private_log)))
                        loop.draw_screen()
                    else:
                        error_msg = f"PRIVATE:{sender_username}:SERVER:Пользователь {target_username} не найден"
                        client_sock.send(error_msg.encode())
                except Exception as e:
                    error_msg = f"Ошибка обработки приватного сообщения: {e}"
                    list_box.body.append(urwid.Text(('server_msg', error_msg)))
                    loop.draw_screen()
            else:
                full_msg = f"[{nickname}]: {msg.strip()}"
                messages.append(full_msg)
                list_box.body.append(urwid.Text(('user_msg', full_msg)))
                loop.draw_screen()
                broadcast(full_msg, sender_sock=client_sock)

    except Exception as e:
        error_msg = f"Ошибка в клиенте {addr}: {e}"
        list_box.body.append(urwid.Text(('server_msg', error_msg)))
        loop.draw_screen()

    finally:
        if client_sock in clients:
            clients.remove(client_sock)

        info = client_info.pop(client_sock, {})

        # Получаем username из client_info или локальной переменной
        user_to_update = info.get("username", username)
        
        # Получаем nickname из client_info или локальной переменной
        nick_to_remove = info.get("nickname", nickname)

        if user_to_update in username_to_socket:
            username_to_socket.pop(user_to_update, None)
        if nick_to_remove in nickname_to_username:
            nickname_to_username.pop(nick_to_remove, None)
        if user_to_update in username_to_nickname:
            username_to_nickname.pop(user_to_update, None)

        leave_msg = f"[SYSTEM] {nick_to_remove} {random.choice(phrases_left)}."
        store_global_message('SERVER', leave_msg, 'left')

        list_box.body.append(urwid.Text(('system_leave', leave_msg)))
        loop.draw_screen()
        broadcast(leave_msg)
        client_sock.close()

def accept_clients(server_sock):
    while True:
        client_sock, addr = server_sock.accept()
        clients.append(client_sock)
        threading.Thread(target=handle_client, args=(client_sock, addr), daemon=True).start()

def handle_input(key):
    global edit
    if key == 'enter':
        msg = edit.edit_text.strip()
        if msg:
            if msg.startswith("/kick "):
                nickname = msg[len("/kick "):].strip()
                if kick_user(nickname):
                    footer_text.set_text(f"Пользователь {nickname} кикнут.")
                else:
                    footer_text.set_text(f"Пользователь {nickname} не найден.")
            elif msg.startswith("/ban "):
                nickname = msg[len("/ban "):].strip()
                banned_names.add(nickname)
                if kick_user(nickname):
                    footer_text.set_text(f"Пользователь {nickname} забанен и кикнут.")
                else:
                    footer_text.set_text(f"Пользователь {nickname} не найден.")
            elif msg.startswith("/unban "):
                nickname = msg[len("/unban "):].strip()
                if nickname in banned_names:
                    banned_names.remove(nickname)
                    footer_text.set_text(f"Пользователь {nickname} разбанен.")
                else:
                    footer_text.set_text(f"Пользователь {nickname} не был в бан-листе.")
            else:
                full_msg = f"[SERVER]: {msg}"
                store_global_message('SERVER', msg, 'system_message')
                messages.append(full_msg)
                list_box.body.append(urwid.Text(('server_msg', full_msg)))
                broadcast(full_msg)
            edit.set_edit_text("")
            loop.draw_screen()
    elif key == 'f1':
        footer_text.set_text("F1: Help | F3: Sessions | Enter: Send Message | /kick <nick> | /ban <nick> | /unban <nick>")
    elif key == 'f2':
        footer_text.set_text("Сервер слушает клиентов...")
    elif key == 'f3':
        user_list = "\n".join([f"- {info['nickname']} ({info['username']})" 
                             for info in client_info.values()])
        msg = f"Подключенные пользователи:\n{user_list}" if user_list else "Нет подключенных пользователей"
        list_box.body.append(urwid.Text(('server_msg', msg)))
        loop.draw_screen()

def main():
    global edit, footer_text, list_box, loop

    server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_sock.bind((SERVER_HOST, SERVER_PORT))
    server_sock.listen(5)

    threading.Thread(target=accept_clients, args=(server_sock,), daemon=True).start()

    edit = urwid.Edit("> ")
    footer_text = urwid.Text(('footer', "F1: Help | F3: Sessions | Enter: Send Message"))
    footer = urwid.Pile([edit, footer_text])
    footer.focus_position = 0

    list_box = urwid.ListBox(urwid.SimpleListWalker([
        urwid.Text(('header', "Сервер запущен... Ждём подключения."))
    ]))

    frame = urwid.Frame(
        header=urwid.Text(('header', f" TerminalChat Server {version}")),
        body=list_box,
        footer=footer,
        focus_part='footer'
    )

    loop = urwid.MainLoop(frame, palette=palette, unhandled_input=handle_input)
    loop.run()

if __name__ == "__main__":
    main()