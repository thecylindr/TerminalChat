import socket
from cfg import SERVER_HOST, SERVER_PORT

def connect_to_chat(nickname):
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.connect((SERVER_HOST, SERVER_PORT))
        sock.send(f"{nickname}".encode())
        return sock
    except Exception as e:
        print(f"[SYSTEM] Ошибка подключения: {e}")
        return None