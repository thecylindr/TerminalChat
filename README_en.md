📄 **TerminalChat** is created to communicate with people over SSH protocol. It focuses only on a small society/company of people who can trust each other, but not for big purposes. For larger purposes, you can use your version as you wish. The connection to this application is used via SSH, it is recommended to configure it for security reasons and write an auto-script for connecting to TerminalChat __(TC)__.

⚠️ **Prerequisites**

Before starting, ensure your system has:
- Python 3.13 (Official website)
- PostgreSQL (Official website)
- SSH client (usually pre-installed on Linux/macOS; for Windows - OpenSSH)

🔐 **Settings SSH-Security**

**WARNING**: Proper SSH configuration is critical for your server's security.

Use SSH keys instead of passwords:
- Generate SSH key on client machine: ssh-keygen -t ed25519
- Copy public key to server: ssh-copy-id user@your_server_ip
- On server, disable password authentication in /etc/ssh/sshd_config:
   ```
   PasswordAuthentication no
   PermitRootLogin no
   ```
- Make the connection script automatically activated
    ```
    cd <path to project>
    source myenv/bin/activate
    python3.13 main.py client
    ```
Change standart port (optional but recommended):
- On server in /etc/ssh/sshd_config change Port 22 to another (e.g., Port 2222)
- Don't forget to open the new port in firewall: sudo ufw allow 2222/tcp

Use **Fail2Ban**: Install and configure Fail2Ban to block IP addresses with suspicious activity.

---

## 🛠 **Installation and Launch (Development)**

1. **Clone the repository and navigate to its directory**:
    ```
    git clone <url repo>
    cd <path in project>
    ```

2. **Create virtual environment (venv)**
  - Windows:
    ```
    python -m venv venv
    Linux/macOS:
    ```
  - Linux:
    ```
    python3 -m venv venv
    ```

3. **Activate virtual environment**
  - Windows (CMD/PowerShell):
    ```
    .\venv\Scripts\activate
    ```
  - Linux/macOS:
    ```
    source ./venv/bin/activate
    ```

4. **Install dependencies from requirements.txt**

- Ensure virtual environment is activated and run:
    ```
    pip install -r requirements.txt
    ```

5. **Create .env file for the application:**
    ```
    HOST = 127.0.0.1
    PORT = 9745
    SIZE_SOCKET = 1024

    BOOL_JOIN_LEAVE = True

    # Info from database postgres
    DB_NAME="db_name"
    DB_USER="db_user"
    DB_PASSWORD="db_password"
    DB_HOST=127.0.0.1
    DB_PORT=5432

    # Version TerminalChat
    VERSION=0.1.6.7

    # Info a User
    URL_CREATOR='https://gitflic.ru/user/cylindr'
    CREATOR='Cylindr'
    LOCATION='Moscow'

    # Number of accounts allowed when connecting to TerminalChat
    ACCOUNT_LIMIT=1
    ```

6. **Launch the application**

- The application consists of two parts: server and client. They must be launched in the correct order.

6.1 **🖥 Launch Server**:

- The server must be launched first. It will wait for client connections.
    ```
    python main.py server
    ```

6.2 **👤 Launch Client**:

- Launch the client in a separate terminal (with venv activated and in the same project directory).
    ```
    python main.py client
    ```

---

## **📚 Python Libraries Used**
- bcrypt
- urwid
- python-dotenv
- psycopg2-binary

❓ Reference Guide
- Navigation: F1, F2, F3, F4, F9
- Interface navigation: Use arrow keys
- All private chat messages are encrypted with bcrypt
- Global chat is NOT ENCRYPTED IN DATABASE

🐍 **Ensure before use**:
- Python 3.13 and PostgreSQL are installed and configured
- SSH is configured with keys
- Default SSH port is changed
- Fail2Ban is installed and configured
- Firewall is configured
- Separate user is created for the application
- Automatic updates are configured
- bcrypt keys are custom, not default ones

## **👤 Contacts**
- Dmitrijzloj2006@yandex.ru