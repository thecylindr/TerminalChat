[![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Psycopg2](https://img.shields.io/badge/Psycopg2-2.9.10-336791?logo=postgresql&logoColor=white)](https://www.psycopg.org/)
[![Urwid](https://img.shields.io/badge/Urwid-3.0.2-ff69b4)](http://urwid.org/)
[![bcrypt](https://img.shields.io/badge/bcrypt-4.3.0-yellow)](https://github.com/pyca/bcrypt/)
[![cryptography](https://img.shields.io/badge/cryptography-45.0.4-blue)](https://cryptography.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)


📄 **TerminalChat** создан для общения с людьми по SSH протоколу. Сосредоточен он лишь на малое общество/компанию людей, которые могут доверять друг другу, но не для больших целей. Для больших целей - вы можете использовать свою версию по своему желанию. Подключение к данному приложению используется по SSH, рекомендуется его настроить ради безопасности и написать авто-скрипт подключения к TerminalChat __(TC)__.

⚠️ **Предварительные требования**

Перед началом работы убедитесь, что на вашей системе установлены:
- Python 3.13 (Официальный сайт)
- PostgreSQL (Официальный сайт)
- SSH-клиент (обычно предустановлен в Linux/macOS; для Windows - OpenSSH)

🔐 **Настройка SSH-безопасности**

**ВНИМАНИЕ**: Правильная настройка SSH критически важна для безопасности вашего сервера.

Используйте ключи вместо паролей:
- На клиентской машине сгенерируйте SSH-ключ: ssh-keygen -t ed25519
- Скопируйте публичный ключ на сервер: ssh-copy-id user@your_server_ip
- На сервере отключите аутентификацию по паролю в файле /etc/ssh/sshd_config:
   ```
   PasswordAuthentication no
   PermitRootLogin no
   ```
- Сделайте автоматическую активацию скрипта подключения 
    ```
    cd <путь к проекту>
    source myenv/bin/activate
    python3.13 main.py client
    ```
Измените стандартный порт (опционально, но рекомендуется):
- На сервере в /etc/ssh/sshd_config измените Port 22 на другой (например, Port 2222).
- Не забудьте открыть новый порт в файрволе (например, sudo ufw allow 2222/tcp).

Используйте **Fail2Ban**: Установите и настройте Fail2Ban для блокировки IP-адресов с подозрительной активностью.

---

## 🛠 **Установка и запуск (Разработка)**

1. **Клонируйте репозиторий и перейдите в его директорию**:
    ```
    git clone <ссылка репозитория>
    cd <путь к проекту>
    ```

2. **Создание виртуального окружения (venv)**
  - Windows:
    ```
    python -m venv venv
    Linux/macOS:
    ```
  - Linux:
    ```
    python3 -m venv venv
    ```

3. **Активация виртуального окружения**
  - Windows (CMD/PowerShell):
    ```
    .\venv\Scripts\activate
    ```
  - Linux/macOS:
    ```
    bash
    source ./venv/bin/activate
    ```

4. **Установка зависимостей из requirements.txt**

- Убедитесь, что виртуальное окружение активировано, и выполните:
    ```
    pip install -r requirements.txt
    ```

5. **Создание .env файла для работы программы:**
    ```
    HOST = 127.0.0.1
    PORT = 9745
    SIZE_SOCKET = 1024

    BOOL_JOIN_LEAVE = True

    # Информация о пользователе БД postgres
    DB_NAME="db_name"
    DB_USER="db_user"
    DB_PASSWORD="db_password"
    DB_HOST=127.0.0.1
    DB_PORT=5432

    # Версия TerminalChat
    VERSION=0.1.6.7

    # Данные о пользователе
    URL_CREATOR='https://gitflic.ru/user/cylindr'
    CREATOR='Цилиндр'
    LOCATION='Москва'

    # Сколько аккаунтов можно будет создать подключаясь на TerminalChat
    ACCOUNT_LIMIT=1
    ```

6. **Запуск приложения**

- Приложение состоит из двух частей: сервера и клиента. Их нужно запускать в правильном порядке.

6.1 **🖥 Запуск Сервера**:

- Сервер должен быть запущен первым. Он будет ожидать подключений от клиентов.
    ```
    python main.py server
    ```

6.2 **👤 Запуск Клиента**:

- Запустите клиент в отдельном терминале (предварительно активировав venv и в той же директории проекта).
    ```
    python main.py client
    ```

---

## **📚 Используемые библиотеки на Python**: 
- bcrypt
- urwid
- python-dotenv
- psycopg2-binary

❓ **Справочник**
- Взаимодействие: F1, F2, F3, F4, F9
- Перемещаться стрелочками по интерфейсу
- Все сообщения в личном чате шифруются по bcrypt.
- Глобальный чат НЕ ШИФРУЕТСЯ В БД

🐍 **Убедитесь перед использованием, что:**
- Python 3.13 и postgres установлены и настроены;
- Настроен SSH с ключами;
- Изменен стандартный порт SSH;
- Установлен и настроен Fail2Ban;
- Настроен брандмауэр;
- Создан отдельный пользователь для приложения;
- Настроены автоматические обновления;
- Ключи bcrypto написаны свои, а не базовые.

## **👤 Контакты**
- Dmitrijzloj2006@yandex.ru