import urwid
from cfg import version, location
from client.state import app_state 
from database.db import  get_online_users, get_all_users


palette = [
    # Цвета для сервера
    ('server_msg', 'light red,bold', ''),
    ('user_msg', 'light green', ''),
    ('private_msg', 'light magenta', ''),

    # Основные элементы интерфейса
    ('header', 'white', 'light blue'),
    ('footer', 'white', 'dark blue'),
    
    # Сообщения
    ('system_message', 'light blue', ''),     # Системные сообщения
    ('chat_msg', 'white', ''),               # Обычные сообщения
    ('self_msg', 'light gray', ''),          # Собственные сообщения
    ('error', 'light red', ''),              # Сообщения об ошибках
    ('success', 'dark green', ''),           # Успешные операции
    
    # Статусы пользователей
    ('online', 'dark green', ''),            # Онлайн
    ('recently', 'brown', ''),               # Был недавно (заменяем yellow на brown)
    ('offline', 'dark gray', ''),            # Оффлайн
    
    # Элементы ввода
    ('editcp', 'black', 'light gray'),
    ('login_edit', 'black', 'light gray'),
    
    # Кнопки
    ('login_button', 'white', 'dark blue'),
    ('login_button_focus', 'white', 'light blue'),
    
    # Списки пользователей
    ('user_normal', 'white', 'black'),
    ('user_focus', 'black', 'light gray'),
    ('selected_user', 'black', 'light cyan'),

    # Системные сообщения
    ('system_join', 'light green', ''),    # Зеленый для подключения
    ('system_leave', 'light red', ''),     # Красный для отключения
    ('automessage', 'yellow,bold', ''),  # Для авто-сообщений
    
    # Специальные
    ('reversed', 'standout', ''),
    ('user_count', 'light blue', ''),
    ('login_label', 'white', '')
]


def header():
    online_users = len(get_online_users())
    total_users = len(get_all_users())
    return urwid.Text(
        ('header', f"TerminalChat {version} | Локация: {location} | Онлайн: {online_users}/{total_users}"),
        align='center'
    )


def format_user_status(user):
    """Форматирует пользователя со статусом"""
    status_map = {
        'online': ('online', '●'),
        'recently': ('recently', '○'),
        'offline': ('offline', 'x')
    }
    status, symbol = status_map.get(user['status'], ('offline', ' '))
    return urwid.Text(
        [
            (status, f" {symbol} "),
            ('user_normal', f"{user['nickname']} ({user['username']})")
        ]
    )

def footer(text=""):
    unread_count = len(getattr(app_state, 'unread_private', []))
    count_text = f" ({unread_count} sms)" if unread_count else ""

    footer_text = f"F2: Личный чат{count_text} | F3: Правила | F4: Справочник | Q: Выход"
    return urwid.AttrMap(urwid.Text(footer_text, align='center'), 'footer')