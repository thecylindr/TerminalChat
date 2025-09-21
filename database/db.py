import psycopg2
from psycopg2.extras import RealDictCursor
from cryptography.fernet import Fernet
import bcrypt
import cfg
from datetime import datetime, timedelta

fernet = Fernet(cfg.ENCRYPTION_KEY)

def get_db_connection():
    """Устанавливает соединение с базой данных"""
    return psycopg2.connect(
        dbname=cfg.DB_NAME,
        user=cfg.DB_USER,
        password=cfg.DB_PASSWORD,
        host=cfg.DB_HOST,
        port=cfg.DB_PORT
    )

def init_database():
    """Инициализирует все таблицы и колонки базы данных"""
    conn = get_db_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                # Таблица пользователей
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS users (
                        id SERIAL PRIMARY KEY,
                        username VARCHAR(50) UNIQUE NOT NULL,
                        password_hash TEXT NOT NULL,
                        nickname VARCHAR(50) NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        is_online BOOLEAN DEFAULT FALSE,
                        last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """)

                # Создаём системного пользователя SERVER
                cur.execute("""
                    INSERT INTO users (username, password_hash, nickname, is_online)
                    VALUES ('SERVER', '', 'SERVER', FALSE)
                    ON CONFLICT (username) DO NOTHING
                """)

                # Таблица глобальных сообщений (с обновлённым foreign key)
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS global_messages (
                        id SERIAL PRIMARY KEY,
                        sender_username VARCHAR(50) NOT NULL DEFAULT 'SERVER',
                        message TEXT NOT NULL,
                        message_type VARCHAR(20) DEFAULT 'user_message',
                        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (sender_username) REFERENCES users(username)
                    )
                """)

                # Таблица приватных сообщений
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS private_messages (
                        id SERIAL PRIMARY KEY,
                        sender_username VARCHAR(50) NOT NULL,
                        recipient_username VARCHAR(50) NOT NULL,
                        message TEXT NOT NULL,
                        sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        is_delivered BOOLEAN DEFAULT FALSE,
                        FOREIGN KEY (sender_username) REFERENCES users(username),
                        FOREIGN KEY (recipient_username) REFERENCES users(username)
                    )
                """)

                # Индексы для ускорения поиска
                cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_private_messages 
                    ON private_messages(sender_username, recipient_username)
                """)
                cur.execute("""
                    CREATE INDEX IF NOT EXISTS idx_global_messages_timestamp 
                    ON global_messages(timestamp)
                """)
    finally:
        conn.close()

def register_user(username, password, nickname, ip):
    """Регистрирует нового пользователя"""
    conn = get_db_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1 FROM users WHERE username=%s", (username,))
                if cur.fetchone():
                    return False, "Пользователь уже существует."

                password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
                cur.execute(
                    "INSERT INTO users (username, password_hash, nickname, ip_address) VALUES (%s, %s, %s, %s)",
                    (username, password_hash, nickname, ip)
                )
        return True, f"Успешно зарегистрирован как {nickname}"
    except Exception as e:
        return False, f"Ошибка регистрации: {e}"
    finally:
        conn.close()

def authenticate_user(username, password):
    """Аутентифицирует пользователя"""
    conn = get_db_connection()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("SELECT * FROM users WHERE username=%s", (username,))
                user = cur.fetchone()
                if not user:
                    return False, "Пользователь не найден."
                if bcrypt.checkpw(password.encode('utf-8'), user['password_hash'].encode('utf-8')):
                    cur.execute("""
                        UPDATE users 
                        SET is_online = TRUE, 
                            last_seen = CURRENT_TIMESTAMP 
                        WHERE username = %s
                    """, (username,))
                    return True, user['nickname']
                return False, "Неверный пароль."
    finally:
        conn.close()


def update_user_online_status(username, is_online):
    """Обновляет онлайн-статус пользователя"""
    conn = get_db_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE users 
                    SET is_online = %s, 
                        last_seen = CURRENT_TIMESTAMP 
                    WHERE username = %s
                """, (is_online, username))
        return True
    except Exception as e:
        print(f"Ошибка обновления статуса: {e}")
        return False
    finally:
        conn.close()

def get_online_users():
    """Возвращает список онлайн-пользователей"""
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT username, nickname 
                FROM users 
                WHERE is_online = TRUE AND username != 'SERVER'
                ORDER BY nickname
            """)
            return cur.fetchall()
    finally:
        conn.close()

def get_all_users():
    """Возвращает список всех пользователей"""
    conn = get_db_connection()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT username, nickname, ip_address 
                    FROM users 
                    WHERE username != 'SERVER'
                """)
                return cur.fetchall()
    finally:
        conn.close()

def get_all_users_with_status():
    """Возвращает всех пользователей с их статусом"""
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT username, nickname, is_online,
                       CASE 
                           WHEN is_online THEN 'online'
                           WHEN last_seen > NOW() - INTERVAL '5 minutes' THEN 'recently'
                           ELSE 'offline'
                       END AS status
                FROM users
                WHERE username != 'SERVER'
                ORDER BY is_online DESC, nickname
            """)
            return cur.fetchall()
    finally:
        conn.close()

