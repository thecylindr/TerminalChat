import sys
import subprocess
from database import db

def run_server():
    subprocess.run(["python3", "-m", "server.main"])

def run_client():
    subprocess.run(["python3", "-m", "client.main"])

if __name__ == "__main__":
    db.init_database()
    if len(sys.argv) < 2:
        print("Usage: python main.py [server|client]"
        "Пример: python main.py [server|client]")
    elif sys.argv[1].lower() in ("server", "host", "сервер"):
        run_server()
    elif sys.argv[1].lower() in ("client", "клиент"):
        run_client()
    else:
        print("Unknown command:", sys.argv[1])
