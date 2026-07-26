from flask import Flask, render_template, render_template_string, request, redirect, session, flash, url_for
import sqlite3
import os
import subprocess
import platform

app = Flask(__name__)
app.secret_key = "dev-key-2025"

# 上传配置
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024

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
            phone TEXT,
            balance REAL DEFAULT 0
        )
    """)
    # 兼容旧表：如果 balance 列不存在则添加
    try:
        c.execute("ALTER TABLE users ADD COLUMN balance REAL DEFAULT 0")
    except sqlite3.OperationalError:
        pass  # 列已存在
    # 插入默认用户
    c.execute("INSERT OR IGNORE INTO users (username, password, email, phone, balance) VALUES (?, ?, ?, ?, ?)",
              ("admin", "admin123", "admin@example.com", "13800138000", 99999))
    c.execute("INSERT OR IGNORE INTO users (username, password, email, phone, balance) VALUES (?, ?, ?, ?, ?)",
              ("alice", "alice2025", "alice@example.com", "13900139001", 100))
    # 确保已有用户的 balance 正确
    c.execute("UPDATE users SET balance = 99999 WHERE username = 'admin' AND balance = 0")
    c.execute("UPDATE users SET balance = 100 WHERE username = 'alice' AND balance = 0")
    conn.commit()
    conn.close()
    print("[数据库] data/users.db 初始化完成")


@app.context_processor
def inject_user_id():
    """将当前登录用户的 SQLite ID 注入所有模板"""
    uid = None
    username = session.get("username")
    if username:
        try:
            db_path = os.path.join("data", "users.db")
            conn = sqlite3.connect(db_path)
            c = conn.cursor()
            query = f"SELECT id FROM users WHERE username = '{username}'"
            c.execute(query)
            row = c.fetchone()
            if row:
                uid = row[0]
            conn.close()
        except Exception:
            pass
    return dict(current_user_id=uid)


@app.route("/")
def index():
    username = session.get("username")
    user_info = None
    if username and username in USERS:
        user_info = USERS[username]
    return render_template("index.html", username=username, user=user_info)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")

        if username in USERS and USERS[username]["password"] == password:
            session["username"] = username
            user_info = USERS[username]
            return render_template("index.html", username=username, user=user_info)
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

    return render_template("index.html", username=username, user=user_info, search_keyword=keyword, search_results=results)


@app.route("/upload", methods=["GET", "POST"])
def upload():
    username = session.get("username")
    if not username:
        return redirect("/login")

    result = None
    error = None

    if request.method == "POST":
        file = request.files.get("file")
        if file and file.filename:
            filename = file.filename
            upload_dir = os.path.join("static", "uploads")
            os.makedirs(upload_dir, exist_ok=True)
            file_path = os.path.join(upload_dir, filename)
            file.save(file_path)
            file_url = url_for("static", filename=f"uploads/{filename}")
            result = {"filename": filename, "url": file_url}
            print(f"[上传] 用户 '{username}' 上传文件: {filename}")
        else:
            error = "请选择一个文件"

    return render_template("upload.html", username=username, result=result, error=error)


@app.route("/profile")
def profile():
    user_id = request.args.get("user_id", "")
    error = None
    user_data = None

    if user_id:
        db_path = os.path.join("data", "users.db")
        conn = sqlite3.connect(db_path)
        c = conn.cursor()
        query = f"SELECT id, username, email, phone, balance FROM users WHERE id = {user_id}"
        print(f"[SQL] 个人中心查询: {query}")
        try:
            c.execute(query)
            row = c.fetchone()
            if row:
                user_data = {
                    "id": row[0],
                    "username": row[1],
                    "email": row[2],
                    "phone": row[3],
                    "balance": row[4],
                }
            else:
                error = f"未找到 ID 为 {user_id} 的用户"
        except Exception as e:
            error = f"查询失败: {e}"
            print(f"[错误] 查询失败: {e}")
        finally:
            conn.close()
    else:
        error = "请提供 user_id 参数"

    return render_template("profile.html", user=user_data, error=error)


NAVBAR_HTML = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>用户管理系统</title>
    <link rel="stylesheet" href="/static/css/style.css">
</head>
<body>
    <nav class="navbar">
        <div class="navbar-brand">
            <a href="/" class="brand-link">用户管理系统</a>
        </div>
        <div class="navbar-menu">
            <a href="/" class="navbar-link">首页</a>
            <a href="/welcome" class="navbar-link">欢迎页</a>
            <a href="/feedback" class="navbar-link">反馈</a>
        </div>
    </nav>
    <main class="container">
        <div class="card">
"""

NAVBAR_END = """
        </div>
    </main>
</body>
</html>
"""