def get_nickname(username):
    """Возвращает никнейм пользователя по username"""
    conn = get_db_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute("SELECT nickname FROM users WHERE username = %s", (username,))
                result = cur.fetchone()
                return result[0] if result else None
    finally:
        conn.close()

def store_private_message(sender, recipient, message):
    """Сохраняет приватное сообщение"""
    conn = get_db_connection()
    try:
        encrypted_message = fernet.encrypt(message.encode('utf-8'))
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    """INSERT INTO private_messages 
                    (sender_username, recipient_username, message) 
                    VALUES (%s, %s, %s)""",
                    (sender, recipient, encrypted_message.decode('utf-8'))
                )
        return True
    except Exception as e:
        print(f"Ошибка сохранения приватного сообщения: {e}")
        return False
    finally:
        conn.close()

def get_undelivered_messages(recipient):
    """Получает непрочитанные сообщения"""
    conn = get_db_connection()
    try:
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute("""
                    SELECT * FROM private_messages 
                    WHERE recipient_username = %s AND is_delivered = FALSE
                    ORDER BY sent_at
                """, (recipient,))
                messages = cur.fetchall()

                for msg in messages:
                    try:
                        msg['message'] = fernet.decrypt(msg['message'].encode('utf-8')).decode('utf-8')
                    except Exception:
                        msg['message'] = "[Ошибка расшифровки]"

                if messages:
                    ids = [str(msg['id']) for msg in messages]
                    cur.execute(f"""
                        UPDATE private_messages 
                        SET is_delivered = TRUE 
                        WHERE id IN ({','.join(ids)})
                    """)
                
                return messages
    finally:
        conn.close()

def get_private_messages_history(user1, user2, limit=50):
    """Получает историю переписки"""
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT sender_username, recipient_username, message, sent_at
                FROM private_messages 
                WHERE (sender_username = %s AND recipient_username = %s)
                   OR (sender_username = %s AND recipient_username = %s)
                ORDER BY sent_at DESC
                LIMIT %s
            """, (user1, user2, user2, user1, limit))
            messages = cur.fetchall()
            for msg in messages:
                try:
                    msg['message'] = fernet.decrypt(msg['message'].encode('utf-8')).decode('utf-8')
                except Exception:
                    msg['message'] = "[Ошибка расшифровки]"
            return messages
    finally:
        conn.close()

def delete_chat_history(user1, user2):
    """Удаляет историю переписки"""
    conn = get_db_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute("""
                    DELETE FROM private_messages 
                    WHERE (sender_username = %s AND recipient_username = %s)
                       OR (sender_username = %s AND recipient_username = %s)
                """, (user1, user2, user2, user1))
        return True
    except Exception as e:
        print(f"Ошибка удаления истории: {e}")
        return False
    finally:
        conn.close()

def store_global_message(sender, message, message_type='user_message'):
    """Сохраняет глобальное сообщение с проверкой отправителя"""
    conn = get_db_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                # Проверяем существование отправителя
                if sender != 'SERVER':
                    cur.execute("SELECT 1 FROM users WHERE username = %s", (sender,))
                    if not cur.fetchone():
                        sender = 'SERVER'  # Если пользователь не существует

                # Проверяем дубликаты
                cur.execute("""
                    SELECT 1 FROM global_messages 
                    WHERE sender_username = %s AND message = %s 
                    AND timestamp > NOW() - INTERVAL '1 second'
                """, (sender, message))
                if cur.fetchone():
                    return False  # Не сохраняем дубликаты

                cur.execute(
                    """INSERT INTO global_messages 
                    (sender_username, message, message_type) 
                    VALUES (%s, %s, %s)""",
                    (sender, message, message_type)
                )
        return True
    except Exception as e:
        print(f"Ошибка сохранения глобального сообщения: {e}")
        return False
    finally:
        conn.close()

def get_global_messages(limit=50):
    """Получает глобальные сообщения"""
    conn = get_db_connection()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT 
                    sender_username, 
                    message, 
                    timestamp, 
                    message_type,
                    CASE 
                        WHEN message_type = 'join' THEN 'system_join'
                        WHEN message_type = 'left' THEN 'system_leave'
                        WHEN message_type = 'system_message' THEN 'system_message'
                        ELSE 'user_message'
                    END AS message_style
                FROM global_messages 
                ORDER BY timestamp DESC
                LIMIT %s
            """, (limit,))
            return cur.fetchall()
    finally:
        conn.close()

def get_all_usernames():
    """Возвращает все имена пользователей"""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT username FROM users WHERE username != 'SERVER'")
            return [row[0] for row in cur.fetchall()]
    finally:
        conn.close()