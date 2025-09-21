class AppState:
    def __init__(self):
        # Основные данные пользователя
        self.username = None
        self.nickname = None
        self.mode = 'login'  # Текущий режим: login, global, private
        
        # Компоненты интерфейса
        self.loop = None          # Главный цикл Urwid
        self.global_log = None     # Лог глобального чата (ListBox)
        self.global_input = None   # Поле ввода глобального чата (Edit)
        
        # Приватные чаты
        self.current_private = None       # Текущий собеседник (username)
        self.private_buffers = {}         # Буферы сообщений {username: SimpleListWalker}
        self.unread_private = set()       # Непрочитанные чаты
        
        # Сетевое соединение
        self.sock = None           # Сокет соединения с сервером
        
        # Флаги состояния
        self.chat_listener_started = False
        self.message_checker_started = False

app_state = AppState()