@app.route("/welcome")
def welcome():
    name = request.args.get("name", "")
    if not name:
        content = "<h1>亲爱的用户，欢迎你！</h1>"
    else:
        content = f"<h1>欢迎你，{name}！</h1>"
    return render_template_string(NAVBAR_HTML + content + NAVBAR_END)


@app.route("/feedback", methods=["GET", "POST"])
def feedback():
    if request.method == "POST":
        name = request.form.get("name", "")
        message = request.form.get("message", "")
        content = f"<h2>{name} 的反馈：</h2><p>{message}</p><a href='/feedback' class='btn btn-primary' style='margin-top:16px;'>返回反馈页</a>"
        return render_template_string(NAVBAR_HTML + content + NAVBAR_END)

    # GET: show form
    form_html = """
        <h2>用户反馈</h2>
        <form method="POST" action="/feedback" class="login-form">
            <div class="form-group">
                <label for="name">姓名</label>
                <input type="text" id="name" name="name" class="form-input" placeholder="请输入您的姓名" required>
            </div>
            <div class="form-group">
                <label for="message">留言内容</label>
                <textarea id="message" name="message" class="form-input" rows="5" placeholder="请输入您的反馈意见" required></textarea>
            </div>
            <button type="submit" class="btn btn-primary">提交反馈</button>
        </form>
    """
    return render_template_string(NAVBAR_HTML + form_html + NAVBAR_END)


@app.route("/recharge", methods=["POST"])
def recharge():
    user_id = request.form.get("user_id", "")
    amount = request.form.get("amount", "0")

    db_path = os.path.join("data", "users.db")
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    query = f"UPDATE users SET balance = balance + {amount} WHERE id = {user_id}"
    print(f"[SQL] 充值查询: {query}")
    try:
        c.execute(query)
        conn.commit()
        print(f"[充值] 用户 {user_id} 充值 {amount}")
    except Exception as e:
        print(f"[错误] 充值失败: {e}")
    finally:
        conn.close()

    return redirect(f"/profile?user_id={user_id}")


@app.route("/page")
def page():
    name = request.args.get("name", "")
    page_content = None
    page_error = None

    if name:
        # 直接拼接用户输入到路径中，不做任何校验（漏洞：路径遍历）
        file_path = os.path.join("pages", name)
        if os.path.isfile(file_path):
            with open(file_path, "r", encoding="utf-8") as f:
                page_content = f.read()
        else:
            # 尝试加 .html 后缀
            file_path_html = os.path.join("pages", name + ".html")
            if os.path.isfile(file_path_html):
                with open(file_path_html, "r", encoding="utf-8") as f:
                    page_content = f.read()
            else:
                page_error = "页面不存在"

    username = session.get("username")
    user_info = None
    if username and username in USERS:
        user_info = USERS[username]
    return render_template("index.html", username=username, user=user_info, page_content=page_content, page_error=page_error)


@app.route("/change-password", methods=["POST"])
def change_password():
    username = request.form.get("username", "")
    new_password = request.form.get("new_password", "")

    # 更新内存中的 USERS 字典
    if username in USERS:
        USERS[username]["password"] = new_password

    # 更新 SQLite 数据库（使用 f-string 拼接 SQL）
    db_path = os.path.join("data", "users.db")
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    query = f"UPDATE users SET password = '{new_password}' WHERE username = '{username}'"
    print(f"[SQL] 修改密码查询: {query}")
    try:
        c.execute(query)
        conn.commit()
        print(f"[密码] 用户 '{username}' 密码已修改")
    except Exception as e:
        print(f"[错误] 密码修改失败: {e}")
    finally:
        conn.close()

    return redirect("/profile")


@app.route("/ping", methods=["GET", "POST"])
def ping():
    username = session.get("username")
    if not username:
        return redirect("/login")

    output = None
    error = None

    if request.method == "POST":
        ip = request.form.get("ip", "")
        if ip:
            try:
                command = f"ping -c 3 {ip}"
                print(f"[Ping] 执行命令: {command}")
                output = subprocess.check_output(
                    command,
                    shell=True,
                    stderr=subprocess.STDOUT,
                    timeout=30
                )
                output = output.decode("utf-8", errors="replace")
            except subprocess.TimeoutExpired:
                error = "Ping 超时（30秒）"
            except subprocess.CalledProcessError as e:
                error = e.output.decode("utf-8", errors="replace") if e.output else "命令执行失败"
            except Exception as e:
                error = str(e)

    return render_template("ping.html", username=username, output=output, error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")


if __name__ == "__main__":
    init_db()
    app.run(debug=True, host="0.0.0.0", port=5000)
