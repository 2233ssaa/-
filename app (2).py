from flask import Flask, render_template, request, redirect, session, flash
import sqlite3
import os

app = Flask(__name__)
app.secret_key = "dev-key-2025"

# 用户数据库 - 明文密码存储
USERS = {
    "admin": {
        "username": "admin",
        "password": "admin123",
        "role": "admin",
        "email": "admin@example.com",
        "phone": "13800138000",
        "balance": 99999,
    },
    "alice": {
        "username": "alice",
        "password": "alice2025",
        "role": "user",
        "email": "alice@example.com",
        "phone": "13900139001",
        "balance": 100,
    },
}


def init_db():
    """初始化 SQLite 数据库"""
    os.makedirs("data", exist_ok=True)
    db_path = os.path.join("data", "users.db")
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            email TEXT,
            phone TEXT
        )
    """)
    # 插入默认用户
    c.execute("INSERT OR IGNORE INTO users (username, password, email, phone) VALUES (?, ?, ?, ?)",
              ("admin", "admin123", "admin@example.com", "13800138000"))
    c.execute("INSERT OR IGNORE INTO users (username, password, email, phone) VALUES (?, ?, ?, ?)",
              ("alice", "alice2025", "alice@example.com", "13900139001"))
    conn.commit()
    conn.close()
    print("[数据库] data/users.db 初始化完成")


@app.route("/")
def index():
    username = session.get("username")
    user_info = None
    if username and username in USERS:
        user_info = USERS[username]
    return render_template("index.html", user=user_info)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")

        if username in USERS and USERS[username]["password"] == password:
            session["username"] = username
            user_info = USERS[username]
            return render_template("index.html", user=user_info)
        else:
            return render_template("login.html", error="用户名或密码错误")

    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        email = request.form.get("email", "")
        phone = request.form.get("phone", "")

        # 直接使用 f-string 字符串拼接 SQL（漏洞：SQL 注入）
        db_path = os.path.join("data", "users.db")
        conn = sqlite3.connect(db_path)
        c = conn.cursor()

        query = f"INSERT INTO users (username, password, email, phone) VALUES ('{username}', '{password}', '{email}', '{phone}')"
        print(f"[SQL] 注册查询: {query}")

        try:
            c.execute(query)
            conn.commit()
            print(f"[注册] 用户 '{username}' 注册成功")
            flash("注册成功，请登录")
            return redirect("/login")
        except Exception as e:
            print(f"[错误] 注册失败: {e}")
            return render_template("register.html", error=f"注册失败: {e}")
        finally:
            conn.close()

    return render_template("register.html")


@app.route("/search")
def search():
    username = session.get("username")
    user_info = None
    if username and username in USERS:
        user_info = USERS[username]

    keyword = request.args.get("keyword", "")
    results = []

    if keyword:
        # 直接使用 f-string 字符串拼接 SQL（漏洞：SQL 注入）
        db_path = os.path.join("data", "users.db")
        conn = sqlite3.connect(db_path)
        c = conn.cursor()

        query = f"SELECT * FROM users WHERE username LIKE '%{keyword}%' OR email LIKE '%{keyword}%'"
        print(f"[SQL] 搜索查询: {query}")

        try:
            c.execute(query)
            rows = c.fetchall()
            # 转换为字典列表
            for row in rows:
                results.append({
                    "id": row[0],
                    "username": row[1],
                    "password": row[2],
                    "email": row[3],
                    "phone": row[4],
                })
            print(f"[搜索] 关键词 '{keyword}' 找到 {len(results)} 条结果")
        except Exception as e:
            print(f"[错误] 搜索失败: {e}")
        finally:
            conn.close()

    return render_template("index.html", user=user_info, search_keyword=keyword, search_results=results)


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")


if __name__ == "__main__":
    init_db()
    app.run(debug=True, host="0.0.0.0", port=5000)
