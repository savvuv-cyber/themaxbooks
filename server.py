import os
import sqlite3
import hashlib
import secrets
from datetime import datetime
from flask import Flask, request, jsonify, session, render_template_string

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "themaxbook_super_secret_key_2026")
DB_PATH = "themaxbook.db"


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                bio TEXT DEFAULT 'Новый пользователь TheMaxBook',
                stars INTEGER DEFAULT 100,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                content TEXT NOT NULL,
                likes INTEGER DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id)
            );

            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sender_id INTEGER NOT NULL,
                receiver_id INTEGER NOT NULL,
                text TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (sender_id) REFERENCES users (id),
                FOREIGN KEY (receiver_id) REFERENCES users (id)
            );
        """)


def hash_password(password: str) -> str:
    salt = "themaxbook_salt"
    return hashlib.sha256((password + salt).encode("utf-8")).hexdigest()


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>TheMaxBook — Социальная сеть</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; }
        body { background: #0f172a; color: #f8fafc; min-height: 100vh; display: flex; flex-direction: column; }
        header { background: #1e293b; padding: 14px 24px; display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid #334155; }
        .logo { font-size: 1.4rem; font-weight: bold; color: #38bdf8; letter-spacing: 0.5px; }
        .nav-info { display: flex; align-items: center; gap: 16px; }
        .stars-badge { background: #f59e0b22; color: #fbbf24; border: 1px solid #f59e0b55; padding: 5px 12px; border-radius: 20px; font-weight: 600; }
        button { background: #38bdf8; color: #0f172a; border: none; padding: 8px 16px; border-radius: 8px; font-weight: 600; cursor: pointer; transition: 0.2s; }
        button:hover { background: #7dd3fc; }
        button.secondary { background: #334155; color: #f8fafc; }
        button.secondary:hover { background: #475569; }
        button.danger { background: #ef4444; color: #fff; }
        .container { max-width: 1000px; width: 100%; margin: 24px auto; padding: 0 16px; flex: 1; }
        .auth-box { max-width: 400px; margin: 60px auto; background: #1e293b; padding: 28px; border-radius: 16px; border: 1px solid #334155; }
        .auth-box h2 { margin-bottom: 18px; text-align: center; color: #38bdf8; }
        input, textarea { width: 100%; padding: 10px 12px; margin-bottom: 12px; border-radius: 8px; border: 1px solid #334155; background: #0f172a; color: #f8fafc; font-size: 0.95rem; }
        input:focus, textarea:focus { outline: none; border-color: #38bdf8; }
        .tabs { display: flex; gap: 10px; margin-bottom: 20px; }
        .tab-btn { background: #1e293b; color: #94a3b8; border: 1px solid #334155; }
        .tab-btn.active { background: #38bdf8; color: #0f172a; border-color: #38bdf8; }
        .card { background: #1e293b; border: 1px solid #334155; border-radius: 12px; padding: 18px; margin-bottom: 16px; }
        .post-header { display: flex; justify-content: space-between; margin-bottom: 8px; color: #94a3b8; font-size: 0.85rem; }
        .post-author { color: #38bdf8; font-weight: bold; font-size: 1rem; }
        .post-text { margin-bottom: 12px; line-height: 1.5; white-space: pre-wrap; }
        .chat-layout { display: grid; grid-template-columns: 260px 1fr; gap: 16px; height: 500px; }
        .user-list { background: #1e293b; border: 1px solid #334155; border-radius: 12px; overflow-y: auto; padding: 10px; }
        .user-item { padding: 10px 12px; border-radius: 8px; cursor: pointer; margin-bottom: 6px; display: flex; justify-content: space-between; align-items: center; }
        .user-item:hover, .user-item.active { background: #334155; }
        .chat-window { background: #1e293b; border: 1px solid #334155; border-radius: 12px; display: flex; flex-direction: column; overflow: hidden; }
        .chat-messages { flex: 1; padding: 16px; overflow-y: auto; display: flex; flex-direction: column; gap: 10px; }
        .msg { max-width: 75%; padding: 10px 14px; border-radius: 12px; font-size: 0.95rem; line-height: 1.4; }
        .msg.mine { align-self: flex-end; background: #0284c7; color: #fff; }
        .msg.theirs { align-self: flex-start; background: #334155; color: #f8fafc; }
        .msg-time { font-size: 0.7rem; opacity: 0.75; margin-top: 4px; text-align: right; }
        .chat-input-area { display: flex; gap: 8px; padding: 12px; border-top: 1px solid #334155; background: #0f172a; }
        .chat-input-area input { margin-bottom: 0; }
        .hidden { display: none !important; }
        .error-msg { color: #f87171; font-size: 0.9rem; margin-bottom: 12px; text-align: center; }
        @media (max-width: 700px) { .chat-layout { grid-template-columns: 1fr; height: auto; } .user-list { max-height: 150px; } .chat-window { height: 400px; } }
    </style>
</head>
<body>
    <header>
        <div class="logo">TheMaxBook</div>
        <div id="user-nav" class="nav-info hidden">
            <span id="nav-username" style="font-weight: 600;"></span>
            <span class="stars-badge">⭐ <span id="nav-stars">0</span></span>
            <button class="secondary" onclick="claimBonus()">+10 ⭐</button>
            <button class="danger" onclick="logout()">Выйти</button>
        </div>
    </header>

    <div class="container">
        <!-- Блок входа / регистрации -->
        <div id="auth-section" class="auth-box">
            <h2 id="auth-title">Вход в TheMaxBook</h2>
            <div id="auth-error" class="error-msg hidden"></div>
            <input type="text" id="username-input" placeholder="Логин (имя пользователя)">
            <input type="password" id="password-input" placeholder="Пароль">
            <button style="width: 100%; margin-bottom: 10px;" onclick="submitAuth()" id="auth-submit-btn">Войти</button>
            <button class="secondary" style="width: 100%;" onclick="toggleAuthMode()" id="auth-toggle-btn">Нет аккаунта? Зарегистрироваться</button>
        </div>

        <!-- Основной интерфейс -->
        <div id="app-section" class="hidden">
            <div class="tabs">
                <button class="tab-btn active" id="tab-feed" onclick="switchTab('feed')">📰 Общая стена</button>
                <button class="tab-btn" id="tab-chat" onclick="switchTab('chat')">💬 Личные чаты</button>
                <button class="tab-btn" id="tab-profile" onclick="switchTab('profile')">👤 Профиль и люди</button>
            </div>

            <!-- Вкладка: Стена -->
            <div id="view-feed">
                <div class="card">
                    <textarea id="post-content" rows="3" placeholder="Что нового? Напишите пост для всех пользователей..."></textarea>
                    <button onclick="createPost()">Опубликовать (+5 ⭐)</button>
                </div>
                <div id="posts-list"></div>
            </div>

            <!-- Вкладка: Чаты -->
            <div id="view-chat" class="hidden">
                <div class="chat-layout">
                    <div class="user-list" id="chat-users-list"></div>
                    <div class="chat-window">
                        <div style="padding: 12px 16px; background: #0f172a; border-bottom: 1px solid #334155; font-weight: 600;" id="chat-header">
                            Выберите собеседника слева
                        </div>
                        <div class="chat-messages" id="chat-messages"></div>
                        <div class="chat-input-area">
                            <input type="text" id="chat-input" placeholder="Напишите сообщение..." onkeypress="if(event.key==='Enter') sendMessage()">
                            <button onclick="sendMessage()">Отправить</button>
                        </div>
                    </div>
                </div>
            </div>

            <!-- Вкладка: Профиль -->
            <div id="view-profile" class="hidden">
                <div class="card">
                    <h3 style="margin-bottom: 10px; color: #38bdf8;">Мой профиль</h3>
                    <p style="margin-bottom: 12px; color: #94a3b8;" id="profile-bio-display"></p>
                    <input type="text" id="bio-input" placeholder="Новый статус / о себе...">
                    <button onclick="updateBio()">Сохранить статус</button>
                </div>
                <h3 style="margin: 18px 0 12px;">Все пользователи сервера</h3>
                <div id="all-users-list"></div>
            </div>
        </div>
    </div>

    <script>
        let isRegisterMode = false;
        let currentUser = null;
        let selectedChatUserId = null;
        let chatPollInterval = null;

        function toggleAuthMode() {
            isRegisterMode = !isRegisterMode;
            document.getElementById('auth-title').innerText = isRegisterMode ? 'Регистрация в TheMaxBook' : 'Вход в TheMaxBook';
            document.getElementById('auth-submit-btn').innerText = isRegisterMode ? 'Создать аккаунт' : 'Войти';
            document.getElementById('auth-toggle-btn').innerText = isRegisterMode ? 'Уже есть аккаунт? Войти' : 'Нет аккаунта? Зарегистрироваться';
            document.getElementById('auth-error').classList.add('hidden');
        }

        async function submitAuth() {
            const username = document.getElementById('username-input').value.trim();
            const password = document.getElementById('password-input').value.trim();
            const endpoint = isRegisterMode ? '/api/register' : '/api/login';

            const res = await fetch(endpoint, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ username, password })
            });
            const data = await res.json();
            if (!res.ok) {
                const err = document.getElementById('auth-error');
                err.innerText = data.error || 'Ошибка авторизации';
                err.classList.remove('hidden');
                return;
            }
            checkSession();
        }

        async function checkSession() {
            const res = await fetch('/api/me');
            if (res.ok) {
                currentUser = await res.json();
                document.getElementById('auth-section').classList.add('hidden');
                document.getElementById('app-section').classList.remove('hidden');
                document.getElementById('user-nav').classList.remove('hidden');
                updateHeaderUI();
                loadPosts();
                loadUsers();
            } else {
                document.getElementById('auth-section').classList.remove('hidden');
                document.getElementById('app-section').classList.add('hidden');
                document.getElementById('user-nav').classList.add('hidden');
            }
        }

        function updateHeaderUI() {
            if (!currentUser) return;
            document.getElementById('nav-username').innerText = '@' + currentUser.username;
            document.getElementById('nav-stars').innerText = currentUser.stars;
            document.getElementById('profile-bio-display').innerText = currentUser.bio;
        }

        async function logout() {
            await fetch('/api/logout', { method: 'POST' });
            currentUser = null;
            if (chatPollInterval) clearInterval(chatPollInterval);
            checkSession();
        }

        function switchTab(tab) {
            ['feed', 'chat', 'profile'].forEach(t => {
                document.getElementById('view-' + t).classList.toggle('hidden', t !== tab);
                document.getElementById('tab-' + t).classList.toggle('active', t === tab);
            });
            if (tab === 'feed') loadPosts();
            if (tab === 'chat' || tab === 'profile') loadUsers();
        }

        async function loadPosts() {
            const res = await fetch('/api/posts');
            const posts = await res.json();
            const list = document.getElementById('posts-list');
            list.innerHTML = posts.map(p => `
                <div class="card">
                    <div class="post-header">
                        <span class="post-author">@${escapeHtml(p.username)}</span>
                        <span>${p.created_at}</span>
                    </div>
                    <div class="post-text">${escapeHtml(p.content)}</div>
                    <button class="secondary" onclick="likePost(${p.id})">❤️ ${p.likes}</button>
                </div>
            `).join('');
        }

        async function createPost() {
            const content = document.getElementById('post-content').value.trim();
            if (!content) return;
            const res = await fetch('/api/posts', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ content })
            });
            if (res.ok) {
                document.getElementById('post-content').value = '';
                checkSession();
            }
        }

        async function likePost(postId) {
            await fetch(`/api/posts/${postId}/like`, { method: 'POST' });
            loadPosts();
        }

        async function claimBonus() {
            const res = await fetch('/api/stars/bonus', { method: 'POST' });
            if (res.ok) {
                const data = await res.json();
                currentUser.stars = data.stars;
                updateHeaderUI();
            }
        }

        async function updateBio() {
            const bio = document.getElementById('bio-input').value.trim();
            if (!bio) return;
            const res = await fetch('/api/profile/bio', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ bio })
            });
            if (res.ok) {
                currentUser.bio = bio;
                document.getElementById('bio-input').value = '';
                updateHeaderUI();
                loadUsers();
            }
        }

        async function loadUsers() {
            const res = await fetch('/api/users');
            const users = await res.json();
            const chatList = document.getElementById('chat-users-list');
            const allList = document.getElementById('all-users-list');

            const others = users.filter(u => u.id !== currentUser.id);
            chatList.innerHTML = others.length ? others.map(u => `
                <div class="user-item ${selectedChatUserId === u.id ? 'active' : ''}" onclick="selectChatUser(${u.id}, '${escapeHtml(u.username)}')">
                    <span>@${escapeHtml(u.username)}</span>
                    <span style="color:#fbbf24; font-size:0.8rem;">⭐ ${u.stars}</span>
                </div>
            `).join('') : '<div style="color:#94a3b8; padding:10px;">Пока нет других пользователей</div>';

            allList.innerHTML = users.map(u => `
                <div class="card" style="display:flex; justify-content:space-between; align-items:center;">
                    <div>
                        <div class="post-author">@${escapeHtml(u.username)}</div>
                        <div style="color:#94a3b8; font-size:0.9rem;">${escapeHtml(u.bio)}</div>
                    </div>
                    <div style="display:flex; align-items:center; gap:10px;">
                        <span class="stars-badge">⭐ ${u.stars}</span>
                        ${u.id !== currentUser.id ? `<button class="secondary" onclick="giftStar(${u.id})">Подарить 5 ⭐</button>` : ''}
                    </div>
                </div>
            `).join('');
        }

        async function giftStar(targetId) {
            const res = await fetch('/api/stars/gift', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ target_id: targetId, amount: 5 })
            });
            if (res.ok) {
                checkSession();
            } else {
                const d = await res.json();
                alert(d.error || 'Недостаточно звёзд');
            }
        }

        function selectChatUser(userId, username) {
            selectedChatUserId = userId;
            document.getElementById('chat-header').innerText = 'Чат с @' + username;
            loadUsers();
            loadMessages();
            if (chatPollInterval) clearInterval(chatPollInterval);
            chatPollInterval = setInterval(loadMessages, 3000);
        }

        async function loadMessages() {
            if (!selectedChatUserId) return;
            const res = await fetch(`/api/messages/${selectedChatUserId}`);
            const msgs = await res.json();
            const box = document.getElementById('chat-messages');
            box.innerHTML = msgs.map(m => `
                <div class="msg ${m.sender_id === currentUser.id ? 'mine' : 'theirs'}">
                    <div>${escapeHtml(m.text)}</div>
                    <div class="msg-time">${m.created_at}</div>
                </div>
            `).join('');
            box.scrollTop = box.scrollHeight;
        }

        async function sendMessage() {
            if (!selectedChatUserId) return;
            const input = document.getElementById('chat-input');
            const text = input.value.trim();
            if (!text) return;
            input.value = '';
            await fetch('/api/messages', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ receiver_id: selectedChatUserId, text })
            });
            loadMessages();
        }

        function escapeHtml(str) {
            return String(str).replace(/[&<>"']/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m]));
        }

        checkSession();
    </script>
</body>
</html>
"""


@app.route("/")
def index():
    return render_template_string(HTML_TEMPLATE)


@app.route("/api/register", methods=["POST"])
def register():
    data = request.get_json() or {}
    username = (data.get("username") or "").strip()
    password = (data.get("password") or "").strip()
    if len(username) < 3 or len(password) < 4:
        return jsonify({"error": "Логин от 3 символов, пароль от 4 символов"}), 400

    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    try:
        with get_db() as conn:
            cur = conn.execute(
                "INSERT INTO users (username, password_hash, stars, created_at) VALUES (?, ?, ?, ?)",
                (username, hash_password(password), 100, now)
            )
            session["user_id"] = cur.lastrowid
        return jsonify({"status": "ok"})
    except sqlite3.IntegrityError:
        return jsonify({"error": "Этот логин уже занят"}), 400


@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json() or {}
    username = (data.get("username") or "").strip()
    password = (data.get("password") or "").strip()

    with get_db() as conn:
        user = conn.execute(
            "SELECT * FROM users WHERE username = ? AND password_hash = ?",
            (username, hash_password(password))
        ).fetchone()
        if not user:
            return jsonify({"error": "Неверный логин или пароль"}), 401
        session["user_id"] = user["id"]
    return jsonify({"status": "ok"})


@app.route("/api/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"status": "ok"})


@app.route("/api/me")
def me():
    uid = session.get("user_id")
    if not uid:
        return jsonify({"error": "Unauthorized"}), 401
    with get_db() as conn:
        user = conn.execute("SELECT id, username, bio, stars FROM users WHERE id = ?", (uid,)).fetchone()
        if not user:
            return jsonify({"error": "Not found"}), 404
        return jsonify(dict(user))


@app.route("/api/users")
def get_users():
    if not session.get("user_id"):
        return jsonify({"error": "Unauthorized"}), 401
    with get_db() as conn:
        rows = conn.execute("SELECT id, username, bio, stars FROM users ORDER BY stars DESC").fetchall()
        return jsonify([dict(r) for r in rows])


@app.route("/api/posts", methods=["GET", "POST"])
def posts():
    uid = session.get("user_id")
    if not uid:
        return jsonify({"error": "Unauthorized"}), 401

    if request.method == "POST":
        data = request.get_json() or {}
        content = (data.get("content") or "").strip()
        if not content:
            return jsonify({"error": "Пустой пост"}), 400
        now = datetime.now().strftime("%d.%m.%Y %H:%M")
        with get_db() as conn:
            conn.execute("INSERT INTO posts (user_id, content, created_at) VALUES (?, ?, ?)", (uid, content, now))
            conn.execute("UPDATE users SET stars = stars + 5 WHERE id = ?", (uid,))
        return jsonify({"status": "ok"})

    with get_db() as conn:
        rows = conn.execute("""
            SELECT posts.id, posts.content, posts.likes, posts.created_at, users.username
            FROM posts JOIN users ON posts.user_id = users.id
            ORDER BY posts.id DESC
        """).fetchall()
        return jsonify([dict(r) for r in rows])


@app.route("/api/posts/<int:post_id>/like", methods=["POST"])
def like_post(post_id):
    if not session.get("user_id"):
        return jsonify({"error": "Unauthorized"}), 401
    with get_db() as conn:
        conn.execute("UPDATE posts SET likes = likes + 1 WHERE id = ?", (post_id,))
    return jsonify({"status": "ok"})


@app.route("/api/stars/bonus", methods=["POST"])
def star_bonus():
    uid = session.get("user_id")
    if not uid:
        return jsonify({"error": "Unauthorized"}), 401
    with get_db() as conn:
        conn.execute("UPDATE users SET stars = stars + 10 WHERE id = ?", (uid,))
        user = conn.execute("SELECT stars FROM users WHERE id = ?", (uid,)).fetchone()
    return jsonify({"stars": user["stars"]})


@app.route("/api/stars/gift", methods=["POST"])
def gift_stars():
    uid = session.get("user_id")
    if not uid:
        return jsonify({"error": "Unauthorized"}), 401
    data = request.get_json() or {}
    target_id = data.get("target_id")
    amount = int(data.get("amount", 5))
    with get_db() as conn:
        sender = conn.execute("SELECT stars FROM users WHERE id = ?", (uid,)).fetchone()
        if not sender or sender["stars"] < amount:
            return jsonify({"error": "Недостаточно звёзд"}), 400
        conn.execute("UPDATE users SET stars = stars - ? WHERE id = ?", (amount, uid))
        conn.execute("UPDATE users SET stars = stars + ? WHERE id = ?", (amount, target_id))
    return jsonify({"status": "ok"})


@app.route("/api/profile/bio", methods=["POST"])
def update_bio():
    uid = session.get("user_id")
    if not uid:
        return jsonify({"error": "Unauthorized"}), 401
    data = request.get_json() or {}
    bio = (data.get("bio") or "").strip()[:140]
    with get_db() as conn:
        conn.execute("UPDATE users SET bio = ? WHERE id = ?", (bio, uid))
    return jsonify({"status": "ok"})


@app.route("/api/messages/<int:other_id>")
def get_messages(other_id):
    uid = session.get("user_id")
    if not uid:
        return jsonify({"error": "Unauthorized"}), 401
    with get_db() as conn:
        rows = conn.execute("""
            SELECT * FROM messages
            WHERE (sender_id = ? AND receiver_id = ?) OR (sender_id = ? AND receiver_id = ?)
            ORDER BY id ASC
        """, (uid, other_id, other_id, uid)).fetchall()
        return jsonify([dict(r) for r in rows])


@app.route("/api/messages", methods=["POST"])
def send_message():
    uid = session.get("user_id")
    if not uid:
        return jsonify({"error": "Unauthorized"}), 401
    data = request.get_json() or {}
    receiver_id = data.get("receiver_id")
    text = (data.get("text") or "").strip()
    if not receiver_id or not text:
        return jsonify({"error": "Invalid message"}), 400
    now = datetime.now().strftime("%H:%M")
    with get_db() as conn:
        conn.execute(
            "INSERT INTO messages (sender_id, receiver_id, text, created_at) VALUES (?, ?, ?, ?)",
            (uid, receiver_id, text, now)
        )
    return jsonify({"status": "ok"})


init_db()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
